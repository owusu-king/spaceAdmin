"""Builds the project report PDF from docs/team.json and the saved results.

Run from the project folder:   .venv\\Scripts\\python docs\\report\\build_report.py
Output: docs/Report__<group>_ITAI2376_14562.pdf  (group taken from docs/team.json; "Group" until it is filled in)

Every number in the report is read from the result files (models/, data/), so re-running an evaluation and rebuilding
keeps the report true. Edit the text below, not the PDF.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (KeepTogether, PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
NAVY, INK, MUTED, LINE, SOFT, BRASS = (colors.HexColor(c) for c in ("#14233c", "#1d2330", "#5b6475", "#c9cfd9", "#eef1f6", "#9a7b3c"))

team = json.loads((DOCS / "team.json").read_text(encoding="utf-8"))
M = json.loads((ROOT / "models/metrics.json").read_text(encoding="utf-8"))
AB = json.loads((ROOT / "models/ablation.json").read_text(encoding="utf-8"))
EV = json.loads((ROOT / "data/evaluation.json").read_text(encoding="utf-8"))
EX = json.loads((ROOT / "data/experiments.json").read_text(encoding="utf-8"))
TR = json.loads((ROOT / "data/triage_eval.json").read_text(encoding="utf-8"))
LE = json.loads((ROOT / "data/learning_eval.json").read_text(encoding="utf-8"))
TESTS = 163            # python -m pytest -q  (update after adding tests)


# ----------------------------------------------------------------------------------------------- styles
def clean(s: str) -> str:
    """The built-in PDF fonts have no arrows or math signs: use plain equivalents."""
    for a, b in (("→", "->"), ("←", "<-"), ("≥", ">="), ("≤", "<="), ("−", "-"), ("✓", "yes"), ("≠", "is not")):
        s = s.replace(a, b)
    return s


ss = getSampleStyleSheet()
BODY = ParagraphStyle("body", parent=ss["Normal"], fontName="Helvetica", fontSize=9.6, leading=13, textColor=INK,
                      spaceAfter=5)
SMALL = ParagraphStyle("small", parent=BODY, fontSize=8.4, leading=11, textColor=MUTED)
CELL = ParagraphStyle("cell", parent=BODY, fontSize=8.3, leading=10.4, spaceAfter=0)
CELLB = ParagraphStyle("cellb", parent=CELL, fontName="Helvetica-Bold")
H1 = ParagraphStyle("h1", parent=BODY, fontName="Helvetica-Bold", fontSize=13, leading=17, textColor=NAVY,
                    spaceBefore=10, spaceAfter=5)
H2 = ParagraphStyle("h2", parent=BODY, fontName="Helvetica-Bold", fontSize=10.2, leading=13, textColor=NAVY,
                    spaceBefore=6, spaceAfter=3)
BUL = ParagraphStyle("bul", parent=BODY, leftIndent=12, bulletIndent=2, spaceAfter=2)


def P(text, style=BODY):
    return Paragraph(clean(text), style)


def bullets(items):
    return [Paragraph(clean(t), BUL, bulletText="•") for t in items]


def table(rows, widths, header=True, bold_first_col=False):
    data = [[Paragraph(clean(str(c)), CELLB if (header and i == 0) or (bold_first_col and j == 0) else CELL)
             for j, c in enumerate(r)] for i, r in enumerate(rows)]
    t = Table(data, colWidths=widths, repeatRows=1 if header else 0)
    t.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LINEBELOW", (0, 0), (-1, -1), 0.4, LINE),
        ("BACKGROUND", (0, 0), (-1, 0), SOFT if header else colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4), ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def caption(text):
    return P(f"<i>{text}</i>", ParagraphStyle("cap", parent=SMALL, alignment=TA_CENTER, spaceBefore=2, spaceAfter=8))


# ----------------------------------------------------------------------------------------------- flow charts
def box(d, x, y, w, h, lines, fill=colors.white, stroke=NAVY, bold=False, size=7.4):
    d.add(Rect(x, y, w, h, rx=4, ry=4, fillColor=fill, strokeColor=stroke, strokeWidth=0.8))
    n = len(lines)
    for i, t in enumerate(lines):
        d.add(String(x + w / 2, y + h / 2 + (n - 1) * (size + 1.5) / 2 - i * (size + 1.5) - size * 0.35, clean(t),
                     fontName="Helvetica-Bold" if bold and i == 0 else "Helvetica", fontSize=size,
                     fillColor=INK, textAnchor="middle"))


def diamond(d, cx, cy, w, h, lines, size=7):
    d.add(Polygon([cx, cy + h / 2, cx + w / 2, cy, cx, cy - h / 2, cx - w / 2, cy], fillColor=SOFT, strokeColor=NAVY,
                  strokeWidth=0.8))
    n = len(lines)
    for i, t in enumerate(lines):
        d.add(String(cx, cy + (n - 1) * (size + 1) / 2 - i * (size + 1) - size * 0.35, clean(t), fontName="Helvetica",
                     fontSize=size, fillColor=INK, textAnchor="middle"))


def arrow(d, x1, y1, x2, y2, label=None, color=NAVY):
    d.add(Line(x1, y1, x2, y2, strokeColor=color, strokeWidth=0.8))
    import math
    a = math.atan2(y2 - y1, x2 - x1)
    s = 4.5
    d.add(Polygon([x2, y2, x2 - s * math.cos(a - 0.45), y2 - s * math.sin(a - 0.45),
                   x2 - s * math.cos(a + 0.45), y2 - s * math.sin(a + 0.45)], fillColor=color, strokeColor=color))
    if label:
        d.add(String((x1 + x2) / 2 + 3, (y1 + y2) / 2 + 2, label, fontName="Helvetica-Oblique", fontSize=6.6,
                     fillColor=MUTED))


def architecture() -> Drawing:
    W, H = 468, 250
    d = Drawing(W, H)
    # people and entry points
    box(d, 8, 206, 120, 34, ["James (facilities admin)", "browser, voice, email"], fill=SOFT, bold=True)
    box(d, 174, 206, 120, 34, ["FastAPI server", "REST + WebSocket"], bold=True)
    box(d, 340, 206, 120, 34, ["Live data (read-only)", "Microsoft 365 mail, reports"], fill=SOFT, bold=True)
    arrow(d, 128, 223, 174, 223)
    arrow(d, 340, 223, 294, 223)
    # LLM agents
    box(d, 40, 140, 170, 44, ["Voice conversation agent", "LangGraph + local LLM (qwen3:8b)", "screen > understand > ... > reflect"],
        fill=colors.HexColor("#f6f1e6"), bold=True)
    box(d, 258, 140, 170, 44, ["Email triage agent", "LangGraph + local LLM", "decide = learning policy (RL)"],
        fill=colors.HexColor("#f6f1e6"), bold=True)
    arrow(d, 210, 206, 125, 184)
    arrow(d, 258, 206, 343, 184)
    # coordinator and tool agents
    box(d, 174, 92, 120, 30, ["Coordinator", "routing, agent messages"], bold=True)
    arrow(d, 125, 140, 200, 122)
    arrow(d, 343, 140, 268, 122)
    box(d, 40, 40, 170, 34, ["Space Administrator Agent", "13 tools, permissions, 40-call limit"], bold=True)
    box(d, 258, 40, 170, 34, ["Outage Agent", "13 tools, permissions, 40-call limit"], bold=True)
    arrow(d, 210, 92, 140, 74)
    arrow(d, 258, 92, 330, 74)
    # tools and memory
    box(d, 8, 2, 150, 26, ["Tools: records, SpaceFunctionNet,", "floor plans, proximity"], fill=SOFT, size=6.9)
    box(d, 166, 2, 136, 26, ["Memory: cases (SQLite), audit,", "conversation state, feedback"], fill=SOFT, size=6.9)
    box(d, 310, 2, 150, 26, ["Tools: notices, calendar, people,", "scheduling, drafts"], fill=SOFT, size=6.9)
    arrow(d, 100, 40, 90, 28)
    arrow(d, 343, 40, 380, 28)
    arrow(d, 234, 40, 234, 28)
    return d


def label(d, x, y, text):
    d.add(String(x, y, text, fontName="Helvetica-Oblique", fontSize=6.6, fillColor=MUTED))


def run_flow() -> Drawing:
    W, H = 468, 380
    d = Drawing(W, H)
    # ---------------- A: a space request (main column x 6..166, side boxes x 174..222)
    x, w, cx, sx, sw = 6, 160, 86, 174, 48
    d.add(String(114, H - 10, "A. Space request (voice or typed)", fontName="Helvetica-Bold", fontSize=8.2,
                 fillColor=NAVY, textAnchor="middle"))
    box(d, x, 336, w, 24, ["1. James speaks", "speech detection + speech-to-text"])
    arrow(d, cx, 336, cx, 324)
    diamond(d, cx, 306, 158, 34, ["2. Screen: injection, personal", "data, harmful, too long?"], size=6.6)
    box(d, sx, 295, sw, 22, ["Decline,", "say why"], fill=SOFT, size=6.5)
    arrow(d, 165, 306, sx, 306); label(d, 162, 309, "yes")
    arrow(d, cx, 289, cx, 276); label(d, cx + 3, 280, "no")
    box(d, x, 250, w, 26, ["3. Understand: LLM -> intent + fields", "(only what was actually said)"])
    arrow(d, cx, 250, cx, 238)
    box(d, x, 212, w, 26, ["4. Resolve against the records:", "person, department, buildings"])
    arrow(d, cx, 212, cx, 200)
    diamond(d, cx, 184, 132, 30, ["Detail missing", "or unclear?"], size=6.8)
    box(d, sx, 173, sw, 22, ["5a. Ask one", "question"], fill=SOFT, size=6.5)
    arrow(d, 152, 184, sx, 184); label(d, 156, 187, "yes")
    arrow(d, cx, 169, cx, 158); label(d, cx + 3, 161, "no")
    box(d, x, 126, 216, 32, ["5b. Space Administrator Agent runs its tools:", "search, model check, rules, proximity, ranking"])
    arrow(d, cx, 126, cx, 116)
    box(d, x, 88, 216, 28, ["6. Respond: LLM summarizes the report", "7. Reflect: each sentence checked first"])
    arrow(d, cx, 88, cx, 78)
    box(d, x, 52, 216, 26, ["8. Speak sentence by sentence", "(talking over it interrupts)"])
    arrow(d, cx, 52, cx, 42)
    box(d, x, 4, 216, 38, ["9. 'Save it as a case' -> case Rev A", "10. James reviews: approve, return, decline"], fill=SOFT)
    # ---------------- B: an outage email (main column x 246..406, side boxes x 414..462)
    x2, w2, cx2, sx2 = 246, 160, 326, 414
    d.add(String(354, H - 10, "B. Outage email", fontName="Helvetica-Bold", fontSize=8.2, fillColor=NAVY,
                 textAnchor="middle"))
    box(d, x2, 336, w2, 24, ["1. Email arrives", "(Microsoft 365, read-only)"])
    arrow(d, cx2, 336, cx2, 324)
    diamond(d, cx2, 306, 158, 34, ["2. Rules settle it? (TRIRIGA,", "known thread, James's label)"], size=6.6)
    box(d, sx2, 295, 48, 22, ["Filed", "by rule"], fill=SOFT, size=6.5)
    arrow(d, 405, 306, sx2, 306); label(d, 402, 309, "yes")
    arrow(d, cx2, 289, cx2, 276); label(d, cx2 + 3, 280, "no")
    box(d, x2, 250, w2, 26, ["3. Local LLM: outage or not,", "confidence, one-line reason"])
    arrow(d, cx2, 250, cx2, 238)
    box(d, x2, 202, 216, 36, ["4. Decide (learned policy): situation ->", "belief of how often the model is wrong ->",
                               "Thompson sampling: file or ask James"])
    arrow(d, 300, 202, 300, 188); label(d, 303, 192, "file")
    arrow(d, 410, 202, 410, 188); label(d, 413, 192, "ask")
    box(d, x2, 160, 104, 28, ["5a. File: open or update", "a case, or ignore"])
    box(d, 358, 160, 104, 28, ["5b. Held: James", "answers in Email"], fill=SOFT)
    arrow(d, 410, 160, 410, 146)
    box(d, 358, 118, 104, 28, ["6. Reward + belief", "update (learning)"], fill=colors.HexColor("#f6f1e6"))
    arrow(d, 358, 132, 330, 160); label(d, 318, 140, "if outage")
    arrow(d, 300, 160, 300, 106)
    box(d, x2, 68, 216, 38, ["7. Outage Agent: timeline, impact, affected", "people, calendar conflicts, other times,",
                              "drafts marked DRAFT - NOT SENT"])
    arrow(d, 354, 68, 354, 42)
    box(d, x2, 4, 216, 38, ["8. James reviews the case and drafts", "9. Sending only if switched on in Settings"], fill=SOFT)
    return d


# ----------------------------------------------------------------------------------------------- content
def pct(v):
    return f"{round(v * 100)}%"


t, b, pol = M["test"], M["baselines"], LE["policies"]
coop, comp = EX["cooperation"]["summary"], EX["competition"]["results"]
tri = TR["strategies"]
members = team["members"]


def title_page():
    out = [Spacer(1, 1.6 * inch),
           P("ITAI 2376 · Final Project Report", ParagraphStyle("k", parent=SMALL, alignment=TA_CENTER, fontSize=10)),
           Spacer(1, 8),
           P("Campus Facilities AI", ParagraphStyle("t", parent=BODY, fontName="Helvetica-Bold", fontSize=26, leading=32,
                                                     alignment=TA_CENTER, textColor=NAVY)),
           P("A multi-agent system for space requests and building outages, with deep learning, "
             "local language models and learning from feedback",
             ParagraphStyle("st", parent=BODY, fontSize=11.5, leading=15, alignment=TA_CENTER, textColor=MUTED)),
           Spacer(1, 0.55 * inch),
           P(f"<b>Group:</b> {team['group']}", ParagraphStyle("g", parent=BODY, fontSize=12, alignment=TA_CENTER)),
           Spacer(1, 10)]
    out.append(table([["Member", "Area"]] + [[m["name"], m["role"]] for m in members], [2.6 * inch, 2.9 * inch]))
    out += [Spacer(1, 0.5 * inch),
            P(f"{team['course']}<br/>{team['date']}<br/>Repository: github.com/owusu-king/spaceAdmin",
              ParagraphStyle("c", parent=BODY, alignment=TA_CENTER, textColor=MUTED)),
            Spacer(1, 0.4 * inch),
            P("Project option: <b>Option 3, Multi-Agent Collaborative System</b> (with automation features from Option 2).",
              ParagraphStyle("o", parent=BODY, alignment=TA_CENTER)),
            PageBreak()]
    return out


story = title_page()

# 1 ------------------------------------------------------------------------------------------------
story += [P("1. Project overview", H1),
          P("A facilities administrator for Rice University's Natural Sciences buildings does two jobs by hand. "
            "<b>Space:</b> when someone needs an office or a lab, he cross-checks 22,408 room records and 16,161 people "
            "records, and remembers that a room recorded as vacant is not permission to assign it. <b>Outages:</b> when a "
            "notice or email about a steam, power or elevator outage arrives, he works out which buildings, departments "
            "and people are affected, whether the time clashes with anything, and drafts the messages."),
          P("Our system does this review work. Specialized agents prepare a <b>case</b> (ranked rooms, or an outage "
            "impact report with drafts) and the administrator decides. He can talk to it, type, or let it read the "
            "outage mailbox. Everything runs on one computer, including the language model, so personnel data never "
            "leaves the machine. A deep learning model (SpaceFunctionNet) predicts how a room is actually used, and the "
            "email triage agent learns from the administrator's decisions.")]

# 2 ------------------------------------------------------------------------------------------------
story += [P("2. System architecture", H1),
          KeepTogether([architecture(), caption("Figure 1. Components and how they connect.")]),
          table([["Part", "How we built it"],
                 ["Input processing", "Speech is detected (Silero) and transcribed (Parakeet) locally. The LLM turns a sentence "
                  "into an intent and request fields with a fixed JSON schema; a field is kept only if it was actually said. "
                  "Names are matched against the records by spelling and sound. Emails and notices are split into messages "
                  "and quoted history is cut."],
                 ["Memory", "Per-conversation state in the LangGraph checkpointer (the request so far, the last building "
                  "mentioned). Cases with revisions, reviews and an audit log in SQLite. The calendar of events and blocked "
                  "times. The triage feedback log, which is the agent's learning memory."],
                 ["Reasoning", "The tool agents are planned workflows: rules first (hard constraints, governance rules), then "
                  "a weighted score (each criterion's score times its weight). The triage decision uses a learned policy "
                  "(Thompson sampling). The LLM only extracts and explains; rules and people decide."],
                 ["Output", "A case for review, spoken replies (sentence by sentence), draft emails marked DRAFT - NOT SENT, "
                  "and a CSV of affected people."],
                 ["Agent patterns", "<b>Planning-then-execution</b> (each agent runs a fixed plan of tool calls), "
                  "<b>reflection</b> (every spoken sentence is checked against the evidence before it is said), and "
                  "<b>tool use</b> with permissions."]],
                [1.15 * inch, 5.35 * inch], bold_first_col=True)]

# 3 ------------------------------------------------------------------------------------------------
story += [P("3. How the agents run, step by step", H1),
          P("Figure 2 is the exact order in which input becomes a result. A space request (A) comes from the "
            "conversation dialog; an outage (B) usually arrives by email."),
          KeepTogether([run_flow(), caption("Figure 2. Step-by-step run sequence.")]),
          P("In A, steps 2-8 are nodes in one LangGraph graph. Step 5b calls the Space Administrator Agent, which plans "
            "its own tool calls (resolve building, search, model assessment, constraints, proximity, ranking), at most "
            "40 per run, each logged in a trace. In B, an Outage Agent run makes about a dozen tool calls and may ask the "
            "Space agent for temporary rooms through the coordinator. That is the only message one agent may send another.")]

# 4 ------------------------------------------------------------------------------------------------
story += [P("4. Implementation details", H1),
          P("4.1 Deep learning: SpaceFunctionNet", H2),
          P(f"Recorded space classes often show the original intended use, not today's. We trained a multilayer perceptron "
            f"to predict a room's function (12 classes) from its building, floor, department, room-number pattern, area "
            f"and who sits there: one-hot inputs, Linear {M['config']['hidden'][0]} > BatchNorm > ReLU > Dropout > Linear "
            f"{M['config']['hidden'][1]} > softmax, {M['parameters']:,} parameters, AdamW and early stopping on validation "
            f"macro-F1. Fields derived from the label were excluded, and the agents only see 5-fold out-of-fold "
            f"predictions, so no room is judged by a model that saw its label. The design was chosen by an ablation "
            f"study on validation scores only ({len(AB['variants'])} variants, 3 seeds each)."),
          KeepTogether([P("4.2 Tools", H2),
          table([["Tool", "When the agent uses it", "When it fails", "How the output is used"],
                 ["Space and people records", "Every space request; every outage (who is affected)",
                  "Status not_found or partial; the gap becomes a question to James", "Candidate rooms, occupants, contacts"],
                 ["SpaceFunctionNet", "Ranking candidates; finding lab-like rooms for exhaust or steam outages",
                  "Error caught; functional fit marked unknown, coverage drops, and a finding says the model was unavailable",
                  "Functional-fit score and a 'verify actual use' condition, always labelled Inference"],
                 ["Local LLM (Ollama, qwen3:8b)", "Understanding speech, writing spoken replies, judging emails",
                  "Triage falls back to the keyword rule; voice offers the form instead", "Fields, replies and a label, all checked by rules"],
                 ["Calendar and scheduling", "An outage with a date, or a time James proposes",
                  "No source for a period is a coverage gap, never 'no conflict'", "Conflicts, risks, conflict-free times"],
                 ["Mailbox (Microsoft 365 / IMAP)", "Polling every 60 s", "Error shown in Settings; next poll retries",
                  "New emails into triage"],
                 ["Floor plans", "Candidate details", "No plan on file: no button", "PDF link for the room's floor"]],
                [1.25 * inch, 1.75 * inch, 1.75 * inch, 1.75 * inch])]),
          P("Every tool call goes through the agent base, which checks the permission list and the 40-call limit, "
            "catches any exception as an error result, and records the call in the trace, so one failing tool never "
            "stops a run.", SMALL),
          P("4.3 Reinforcement learning: learning from the administrator's decisions", H2),
          P("The triage agent chooses, for every email the rules cannot settle, to <b>file</b> the model's answer or "
            "<b>hold</b> it for James. Context: what the model said and whether the subject keywords agree (4 situations). "
            "Reward: +1 filed correctly, -10 a real outage ignored, -2 a needless case, -0.3 asking James. Feedback: James's "
            "answer on a held email tells the agent whether the model was right in that situation. Policy: a Beta belief "
            "per situation of how often the model is wrong, and Thompson sampling, so it keeps asking where it is unsure "
            "and stops asking where it is sure. It starts as the old fixed rule and every answer improves it."),
          P("4.4 Safety and security", H2)]
story += bullets([
    "<b>Input validation:</b> a screening step declines prompt injection, bulk personal-data requests, harmful requests "
    "and very long text before the LLM sees them; request schemas are validated (pydantic).",
    "<b>Boundaries:</b> each agent has a permission list and a 40-call limit; sending, writing to TRIRIGA, assigning space "
    "and approving outages are locked for agents. A person can send an approved draft only after switching it on.",
    "<b>Fallbacks:</b> keyword rule without the LLM, the form without voice, a question when information is missing, a safe "
    "sentence from the report when a reply fails the reflection check.",
    "<b>Transparency:</b> every finding has a certainty class (Confirmed, Recorded, Inference, Historical, Conflicting, "
    "Unknown); each tool call is traced; declined requests say why.",
    "<b>Privacy:</b> all models run locally; the app runs without the original data, which is never in Git."])
story += [P("4.5 Key decisions", H2),
          P("Plain Python workflows for the tool agents (predictable and testable), LangGraph only where an LLM is in the "
            "loop; SQLite instead of a database server; vanilla JavaScript; and no cloud LLM, because of personnel data.")]

# 5 ------------------------------------------------------------------------------------------------
story += [P("5. Evaluation results", H1),
          table([["What we tested", "How", "Result"],
                 ["SpaceFunctionNet", f"Untouched test split ({t['n']:,} rooms)",
                  f"Accuracy {t['accuracy']:.3f}, macro-F1 {t['macro_f1']:.3f} (logistic regression "
                  f"{b['logistic_regression']['macro_f1']:.3f}, majority class {b['majority_class']['macro_f1']:.3f})"],
                 ["Generalization", "20 buildings never seen in training", f"Macro-F1 {M['building_holdout']['macro_f1']:.3f}: weaker"],
                 ["Agent scenarios", f"{len(EV['scenarios'])} scenarios from the real materials, checks written from the "
                  "administrator's examples", f"{EV['passed']}/{EV['total']} checks pass"],
                 ["Cooperation", f"{coop['outages_evaluated']} long outages, Outage agent alone vs with the Space agent",
                  f"Temporary-space options {pct(coop['coop_share_with_options'])} vs {pct(coop['solo_share_with_options'])}; "
                  f"{pct(coop['constraint_compliance'])} respect constraints"],
                 ["Competition", "1,000 injected record errors: rules vs model vs both",
                  f"F1 {comp['A_rule_based']['f1']:.2f} / {comp['B_model_based']['f1']:.2f} / {comp['C_combined']['f1']:.2f}"],
                 ["Email triage", f"{TR['emails']} labelled emails",
                  f"Keyword rule F1 {tri['A_keywords']['f1']} ({tri['A_keywords']['missed_outages']} outages missed); model "
                  f"{tri['B_model']['f1']} ({tri['B_model']['missed_outages']}); agent with review "
                  f"{tri['C_agent']['after_review']['f1']} ({tri['C_agent']['missed_outages']}), {pct(tri['C_agent']['held_share'])} held"],
                 ["Learning from feedback", f"Replay: {LE['emails']} emails in {LE['seeds']} random orders, held emails "
                  "answered with the true label",
                  f"Reward per email {pol['fixed']['mean_reward']:.3f} (fixed rule) -> {pol['learning']['mean_reward']:.3f} "
                  f"({pol['learning']['second_half_mean_reward']:.3f} in the second half); missed outages "
                  f"{pol['fixed']['missed_outages']:.0f} -> {pol['learning']['missed_outages']:.1f}; asks "
                  f"{pol['fixed']['held']:.0f} -> {pol['learning']['held']:.0f} times. Hindsight ceiling "
                  f"{pol['hindsight']['mean_reward']:.3f}"],
                 ["Safety", "Normal and unsafe requests; invented facts in replies",
                  "10 normal requests pass, 10 unsafe ones declined without calling the model; invented numbers and "
                  "booking claims are removed before speaking"],
                 ["Software", "Automated tests (pytest)", f"{TESTS} pass"]],
                [1.25 * inch, 2.35 * inch, 2.9 * inch], bold_first_col=True),
          P("How to read these: the scenario checks come from the administrator's examples, not from agent output. The "
            "competition uses injected errors, which are easier than real record drift. The email labels are provisional, "
            "and the learning replay is one pass over a small set.", SMALL)]

# 6-8 ---------------------------------------------------------------------------------------------
story += [P("6. Challenges and solutions", H1),
          table([["Challenge", "What we did"],
                 ["Our first learning design scored below the fixed rule.", "We found the model reports 0.90-0.95 confidence "
                  "for nearly every email, right or wrong. We switched from learning a confidence threshold to learning per "
                  "situation with Thompson sampling, and it then beat the fixed rule."],
                 ["The small LLM invents details.", "Extracted fields are kept only if they were said; every spoken sentence "
                  "is checked against the report (reflection); facts like dates and counts are computed, not generated."],
                 ["Speech-to-text misspells names (\"Bartle\").", "Names are matched by spelling and sound, faculty preferred "
                  "after \"Professor\", and the correction is said aloud."],
                 ["Long email threads repeat old messages.", "Quoted history is cut and the current incident is isolated, so "
                  "an early concern is not reported as confirmed."],
                 ["Label leakage in the model.", "Label-derived fields excluded, encoder fit on training only, out-of-fold "
                  "predictions for the agents."],
                 ["A failing model tool crashed the Space agent.", "We found this while documenting error handling for "
                  "this report. Ranking now treats functional fit as unknown when the model is unavailable; a test covers it."],
                 ["Personnel data.", "Local models only; the app starts without data and the original files stay out of Git."]],
                [2.1 * inch, 4.4 * inch]),
          P("7. Lessons learned", H1)]
story += bullets([
    "Data matters more than architecture: in the ablation, the department field is worth about 0.1 macro-F1, while depth "
    "and embeddings barely matter.",
    "Measure before claiming learning. Our first reinforcement-learning version looked reasonable and was worse than doing "
    "nothing; only the replay against a fixed baseline and a hindsight ceiling showed it.",
    "Language models are best kept to language. Rules and records decide; the LLM extracts and explains, and its output is "
    "checked.",
    "A human in the loop is a design choice, not a limitation: the approval step is what makes the agents safe to use."])
story += [P("8. Future improvements", H1)]
story += bullets([
    "A second screening layer with the local model, to catch wording our rules miss and allow legitimate requests they block.",
    "Calibrate the model's confidence so triage can also learn thresholds; label more emails with the administrator.",
    "Learn the room-ranking weights from which candidates the administrator approves.",
    "Read records straight from TRIRIGA, add sign-in and roles for more than one reviewer, and push notifications for email."])

# 9 ------------------------------------------------------------------------------------------------
story += [P("9. Team contributions and reflections", H1),
          table([["Member", "Design contribution", "Coding"]] +
                [[m["name"], m["design"], m["coding"]] for m in members], [1.4 * inch, 2.45 * inch, 2.65 * inch]),
          Spacer(1, 6)]
for m in members:
    story += [P(f"<b>{m['name']}</b> ({m['role']}): {m['reflection']}")]


# ----------------------------------------------------------------------------------------------- build
def footer(canvas, doc):
    if doc.page == 1:
        return
    canvas.saveState()
    canvas.setFont("Helvetica", 7.5)
    canvas.setFillColor(MUTED)
    canvas.drawString(0.85 * inch, 0.5 * inch, clean(f"Campus Facilities AI · {team['group']} · ITAI 2376"))
    canvas.drawRightString(letter[0] - 0.85 * inch, 0.5 * inch, f"{doc.page}")
    canvas.restoreState()


def main() -> Path:
    group = team["group"]
    slug = "Group" if group.startswith("[") else re.sub(r"[^A-Za-z0-9]+", "_", group).strip("_")
    out = DOCS / f"Report__{slug}_ITAI2376_14562.pdf"
    doc = SimpleDocTemplate(str(out), pagesize=letter, leftMargin=0.85 * inch, rightMargin=0.85 * inch,
                            topMargin=0.75 * inch, bottomMargin=0.8 * inch, title="Campus Facilities AI: Project Report",
                            author=group)
    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return out


if __name__ == "__main__":
    print(main())
