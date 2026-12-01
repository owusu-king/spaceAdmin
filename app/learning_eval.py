"""Does the triage agent learn from James's decisions? An offline replay.

Run:  python -m app.learning_eval          (seconds; results in data/learning_eval.json, shown on the Agents page)
Needs data/triage_predictions.json, made once with the local model:  python -m app.triage_eval --predictions

The labelled emails arrive one by one in a random order. For each email the rules cannot settle, a policy files
the model's answer or holds the email for James; a held email is answered with its true label, as James would
answer it in the Email dialog. Three policies earn the reward of every action they take:

    fixed       the starting rule, never changes (what the agent did before learning)
    learning    TriagePolicy: Thompson sampling, learns from every held email
    hindsight   the best fixed choice per situation, picked after seeing every label: a ceiling, not a policy
                anyone could run

The replay runs SEEDS different orders and reports means, the learning curve and the policy it ends with.
"""
from __future__ import annotations

import json
import random
from collections import Counter
from datetime import datetime

from app.config import DATA_DIR
from app.logging_setup import get_logger
from app.services.triage_learning import CONTEXTS, PRIOR, REWARD, UNSURE, TriagePolicy, context, file_reward

log = get_logger("learning_eval")
SEEDS = 20
WINDOW = 50                    # rolling window for the learning curve (emails)


def load_rows() -> tuple[list[dict], dict]:
    f = DATA_DIR / "triage_predictions.json"
    if not f.exists():
        raise FileNotFoundError("Run: python -m app.triage_eval --predictions  (needs Ollama and datares/)")
    d = json.loads(f.read_text(encoding="utf-8"))
    rows = [r for r in d["rows"] if not r["rule"] and r["model"] is not None]
    meta = {"model": d["model"], "labelled": d["emails"], "settled_by_rules": sum(r["rule"] for r in d["rows"]),
            "model_errors": sum(not r["rule"] and r["model"] is None for r in d["rows"])}
    return rows, meta


class Fixed:
    """A policy that never learns: one action per context (and always hold when the model is unsure)."""

    def __init__(self, actions: dict) -> None:
        self.actions = actions

    def act(self, model_label, confidence, keywords_label):
        return ("hold", "") if confidence < UNSURE else (self.actions[context(model_label, keywords_label)], "")


def replay(rows: list[dict], policy, learn: bool) -> dict:
    steps, holds, missed, false_alarms = [], 0, 0, 0
    for r in rows:
        conf = r["confidence"] or 0.0
        action, _ = policy.act(r["model"], conf, r["keywords"])
        if action == "hold":
            holds += 1
            reward = REWARD["hold"]
            if learn:
                policy.feedback(r["model"], conf, r["keywords"], r["truth"])     # James answers the held email
        else:
            reward = file_reward(r["model"], r["truth"])
            missed += r["model"] != r["truth"] and r["truth"] == "outage"
            false_alarms += r["model"] != r["truth"] and r["truth"] == "not_outage"
        steps.append(reward)
    n, half = len(rows), len(rows) // 2
    return {"total_reward": round(sum(steps), 2), "mean_reward": round(sum(steps) / n, 4),
            "second_half_mean_reward": round(sum(steps[half:]) / (n - half), 4),
            "held": holds, "missed_outages": int(missed), "false_alarms": int(false_alarms), "steps": steps,
            "final": policy.state() if learn else None}


def hindsight_actions(rows: list[dict]) -> dict:
    out = {}
    for c in CONTEXTS:
        ex = [r for r in rows if context(r["model"], r["keywords"]) == c and (r["confidence"] or 0) >= UNSURE]
        filed = sum(file_reward(r["model"], r["truth"]) for r in ex)
        out[c] = "file" if filed > len(ex) * REWARD["hold"] else "hold"
    return out


def run(seeds: int = SEEDS, save: bool = True) -> dict:
    rows, meta = load_rows()
    n = len(rows)
    start = TriagePolicy(None, explore=False).state()
    fixed, best = Fixed({c: start[c]["action"] for c in CONTEXTS}), Fixed(hindsight_actions(rows))
    out = {"fixed": [], "learning": [], "hindsight": []}
    for seed in range(seeds):
        order = rows[:]
        random.Random(seed).shuffle(order)
        out["fixed"].append(replay(order, fixed, learn=False))
        out["learning"].append(replay(order, TriagePolicy(None, seed=seed), learn=True))
        out["hindsight"].append(replay(order, best, learn=False))

    def mean(key, name):
        return round(sum(x[key] for x in out[name]) / seeds, 3)

    def curve(name):                       # mean over seeds of the rolling average reward
        return [round(sum(sum(x["steps"][i - WINDOW:i]) / WINDOW for x in out[name]) / seeds, 4)
                for i in range(WINDOW, n + 1, 5)]

    final = {c: {"action": Counter(x["final"][c]["action"] for x in out["learning"]).most_common(1)[0][0],
                 "seeds_agreeing": Counter(x["final"][c]["action"] for x in out["learning"]).most_common(1)[0][1],
                 "error_rate": round(sum(x["final"][c]["error_rate"] for x in out["learning"]) / seeds, 3)}
             for c in CONTEXTS}
    res = {
        "generated": datetime.now().isoformat(timespec="seconds"), **meta, "emails": n, "seeds": seeds,
        "reward": REWARD, "prior": PRIOR, "start": start, "hindsight": best.actions,
        "context_counts": dict(Counter(context(r["model"], r["keywords"]) for r in rows)),
        "policies": {name: {k: mean(k, name) for k in ("total_reward", "mean_reward", "second_half_mean_reward",
                                                       "held", "missed_outages", "false_alarms")} for name in out},
        "curve": {"window": WINDOW, "x": list(range(WINDOW, n + 1, 5)),
                  "fixed": curve("fixed"), "learning": curve("learning"), "hindsight": curve("hindsight")},
        "final": final,
        "caveats": ["Labels are provisional (to be confirmed by James).",
                    "One pass over the labelled emails; a live mailbox gives feedback more slowly.",
                    "The model's confidence is nearly always 0.90-0.95, so it cannot separate right from wrong answers; "
                    "the agent learns per situation instead.",
                    "The reward values are design choices: a missed outage costs ten times a correct filing."],
    }
    if save:
        (DATA_DIR / "learning_eval.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    log.info("learning replay " + " ".join(f"{k}={v['mean_reward']}" for k, v in res["policies"].items()))
    return res


if __name__ == "__main__":
    r = run()
    print(json.dumps({k: r[k] for k in ("emails", "context_counts", "hindsight", "policies", "final")}, indent=1))
