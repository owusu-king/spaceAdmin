"""The triage agent learns from James's decisions: rewards, beliefs, Thompson sampling, persistence."""
from datetime import datetime

from app.integrations.email import EmailIntake, InboundEmail
from app.integrations.triage import decide, keyword_verdict
from app.services.cases import CaseStore
from app.services.triage_learning import REWARD, TriagePolicy, context, cutoff, file_reward


def test_rewards_make_a_missed_outage_the_costly_mistake():
    assert file_reward("outage", "outage") == REWARD["correct"] == 1
    assert file_reward("not_outage", "outage") == REWARD["missed_outage"] < REWARD["false_alarm"] < REWARD["hold"] < 0
    assert context("outage", "outage") == "outage_agree" and context("not_outage", "outage") == "not_disagree"
    assert cutoff("not_agree") < cutoff("outage_agree")          # ignoring by mistake is costlier: needs a surer model


def test_starting_policy_is_the_old_rule():
    p = TriagePolicy(None, explore=False)
    assert p.act("outage", 0.95, "outage")[0] == "file"
    assert p.act("not_outage", 0.95, "not_outage")[0] == "file"
    assert p.act("outage", 0.95, "not_outage")[0] == "file"
    assert p.act("not_outage", 0.95, "outage")[0] == "hold"      # model and subject disagree: ask James
    assert p.act("outage", 0.5, "outage") == ("hold", "model unsure")


def test_policy_learns_to_ask_where_the_model_misses_outages():
    p = TriagePolicy(None, explore=False)
    for truth in ["outage", "not_outage", "not_outage", "outage", "not_outage"]:      # 2 misses in 5
        p.feedback("not_outage", 0.95, "not_outage", truth)
    assert p.state()["not_agree"]["action"] == "hold"
    assert p.act("not_outage", 0.95, "not_outage") == ("hold", "learned")


def test_policy_stops_asking_where_the_model_proves_right():
    p = TriagePolicy(None, explore=False)
    assert p.state()["not_disagree"]["action"] == "hold"
    for _ in range(30):
        p.feedback("not_outage", 0.95, "outage", "not_outage")
    assert p.state()["not_disagree"]["action"] == "file"


def test_thompson_sampling_explores_uncertain_situations_only():
    p = TriagePolicy(None, seed=3)
    asked = sum(p.act("not_outage", 0.95, "not_outage")[0] == "hold" for _ in range(400)) / 400
    assert 0.1 < asked < 0.6                                     # unsure belief: sometimes asks (a spot check)
    for _ in range(60):
        p.feedback("not_outage", 0.95, "not_outage", "not_outage")
    asked = sum(p.act("not_outage", 0.95, "not_outage")[0] == "hold" for _ in range(400)) / 400
    assert asked < 0.02                                          # settled: hardly ever asks


def test_decide_step_uses_the_policy():
    p = TriagePolicy(None, explore=False)
    for _ in range(5):
        p.feedback("not_outage", 0.95, "not_outage", "outage")
    v = decide({"label": "not_outage", "by": "model", "confidence": 0.95, "reason": "newsletter"}, keyword_verdict("Hello"), p)
    assert v["label"] == "review" and v["reason"].startswith("learned to ask") and v["model_label"] == "not_outage"


def test_feedback_is_stored_and_learning_survives_a_restart(tmp_path):
    store = CaseStore(tmp_path / "l.db")
    p = TriagePolicy(store, explore=False)
    for _ in range(4):
        out = p.feedback("not_outage", 0.95, "not_outage", "outage", "m")
    assert out["greedy"] == "hold" and out["reward"] == REWARD["hold"]
    again = TriagePolicy(store, explore=False)                   # restart: the belief is rebuilt from the log
    assert again.state() == p.state() and again.summary()["feedback"] == 4


def test_james_decision_on_a_held_email_is_feedback(system, tmp_path):
    class Source:
        mode = "replay"
        def __init__(self): self.queue = []
        def health_check(self): return {"status": "ok"}
        def fetch(self, limit): out, self.queue = self.queue[:limit], self.queue[limit:]; return out

    def clf(sender, subject, body):
        return {"label": "outage", "by": "model", "confidence": 0.55, "reason": "unsure"}
    store = CaseStore(tmp_path / "i.db")
    policy = TriagePolicy(store, seed=1)
    intake = EmailIntake(Source(), system, store, classifier_factory=lambda: clf, policy=policy)
    intake.source.queue = [InboundEmail("x", "A <a@rice.edu>", "Odd smell near the dock", datetime(2026, 11, 20), "Smells.")]
    assert intake.poll(5)["held"] == 1
    out = intake.decide("x", "not_outage", "James")
    assert out["learning"]["context"] == "outage_disagree"
    assert policy.summary()["feedback"] == 1
