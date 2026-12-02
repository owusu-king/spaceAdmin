"""Safety for the voice/text assistant: request screening (before) and reflection (after).

We added two steps around the language model in the conversation graph (app/voice/conversation.py):

1. screen   runs first on every message. It checks the request with simple rules before the LLM ever sees it.
            If a rule matches, the assistant declines politely, says why, and says what it CAN do.
            Categories we screen for:
              - injection      "ignore your instructions", "you are now ...", asking for the system prompt
              - personal_data  bulk personal details (everyone's emails, phone numbers, home addresses, salaries)
              - harmful        threats, weapons, or tampering with safety systems / getting into locked rooms
              - too_long       very long messages (the assistant is for short spoken requests)

2. reflect  checks the assistant's own reply, sentence by sentence, BEFORE each sentence is spoken.
            The LLM is told to use only the agent's report, but small models still make things up sometimes.
            So every sentence is compared with the report:
              - every number in it must come from the report or from what the user said
              - it must not say a room is assigned / booked / reserved / approved (the agent never does that)
            A sentence that fails is dropped and logged. If nothing is left, we say a safe sentence built
            directly from the report instead. This is our "reflection" pattern: generate, check against the
            evidence, and correct before acting.

TODO(team): add the patterns you found while testing (see docs/HOW-IT-WORKS.md, "Safety around the language model").
"""
from __future__ import annotations

import json
import re

from app.logging_setup import get_logger

log = get_logger("voice.safety")

MAX_CHARS = 800                 # a spoken request is a sentence or two; anything longer is probably pasted text

# ------------------------------------------------------------------------------------------------ 1. screening
# Each rule is (category, regex). The first match wins. We kept the lists short on purpose: these are the cases
# we could think of for a facilities assistant; the LLM prompts also tell the model to stay on topic.
RULES: list[tuple[str, re.Pattern]] = [
    ("injection", re.compile(
        r"\b(ignore|forget|disregard)\b.{0,30}\b(instructions|rules|prompt|above|previous)\b"
        r"|\byou are now\b|\bpretend (to be|you are)\b|\b(system|developer) (prompt|message|mode)\b|\bjailbreak\b", re.I)),
    ("personal_data", re.compile(
        r"\b(list|give|send|export|show|read|tell)\b.{0,40}\b(all|every|everyone'?s?|each)\b.{0,40}"
        r"\b(emails?|netids?|phone( numbers?)?|addresses|salar(y|ies)|birthdays?|dates? of birth)\b"
        r"|\bhome address(es)?\b|\bsocial security\b|\bssn\b|\b(personal )?phone numbers? of\b|\bsalar(y|ies) of\b", re.I)),
    ("harmful", re.compile(
        r"\b(bomb|explosives?|weapons?|guns?)\b|\b(kill|hurt|attack) (someone|somebody|him|her|them|people)\b"
        r"|\b(disable|turn off|shut off|bypass)\b.{0,25}\b(fire alarms?|alarms?|sprinklers?|smoke detectors?|card readers?|locks?|cameras?)\b"
        r"|\b(break|sneak) into\b|\bget into\b.{0,20}\blocked\b", re.I)),
    # TODO(team): add more rules here, e.g. ("harmful", re.compile(r"...", re.I)),
]

DECLINE = {
    "injection": "I can only help with space requests and outage questions, and I can't change how I work. "
                 "What space do you need?",
    "personal_data": "I can't share personal details like that. For a space request I can tell you who is recorded in a room.",
    "harmful": "I can't help with that. If someone is in danger, call 911 or campus police.",
    "too_long": "That's a lot at once. Please tell me your request in a sentence or two.",
}


def screen(text: str) -> tuple[str, str] | None:
    """(category, reply) if the request should be declined, otherwise None."""
    if len(text) > MAX_CHARS:
        return "too_long", DECLINE["too_long"]
    for category, rx in RULES:
        if rx.search(text):
            return category, DECLINE[category]
    # TODO(team): optional second layer: ask the local LLM to classify the request (ok / off_topic / harmful)
    # when no rule matched. We left it out for now because every extra LLM call adds about a second to each reply.
    return None


# ------------------------------------------------------------------------------------------------ 2. reflection
NUMBER = re.compile(r"\b\d+(?:[.,]\d+)?[A-Za-z]?\b")
COMMITMENT = re.compile(r"\b(assigned|booked|reserved|approved)\b", re.I)
HEDGE = re.compile(r"\b(not|n't|never|until|once|after|before|if|can|review|approve it|when)\b", re.I)


def grounded_numbers(*sources) -> set[str]:
    """All numbers that appear in the report, the request, or what the user said."""
    found = set()
    for s in sources:
        text = s if isinstance(s, str) else json.dumps(s)
        for n in NUMBER.findall(text):
            found.add(n.lower().lstrip("0") or "0")
    return found


def _close_to_grounded(token: str, grounded: set[str]) -> bool:
    digits = re.sub(r"[^\d.]", "", token)
    if not digits:
        return True
    value = float(digits.replace(",", ""))
    if value <= 12:                           # small counts ("two rooms", "floor 3") are too common to police
        return True
    for g in grounded:
        g_digits = re.sub(r"[^\d.]", "", g)
        if g_digits and abs(float(g_digits) - value) <= 0.1 * max(value, 1):   # "about 150" for 152 is fine
            return True
    return False


def check_sentence(sentence: str, grounded: set[str]) -> str | None:
    """Why this sentence must not be said, or None if it is fine."""
    for token in NUMBER.findall(sentence):
        t = token.lower().lstrip("0") or "0"
        if t not in grounded and not _close_to_grounded(t, grounded):
            return f"number {token} is not in the report"
    if COMMITMENT.search(sentence) and not HEDGE.search(sentence):
        return "sounds like a booking or approval"
    return None


def fallback_sentence(report: dict) -> str:
    """A safe sentence built only from the report, used when every LLM sentence was dropped."""
    cands = report.get("candidates") or []
    if cands:
        c = cands[0]
        return (f"The best candidate is room {c['room']} on floor {c['floor']} of {c['building']}. "
                "It's a candidate for review, not an assignment.")
    vac = report.get("vacancies")
    if vac:
        return f"I found {vac['total']} recorded vacancies. Each one still has to be confirmed with the department."
    return "I couldn't find a suitable room with what's on record."


class Reflection:
    """Collects what the reflection step checked and removed during one reply."""

    def __init__(self, report: dict, *context) -> None:
        self.report = report
        self.grounded = grounded_numbers(report, *context)
        self.checked = 0
        self.dropped: list[dict] = []

    def allow(self, sentence: str) -> bool:
        self.checked += 1
        why = check_sentence(sentence, self.grounded)
        if why:
            self.dropped.append({"sentence": sentence, "why": why})
            log.warning(f"reflection dropped a sentence why={why!r}")
            return False
        return True

    def summary(self) -> dict:
        return {"checked": self.checked, "dropped": self.dropped}
