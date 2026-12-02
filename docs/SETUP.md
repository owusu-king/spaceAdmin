# Campus Facilities AI — Setup

Follow the steps in order. Commands are for **PowerShell** in the project folder (`FacilitiesAI`).
Steps 1–5 get the app running. Steps 6–9 connect it to Rice. Step 10 is for developers (tests, retraining, evaluations).

---

## 1. Requirements

| | |
|---|---|
| Computer | Windows 10/11 (macOS/Linux work with `.venv/bin/python`) |
| Disk / memory | 15 GB free, 16 GB RAM |
| GPU | Optional. An NVIDIA GPU with 8 GB makes the voice assistant fast (tested on an RTX 4070 laptop) |
| Software | Python 3.12 or newer (tested with 3.14), Git, Google Chrome or Microsoft Edge, [Ollama](https://ollama.com) |

## 2. Get the project (and the data, if you have it)

```powershell
git clone <repository-url> FacilitiesAI
```
```powershell
cd FacilitiesAI
```

**The app runs without any data.** It opens empty, and every page that needs records shows *Connect your records*.
There are two ways to give it records:

- **In the app** (no files to copy): Settings → Connections → Space and people records → **Set up** (step 8).
- **In `datares\`**: copy `SpaceRecords.xlsx` and `Report_PeopleRecords.xlsx` there before starting the app.

`datares\` also holds James's original materials: the floor-plan folders (`May 2026\`, `November 2026\`) and the
`*.rtf` correspondence. They are **not** in the repository because they contain personnel data. You only need them
for the development tools in step 10. Keep this folder on the project computer only.

## 3. Install

```powershell
python -m venv .venv
```
```powershell
.venv\Scripts\python -m pip install torch==2.15.0 --index-url https://download.pytorch.org/whl/cpu
```
```powershell
.venv\Scripts\python -m pip install -r requirements.txt
```
```powershell
Copy-Item .env.example .env
```

The trained model is already in `models\`, so you don't need to train anything to run the app. To retrain it on
the records the app is using, see step 10.

## 4. Install the local voice and language models (optional, recommended)

All of these run on the computer; nothing is sent to the internet.

```powershell
ollama pull qwen3:8b
```
```powershell
.venv\Scripts\python -c "import onnx_asr; onnx_asr.load_model('nemo-parakeet-tdt-0.6b-v2', 'models/voice/stt/parakeet-tdt-0.6b-v2', quantization='int8'); onnx_asr.load_vad('silero', 'models/voice/vad/silero')"
```
```powershell
Invoke-WebRequest https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/kokoro-v1.0.onnx -OutFile models/voice/tts/kokoro-v1.0.onnx
```
```powershell
Invoke-WebRequest https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/voices-v1.0.bin -OutFile models/voice/tts/voices-v1.0.bin
```

Without these the app still works: the voice assistant stays off and email triage uses keyword rules.
`qwen3:8b` is also the model the email triage agent asks, and whose answers it learns to trust or check.

## 5. Run and check

```powershell
.venv\Scripts\python -m uvicorn app.api:app --port 8000
```

Open **http://localhost:8000**. If no records are connected yet, every page shows *Connect your records*: do step 8
(or copy the two reports into `datares\` and restart). Then:

1. **Settings → Voice assistant**: switch on (the pickers show the installed models).
2. **Spaces → New space request**: allow the microphone and say *"An office near Professor Bartel, at least 120 square feet."*
3. **Outages → Email → Check now**: replays the supplied correspondence into cases (needs the `*.rtf` files in `datares\`).

Run the tests (about 1 minute; expect *163 passed* with `datares\`, or *1 passed, 162 skipped* without it):

```powershell
.venv\Scripts\python -m pytest -q
```

Restart the server after any change to `.env`.

---

## 6. Rice: access you need first

| Who | What | Why |
|---|---|---|
| **James** | Consent to connect his facilities mail and the record reports | The app reads his outage email and space/people data |
| **Rice IT (Microsoft 365 admin)** | One app registration (step 7) | Read-only access to mail and SharePoint files |
| **Space Management / TRIRIGA owner** | A scheduled export of the space and people reports to SharePoint (step 8) | Records stay current without moving files |
| **Data owner / privacy office** | Approval to keep personnel data on the project computer | `datares\` and `data\` hold names, NetIDs and locations |

Recommended: a **dedicated mailbox** (for example `facilities-outages@rice.edu`), or an Outlook rule in James's mailbox
that forwards TRIRIGA and facilities messages to it. The app then never sees unrelated mail.

## 7. Rice IT: register the app (Microsoft 365, read-only)

In the **Azure portal → Microsoft Entra ID → App registrations → New registration**:

1. Name `Campus Facilities AI`; *Accounts in this organizational directory only*; no redirect URI.
2. **Authentication → Allow public client flows: Yes** (this enables sign-in with a code).
3. **API permissions → Microsoft Graph → Delegated**: `Mail.Read`, `Mail.Read.Shared`, `Files.Read.All`, `User.Read`,
   `offline_access`. Grant admin consent if Rice requires it.
4. Copy the **Directory (tenant) ID** and the **Application (client) ID**.

*Unattended alternative (no sign-in needed):* **Application** permission `Mail.Read` plus an **application access
policy** that limits the app to the one mailbox, and a client secret. Then set `FAI_GRAPH_AUTH=app` and
`FAI_GRAPH_CLIENT_SECRET` in `.env`.

Put the values in `.env`:

```
FAI_GRAPH_TENANT_ID=<tenant id>
FAI_GRAPH_CLIENT_ID=<client id>
FAI_GRAPH_MAILBOX=facilities-outages@rice.edu      # or "me" for the signed-in mailbox
FAI_GRAPH_FOLDER=Inbox                             # or the folder name, e.g. Outages
FAI_EMAIL_SOURCE=graph
```

Restart, then **Settings → Connections → Microsoft 365 → Connect**. The app shows a code: James opens
*microsoft.com/devicelogin*, enters it and signs in with his Rice account. The app never sees his password; the token
is stored in `data\graph_token.json` (not in Git). Outage email is now checked **every 60 seconds**.

## 8. Space and people records (no manual file moves)

**Settings → Connections → Space and people records → Set up**, then choose one:

| Option | When to use | What to enter |
|---|---|---|
| **SharePoint / OneDrive** (recommended) | The TRIRIGA reports are saved to SharePoint on a schedule | The link to each report (in SharePoint: *Share → Copy link*). Needs step 7 |
| **Folder** | The reports land in a synced OneDrive folder or an export folder on this computer | The folder path |
| **Upload** | No automation yet | The two `.xlsx` files |

Pick how often to check (hourly is a good default). Each new version is validated before use; a broken export is
rejected and the current records stay. **Check now** checks immediately and shows what changed.

## 9. Optional switches (`.env`)

| Setting | Purpose |
|---|---|
| `FAI_ALLOW_UNLOCK=true` | Lets Settings switch on locked actions such as *Send email*. Leave `false` unless needed |
| `FAI_SMTP_HOST`, `FAI_SMTP_FROM`, `FAI_EMAIL_REDIRECT_TO` | Outgoing mail for approved drafts. Keep a test address until *Real recipients* is approved |
| `FAI_EMAIL_POLL_SECONDS` | How often to check mail (default 60 with Microsoft 365) |
| `FAI_RECORDS_REFRESH_MINUTES` | Default records check interval (Settings overrides it) |
| `FAI_OLLAMA_URL` | If Ollama runs on another computer |
| `FAI_SOURCE_DIR` | Use another folder for the development data instead of `datares\` |

## 10. Development tools (need `datares\`)

The app doesn't need these. They use James's original materials, so run them only where `datares\` is present.

| What | Command | Time |
|---|---|---|
| Tests | `.venv\Scripts\python -m pytest -q` | about 1 min |
| Retrain the model on the records the app is using (recommended for other buildings) | `.venv\Scripts\python -m app.ml.train` | about 2 min |
| Design comparison shown on the Model page | `.venv\Scripts\python -m app.ml.ablation` | several min |
| Agent scenarios and experiments (Agents page) | *Run again* on the Agents page, or `.venv\Scripts\python -m app.experiments` | about 1 min |
| Email triage evaluation | `.venv\Scripts\python -m app.triage_eval` | about 8 min with Ollama |
| Record the model's answer per labelled email | `.venv\Scripts\python -m app.triage_eval --predictions` | about 6 min with Ollama |
| Learning replay (Agents → Learning); uses the recorded answers, so no `datares\` or Ollama needed | `.venv\Scripts\python -m app.learning_eval` | seconds |
| Notebooks (run 01 first) | `.venv\Scripts\python -m jupyter nbconvert --to notebook --execute --inplace notebooks/01_deep_learning.ipynb notebooks/02_intelligent_agents.ipynb` | a few min |

Restart the app after retraining so it loads the new model.

---

## Troubleshooting

| Symptom | Fix |
|---|---|
| A page says the server runs older code | Stop the server (`Ctrl+C`) and start it again |
| Every page says *Connect your records* | No records yet: step 8, or put the two reports in `datares\` and restart |
| No *Run again* on the Agents page | The development data is missing (step 10); the saved results still show |
| The Outage notice dialog only offers *Paste* | No `*.rtf` correspondence on file; paste the notice text |
| Voice assistant shows *Models missing* | Repeat step 4; check `ollama list` shows `qwen3:8b` |
| Microphone does not work | Allow it in the browser; it only works on `http://localhost` or HTTPS |
| *Microsoft 365 not configured* | Step 7 values are missing from `.env`, or the server was not restarted |
| *Rejected the new files* | The export is missing columns or is not the right report; the previous records are still in use |
| First answer is slow | The language model is loading (about 10 s after a long idle); later answers take 1–3 s |
