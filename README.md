# Campus Facilities AI — Space Administration & Outage Intelligence

A working decision-support application for Rice University facilities administration (Natural Sciences group), built for our
Deep Learning course. Two intelligent agents, a trained neural network and a professional web interface help a facilities
administrator (James) **find and assess space** and **coordinate infrastructure outages**, using the real records and
correspondence he supplied. The agents prepare analyses and drafts; a human always reviews and approves.

**Group:** King's Group · ITAI 2376 Deep Learning · Section 14562

| Member | Area | Design contribution | Coding | Reflection |
|---|---|---|---|---|
| King Owusu | Deep learning model | Prediction task and features, leakage rules, ablation study design | `app/data/loader.py`, `app/ml/`, notebook 01, Model page | In the report, §9 |
| Louis Delgado | Space agent and voice assistant | Ranking and proximity rules, voice conversation graph, request screening, reflection check | `app/agents/space_agent.py`, `app/voice/`, `web/js/voice.js` | In the report, §9 |
| Esther Odaibo | Outage agent, email triage and learning | Outage workflow, email triage graph, reward and learning policy | `app/agents/outage_agent.py`, `app/data/notices.py`, `app/services/scheduling.py`, `events.py`, `triage_learning.py`, `app/integrations/`, `app/learning_eval.py` | In the report, §9 |
| Zain Ahmed | Platform, web app and evaluation | Case review flow, web interface, Settings and live connections, evaluation plan | `app/api.py`, `app/services/` (cases, settings, outbox), `app/data/records.py`, `web/`, `app/evaluation.py`, `app/experiments.py`, `tests/`, notebook 02 | In the report, §9 |


**Deliverables:** [FN_Report_KingOwusu_Group_ITAI2376_14562.pdf], demo video (`Demo__Group_ITAI2376_14562.mp4`), video script ([docs/Demo_Script__Group_ITAI2376_14562.md](docs/Demo_Script__Group_ITAI2376_14562.md)) and this repository. The report is built from `docs/team.json` with `.venv\Scripts\python docs\report\build_report.py`.

**Guides:** [docs/SETUP.md](docs/SETUP.md) (install, connect records, development tools) ·
[docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md) (design, model, agents, evaluation in detail).

## 1. What it does

A facilities administrator for Rice's Natural Sciences buildings handles two kinds of work by hand. Our system does the
review work and prepares each result as a **case**; he always makes the final decision.

- **Space requests.** He says or types what is needed ("an office near Professor Bartel, at least 120 square feet").
  The Space Administrator Agent searches 22,408 room records and 16,161 people records, checks actual use with our
  neural network, and ranks candidate rooms by fit and closeness. A recorded vacancy is never treated as permission
  to assign.
- **Outages.** A notice or email about a steam, power or elevator outage is read by the Outage Agent. It rebuilds the
  timeline, finds the affected buildings, departments and people, checks the date against the campus calendar,
  suggests other times, and drafts the messages, marked *DRAFT - NOT SENT*.
- **Email triage that learns.** Incoming mail is sorted by a triage agent. When it is unsure it asks the
  administrator, and his answers teach it when the language model can be trusted.

Everything runs on one computer, including the language model, so personnel data never leaves the machine.

**Project option:** Option 3, Multi-Agent Collaborative System, with automation features from Option 2.

## 2. Architecture

```
 Browser (pages, voice, email)  ──►  FastAPI server (app/api.py)
                                          │
        ┌─────────────────────────────────┼──────────────────────────────┐
        ▼                                 ▼                              ▼
 Voice conversation agent         Email triage agent             Records pipeline
 LangGraph + local LLM            LangGraph + local LLM          (validated snapshots)
 screen ► understand ► … ► reflect     decide = learning policy
        │                                 │
        └──────────────► Coordinator ◄────┘
                          │        │
          Space Administrator Agent   Outage Agent      (13 tools each, permissions, 40-call limit)
                          │        │
   Tools: records, SpaceFunctionNet, calendar, floor plans, drafts · Memory: cases, audit log, feedback (SQLite)
```

The Space and Outage agents are planned workflows over permitted tools. The two LangGraph agents are where the
language model (`qwen3:8b` via Ollama) is used: to understand requests, judge emails and explain results. Rules and
people make the decisions.

## 3. Course requirements

