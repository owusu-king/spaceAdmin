"""Learning from James's decisions: the reinforcement-learning element of the email triage agent.

For every email the rules cannot settle, the triage agent chooses between two actions:

    file   act on the local model's answer (open an outage case, or ignore the email)
    hold   ask James ("To review" in Outages → Email)

Context   the model's label and whether the keyword rule agrees with it. Four contexts:
          outage_agree, outage_disagree, not_agree, not_disagree.
Reward    filed correctly +1 · filed and a real outage was ignored -10 (the costly mistake) ·
          filed and a non-outage opened a case -2 · held -0.3 (James's time).
Belief    per context, how often the model is wrong there: a Beta(wrong + a, right + b) distribution. The prior
          (a, b) encodes the starting rule: in the three contexts the old rule filed, "wrong about 1 time in 10"
          (10 pseudo-emails); when the model says "not an outage" but the subject suggests one, "no idea" (Beta(1, 1)).
Policy    filing is worth it when the expected reward of filing beats holding:
              (1 - p)·1 + p·penalty > -0.3   ⇔   p < cutoff   (0.118 for "not an outage", 0.433 for "outage")
          Thompson sampling: draw p from the belief and file when the draw is below the cutoff. Uncertain contexts
          are explored (held, so James's answer teaches the agent); settled contexts stop being asked about.
          A model that is itself unsure (confidence < 0.75) is always held.
Feedback  James's label on a held email: the model was right or wrong in that context. The belief updates at
          once; the policy improves with it. Every experience is stored, so learning survives a restart.

The offline replay (python -m app.learning_eval) feeds the 379 labelled emails through this loop with the true
labels as James's answers, and compares it with the fixed starting rule.
"""
from __future__ import annotations

import json
import random
import threading
from datetime import datetime

from app.logging_setup import get_logger, kv

log = get_logger("services.triage_learning")

REWARD = {"correct": 1.0, "missed_outage": -10.0, "false_alarm": -2.0, "hold": -0.3}
CONTEXTS = ("outage_agree", "outage_disagree", "not_agree", "not_disagree")
PRIOR = {"outage_agree": (1, 9), "outage_disagree": (1, 9), "not_agree": (1, 9), "not_disagree": (1, 1)}
UNSURE = 0.75                                     # below this model confidence the email is always held


def context(model_label: str, keywords_label: str) -> str:
    side = "outage" if model_label == "outage" else "not"
    return f"{side}_{'agree' if model_label == keywords_label else 'disagree'}"


def file_reward(model_label: str, truth: str) -> float:
    """Reward of acting on the model's answer, once the true label is known."""
    if model_label == truth:
        return REWARD["correct"]
    return REWARD["missed_outage"] if truth == "outage" else REWARD["false_alarm"]


def cutoff(ctx: str) -> float:
    """The error rate above which holding beats filing in this context."""
    penalty = REWARD["false_alarm"] if ctx.startswith("outage") else REWARD["missed_outage"]
    return (REWARD["correct"] - REWARD["hold"]) / (REWARD["correct"] - penalty)


class TriagePolicy:
    """The learning policy. store: a CaseStore whose database keeps the experiences (None = in memory only).
    explore=False acts greedily on the belief (no sampling)."""

    def __init__(self, store=None, seed: int | None = None, explore: bool = True) -> None:
        self.store, self.explore = store, explore
        self.rng = random.Random(seed)
        self._lock = threading.Lock()
        self.memory: list[dict] = []
        if store is not None:
            store.db.executescript("""
                CREATE TABLE IF NOT EXISTS triage_feedback (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT, message_id TEXT,
                    context TEXT, model_label TEXT, confidence REAL, keywords_label TEXT, truth TEXT,
                    greedy TEXT, reward REAL);
            """)
            store.db.commit()
        self.counts = {c: [0, 0] for c in CONTEXTS}                  # wrong, right
        for r in self._rows():
            self.counts[r["context"]][0 if r["model_label"] != r["truth"] else 1] += 1

    # ------------------------------------------------------------------ belief
    def _rows(self) -> list[dict]:
        if self.store is None:
            return list(self.memory)
        return [dict(r) for r in self.store.db.execute("SELECT * FROM triage_feedback ORDER BY id").fetchall()]

    def belief(self, ctx: str) -> tuple[float, float]:
        a, b = PRIOR[ctx]
        wrong, right = self.counts[ctx]
        return a + wrong, b + right

    def error_rate(self, ctx: str) -> float:
        a, b = self.belief(ctx)
        return a / (a + b)

    def greedy(self, ctx: str) -> str:
        return "file" if self.error_rate(ctx) < cutoff(ctx) else "hold"

    # ------------------------------------------------------------------ acting
    def act(self, model_label: str, confidence: float, keywords_label: str) -> tuple[str, str]:
        """('file' | 'hold', why)."""
        ctx = context(model_label, keywords_label)
        if confidence < UNSURE:
            return "hold", "model unsure"
        if not self.explore:
            return (self.greedy(ctx), "learned")
        p = self.rng.betavariate(*self.belief(ctx))                   # Thompson sampling
        if p < cutoff(ctx):
            return "file", ""
        return "hold", "learned" if self.greedy(ctx) == "hold" else "spot check"

    # ------------------------------------------------------------------ learning
    def feedback(self, model_label: str, confidence: float, keywords_label: str, truth: str,
                 message_id: str | None = None) -> dict:
        """James labelled a held email: score what the greedy policy would have done, then update the belief."""
        ctx = context(model_label, keywords_label)
        with self._lock:
            greedy = "file" if confidence >= UNSURE and self.greedy(ctx) == "file" else "hold"
            reward = file_reward(model_label, truth) if greedy == "file" else REWARD["hold"]
            before = self.greedy(ctx)
            self.counts[ctx][0 if model_label != truth else 1] += 1
            row = {"ts": datetime.now().isoformat(timespec="seconds"), "message_id": message_id, "context": ctx,
                   "model_label": model_label, "confidence": confidence, "keywords_label": keywords_label,
                   "truth": truth, "greedy": greedy, "reward": reward}
            if self.store is None:
                self.memory.append(row)
            else:
                with self.store._lock:
                    self.store.db.execute(
                        "INSERT INTO triage_feedback (ts, message_id, context, model_label, confidence, keywords_label, "
                        "truth, greedy, reward) VALUES (?,?,?,?,?,?,?,?,?)", tuple(row.values()))
                    self.store.db.commit()
            after = self.greedy(ctx)
        log.info("triage feedback " + kv(context=ctx, truth=truth, greedy=greedy, reward=reward,
                                         error_rate=round(self.error_rate(ctx), 3), policy=f"{before}->{after}"))
        return {"context": ctx, "greedy": greedy, "reward": reward, "policy": {"before": before, "after": after}}

    def state(self) -> dict:
        return {c: {"action": self.greedy(c), "error_rate": round(self.error_rate(c), 3), "cutoff": round(cutoff(c), 3),
                    "evidence": sum(self.counts[c])} for c in CONTEXTS}

    def summary(self) -> dict:
        rows = self._rows()
        start = TriagePolicy(None, explore=False)
        return {"contexts": self.state(), "start": start.state(), "reward": REWARD, "feedback": len(rows),
                "history": [{"n": i + 1, "reward": r["reward"], "context": r["context"], "truth": r["truth"],
                             "ts": r["ts"]} for i, r in enumerate(rows)]}
