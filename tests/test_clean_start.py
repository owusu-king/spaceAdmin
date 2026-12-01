"""A clean install: no records and no development data. The app must start, say what is missing, and keep working
where nothing needs records. Runs in its own process because the data folder is read when app.config is imported."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from app.config import PEOPLE_FILE, SPACE_FILE

ROOT = Path(__file__).resolve().parent.parent

SCRIPT = r"""
import json, sys, tempfile
from pathlib import Path
import app.data.records as rec
tmp = Path(tempfile.mkdtemp())
rec.RECORDS_DIR, rec.CURRENT = tmp, tmp / "current.json"      # ignore any accepted snapshot on this machine
from fastapi.testclient import TestClient
from app.api import app
out = {}
with TestClient(app) as c:
    for path in ["/status", "/overview", "/spaces", "/outages", "/sources", "/cases", "/model", "/agents",
                 "/activity", "/events", "/settings", "/connections", "/evaluation"]:
        r = c.get("/api/v1" + path)
        out[path] = {"code": r.status_code, "error": r.headers.get("x-error-code"), "body": r.json()}
    r = c.post("/api/v1/evaluation/run")
    out["run_eval"] = {"code": r.status_code, "error": r.headers.get("x-error-code")}
    r = c.post("/api/v1/inbox/poll")
    out["poll"] = {"code": r.status_code, "error": r.headers.get("x-error-code")}
    if len(sys.argv) > 1:                                         # then connect records by uploading them
        import base64
        src = Path(sys.argv[1])
        b64 = lambda n: base64.b64encode((src / n).read_bytes()).decode()
        r = c.post("/api/v1/records/upload", json={"space_b64": b64("SpaceRecords.xlsx"),
                                                    "people_b64": b64("Report_PeopleRecords.xlsx")})
        out["upload"] = {"code": r.status_code, "body": {k: v for k, v in r.json().items() if k != "status"}}
        out["after"] = {"status": c.get("/api/v1/status").json(), "spaces": c.get("/api/v1/spaces?limit=1").json()["total"],
                        "outages": len(c.get("/api/v1/outages").json()["history"])}
print("RESULT" + json.dumps(out, default=str))
"""


def _run_clean(tmp_path, *args) -> dict:
    empty = tmp_path / "no-data"
    empty.mkdir()
    env = {**os.environ, "FAI_SOURCE_DIR": str(empty), "FAI_DB_PATH": str(tmp_path / "facilities.db"),
           "FAI_EMAIL_SOURCE": "replay", "FAI_RECORDS_SOURCE": "folder", "FAI_RECORDS_DIR": str(empty)}
    p = subprocess.run([sys.executable, "-c", SCRIPT, *args], cwd=ROOT, env=env, capture_output=True, text=True, timeout=600)
    assert p.returncode == 0, p.stderr[-3000:]
    return json.loads(p.stdout.split("RESULT", 1)[1])


def test_app_starts_without_any_data(tmp_path):
    out = _run_clean(tmp_path)

    assert out["/status"]["body"] == {"records": False, "dev_data": False}
    for path in ("/overview", "/spaces", "/outages", "/sources"):            # need records: a clear 409
        assert out[path]["code"] == 409 and out[path]["error"] == "no_records", path
    for path in ("/cases", "/events", "/settings", "/connections", "/activity", "/evaluation"):
        assert out[path]["code"] == 200, path
    assert out["/cases"]["body"] == []
    assert out["/model"]["code"] == 200 and out["/model"]["body"]["metrics"]["test"]["macro_f1"] > 0
    assert out["/agents"]["code"] == 200 and len(out["/agents"]["body"]["agents"]) == 2
    assert out["/connections"]["body"]["records"]["connected"] is False
    assert out["run_eval"]["code"] == 409                                    # development tool: needs datares/
    assert out["poll"]["error"] == "no_records"


@pytest.mark.skipif(not SPACE_FILE.exists() or not PEOPLE_FILE.exists(), reason="needs the record files in datares/")
def test_uploading_records_switches_the_app_on(tmp_path):
    out = _run_clean(tmp_path, str(SPACE_FILE.parent))
    assert out["upload"]["code"] == 200 and out["upload"]["body"]["changed"] is True
    assert out["upload"]["body"]["diff"]["spaces"]["added"] > 0
    assert out["after"]["status"]["records"] is True and out["after"]["spaces"] > 0
    assert out["after"]["outages"] == 0                     # no email files: outage history starts empty