| Requirement | Where it is met |
|---|---|
| Agent with an LLM (multiple) | Voice conversation agent and email triage agent (LangGraph + local LLM); Space and Outage tool agents; a coordinator |
| Input processing | Local speech-to-text, LLM extraction to a fixed JSON schema (only what was said is kept), name matching against the records, email thread parsing |
| Memory | Conversation state per session (LangGraph checkpointer); cases with revisions and an audit log; the triage feedback log |
| Reasoning | Hard constraints, then a weighted score with separate evidence coverage; learned triage policy |
| Output | Cases for review, spoken replies, draft emails, CSV of affected people |
| Agent patterns | Planning-then-execution (each agent's tool plan); reflection (each spoken sentence is checked against the report before it is said) |
| Tools (≥ 2), with error handling | Records queries, SpaceFunctionNet, local LLM, calendar and scheduling, mailbox, floor plans. Tool errors are caught and reported as gaps; the LLM falls back to rules or the form |
| Reinforcement learning | Triage: reward per decision, the administrator's answers as feedback, a belief per situation and Thompson sampling to improve the policy (`app/services/triage_learning.py`) |
| Safety | Request screening before the LLM, locked actions for agents, permissions, fallbacks, certainty classes on every finding, declines that say why |
| Deep learning | SpaceFunctionNet (PyTorch), with baselines, an ablation study and an unseen-building test |

## 4. Results

| What | Result |
|---|---|
| SpaceFunctionNet, test split (3,362 rooms) | Accuracy 0.906, macro-F1 0.744 (logistic regression 0.704, majority class 0.041) |
| Unseen buildings | Macro-F1 0.464 |
| Agent scenarios | 67/67 checks across 12 scenarios built from the real materials |
| Cooperation (19 long outages) | Temporary-space options 84% with the Space agent, 0% alone |
| Competition (1,000 injected record errors) | F1: rules 0.53, model 0.91, combined 0.94 |
| Email triage (379 labelled emails) | F1 0.981 after review, 10 outages missed (keyword rule: 0.954, 29 missed) |
| Learning from feedback (291 emails, 20 orders) | Reward per email 0.466 → 0.495; missed outages 10 → 6.8 |
| Safety | 10 normal requests pass, 10 unsafe ones are declined; invented numbers are removed from replies |
| Tests | 163 pass (`pytest -q`) |

Details and caveats are in [docs/HOW-IT-WORKS.md](docs/HOW-IT-WORKS.md), §9.

## 5. Quick start

Windows, Python 3.12+, about 2 GB free (PyTorch). Full steps, Microsoft 365 setup and troubleshooting: [docs/SETUP.md](docs/SETUP.md).

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
.venv\Scripts\python -m pip install -r requirements.txt
Copy-Item .env.example .env
.venv\Scripts\python -m uvicorn app.api:app --port 8000
```

Open **http://localhost:8000**. The trained model is included in `models/`. The app starts without data: connect the
space and people reports in **Settings → Connections**, or put `SpaceRecords.xlsx` and `Report_PeopleRecords.xlsx` in
`datares/` before starting. For the voice assistant and email triage, install [Ollama](https://ollama.com) and run
`ollama pull qwen3:8b` (speech models: SETUP.md, step 4).

The original records (`datares/`) are not in the repository because they contain personnel data. Tests, notebooks,
retraining and evaluation reruns need them; the app does not.

## 6. Project structure

```
app/
  agents/        base (tools, permissions, limits), space_agent, outage_agent, coordinator
  ml/            features, SpaceFunctionNet model, train, ablation, inference
  data/          loader (records), notices (emails), buildings, records pipeline
  services/      cases, scheduling, events calendar, settings, outbox, triage_learning
  integrations/  email intake, triage agent, Microsoft 365, mailer
  voice/         conversation graph, speech engines, session, safety (screening, reflection)
  api.py         FastAPI app and web server
  evaluation.py, experiments.py, triage_eval.py, learning_eval.py
web/             the interface (one module per page)
models/          trained model and metrics
data/            evaluation results (the app's databases are created here at runtime)
notebooks/       01 deep learning, 02 agents
tests/           pytest suite
docs/            setup guide, how it works, report, video script
```

## 7. Testing and evaluation

```powershell
.venv\Scripts\python -m pytest -q
```

Other commands (model retraining, ablation, evaluations, learning replay, notebooks) are listed in
[docs/SETUP.md](docs/SETUP.md), step 10.

## 8. Limitations

- The model is weaker on Meeting and Office Service rooms and on buildings it has never seen; retrain it for another campus.
- Email labels are provisional until the administrator confirms them, and the learning replay is one pass over a small set.
- Screening is rule-based: it missed "cell number" and blocks some legitimate requests, such as disabling detectors during a move.
- Proximity is estimated from room numbers, not measured on the floor plans. Ranking weights are not yet validated by the administrator.
- No sign-in or roles yet: the reviewer is fixed.
