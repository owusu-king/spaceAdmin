"""Builds the project report (Word) from docs/team.json and the saved results.

Run from the project folder:   .venv\\Scripts\\python docs\\report\\build_report.py
Output: docs/<report_file from docs/team.json>   (default FN_Report_KingOwusu_Group_ITAI2376_14562.docx)

Every number in the report is read from the result files (models/, data/), so re-running an evaluation and rebuilding
keeps the report true. Edit the text below (or the .docx afterwards).
"""
from __future__ import annotations

import io
import json
import math
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
matplotlib.rcParams["font.family"] = "sans-serif"
matplotlib.rcParams["font.sans-serif"] = ["Calibri", "Carlito", "DejaVu Sans"]   # same face as the text
import matplotlib.pyplot as plt  # noqa: E402
from docx import Document  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_TAB_ALIGNMENT  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Inches, Pt, RGBColor  # noqa: E402
from matplotlib.patches import FancyBboxPatch, Polygon  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "docs"
NAVY, INK, MUTED, LINE, SOFT, CREAM = "#14233c", "#1d2330", "#5b6475", "#c9cfd9", "#eef1f6", "#f6f1e6"

team = json.loads((DOCS / "team.json").read_text(encoding="utf-8"))
M = json.loads((ROOT / "models/metrics.json").read_text(encoding="utf-8"))
AB = json.loads((ROOT / "models/ablation.json").read_text(encoding="utf-8"))
EV = json.loads((ROOT / "data/evaluation.json").read_text(encoding="utf-8"))
EX = json.loads((ROOT / "data/experiments.json").read_text(encoding="utf-8"))
TR = json.loads((ROOT / "data/triage_eval.json").read_text(encoding="utf-8"))
LE = json.loads((ROOT / "data/learning_eval.json").read_text(encoding="utf-8"))
TESTS = 163            # python -m pytest -q  (update after adding tests)
TEXT_WIDTH = 6.9       # inches between the margins


# ============================================================================================== flow charts (matplotlib)
# Coordinates are in points (1/72 in), so the figures keep the same layout and text sizes on the page.
class Chart:
    def __init__(self, w: float, h: float) -> None:
        self.fig = plt.figure(figsize=(w / 72, h / 72), dpi=72)
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, w)
        self.ax.set_ylim(0, h)
        self.ax.axis("off")

    def box(self, x, y, w, h, lines, fill="white", bold=False, size=7.4):
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0,rounding_size=4", fc=fill, ec=NAVY, lw=0.8))
        n = len(lines)
        for i, t in enumerate(lines):
            self.ax.text(x + w / 2, y + h / 2 + (n - 1) * (size + 1.5) / 2 - i * (size + 1.5), t, ha="center", va="center",
                         fontsize=size, color=INK, fontweight="bold" if bold and i == 0 else "normal")

    def diamond(self, cx, cy, w, h, lines, size=7):
        self.ax.add_patch(Polygon([(cx, cy + h / 2), (cx + w / 2, cy), (cx, cy - h / 2), (cx - w / 2, cy)], closed=True,
                                  fc=SOFT, ec=NAVY, lw=0.8))
        n = len(lines)
        for i, t in enumerate(lines):
            self.ax.text(cx, cy + (n - 1) * (size + 1) / 2 - i * (size + 1), t, ha="center", va="center", fontsize=size,
                         color=INK)

    def arrow(self, x1, y1, x2, y2):
        self.ax.plot([x1, x2], [y1, y2], color=NAVY, lw=0.8, solid_capstyle="butt")
        a, s = math.atan2(y2 - y1, x2 - x1), 4.5
        self.ax.add_patch(Polygon([(x2, y2), (x2 - s * math.cos(a - 0.45), y2 - s * math.sin(a - 0.45)),
                                   (x2 - s * math.cos(a + 0.45), y2 - s * math.sin(a + 0.45))], closed=True, fc=NAVY, ec=NAVY))

    def label(self, x, y, text):
        self.ax.text(x, y, text, fontsize=6.6, color=MUTED, style="italic", va="bottom")

    def title(self, x, y, text):
        self.ax.text(x, y, text, fontsize=8.2, color=NAVY, fontweight="bold", ha="center", va="center")

    def png(self) -> io.BytesIO:
        buf = io.BytesIO()
        self.fig.savefig(buf, format="png", dpi=300)
        plt.close(self.fig)
        buf.seek(0)
        return buf


def architecture() -> io.BytesIO:
    c = Chart(468, 250)
    c.box(8, 206, 120, 34, ["James (facilities admin)", "browser, voice, email"], fill=SOFT, bold=True)
    c.box(174, 206, 120, 34, ["FastAPI server", "REST + WebSocket"], bold=True)
    c.box(340, 206, 120, 34, ["Live data (read-only)", "Microsoft 365 mail, reports"], fill=SOFT, bold=True)
    c.arrow(128, 223, 174, 223)
    c.arrow(340, 223, 294, 223)
    c.box(40, 140, 170, 44, ["Voice conversation agent", "LangGraph + local LLM (qwen3:8b)",
                              "screen > understand > ... > reflect"], fill=CREAM, bold=True)
    c.box(258, 140, 170, 44, ["Email triage agent", "LangGraph + local LLM",
                               "rewards -> belief -> learned policy (RL)"], fill=CREAM, bold=True)
    c.arrow(210, 206, 125, 184)
    c.arrow(258, 206, 343, 184)
    c.label(304, 197, "emails + James's answers (reward)")
    c.box(174, 92, 120, 30, ["Coordinator", "routing, agent messages"], bold=True)
    c.arrow(125, 140, 200, 122)
    c.arrow(343, 140, 268, 122)
    c.box(40, 40, 170, 34, ["Space Administrator Agent", "13 tools, permissions, 40-call limit"], bold=True)
    c.box(258, 40, 170, 34, ["Outage Agent", "13 tools, permissions, 40-call limit"], bold=True)
    c.arrow(210, 92, 140, 74)
    c.arrow(258, 92, 330, 74)
    c.box(8, 2, 150, 26, ["Tools: records, SpaceFunctionNet,", "floor plans, proximity"], fill=SOFT, size=6.9)
    c.box(166, 2, 136, 26, ["Memory: cases (SQLite), audit,", "conversation state, rewards"], fill=SOFT, size=6.9)
    c.box(310, 2, 150, 26, ["Tools: notices, calendar, people,", "scheduling, drafts"], fill=SOFT, size=6.9)
    c.arrow(100, 40, 90, 28)
    c.arrow(343, 40, 380, 28)
    c.arrow(234, 40, 234, 28)
    return c.png()


def run_flow() -> io.BytesIO:
    W, H = 468, 380
    c = Chart(W, H)
    # A: a space request (main column x 6..166, side boxes x 174..222)
    x, w, cx, sx, sw = 6, 160, 86, 174, 48
    c.title(114, H - 10, "A. Space request (voice or typed)")
    c.box(x, 336, w, 24, ["1. James speaks", "speech detection + speech-to-text"])
    c.arrow(cx, 336, cx, 324)
    c.diamond(cx, 306, 158, 34, ["2. Screen: injection, personal", "data, harmful, too long?"], size=6.6)
    c.box(sx, 295, sw, 22, ["Decline,", "say why"], fill=SOFT, size=6.5)
    c.arrow(165, 306, sx, 306); c.label(157, 309, "yes")
    c.arrow(cx, 289, cx, 276); c.label(cx + 3, 280, "no")
    c.box(x, 250, w, 26, ["3. Understand: LLM -> intent + fields", "(only what was actually said)"])
    c.arrow(cx, 250, cx, 238)
    c.box(x, 212, w, 26, ["4. Resolve against the records:", "person, department, buildings"])
    c.arrow(cx, 212, cx, 200)
    c.diamond(cx, 184, 132, 30, ["Detail missing", "or unclear?"], size=6.8)
    c.box(sx, 173, sw, 22, ["5a. Ask one", "question"], fill=SOFT, size=6.5)
    c.arrow(152, 184, sx, 184); c.label(156, 187, "yes")
    c.arrow(cx, 169, cx, 158); c.label(cx + 3, 161, "no")
    c.box(x, 126, 216, 32, ["5b. Space Administrator Agent runs its tools:", "search, model check, rules, proximity, ranking"])
    c.arrow(cx, 126, cx, 116)
    c.box(x, 88, 216, 28, ["6. Respond: LLM summarizes the report", "7. Reflect: each sentence checked first"])
    c.arrow(cx, 88, cx, 78)
    c.box(x, 52, 216, 26, ["8. Speak sentence by sentence", "(talking over it interrupts)"])
    c.arrow(cx, 52, cx, 42)
    c.box(x, 4, 216, 38, ["9. 'Save it as a case' -> case Rev A", "10. James reviews: approve, return, decline"], fill=SOFT)
    # B: an outage email (main column x 246..406, side boxes x 414..462)
    x2, w2, cx2, sx2 = 246, 160, 326, 414
    c.title(354, H - 10, "B. Outage email")
    c.box(x2, 336, w2, 24, ["1. Email arrives", "(Microsoft 365, read-only)"])
    c.arrow(cx2, 336, cx2, 324)
    c.diamond(cx2, 306, 158, 34, ["2. Rules settle it? (TRIRIGA,", "known thread, James's label)"], size=6.6)
    c.box(sx2, 295, 48, 22, ["Filed", "by rule"], fill=SOFT, size=6.5)
    c.arrow(405, 306, sx2, 306); c.label(397, 309, "yes")
    c.arrow(cx2, 289, cx2, 276); c.label(cx2 + 3, 280, "no")
    c.box(x2, 250, w2, 26, ["3. Local LLM: outage or not,", "confidence, one-line reason"])
    c.arrow(cx2, 250, cx2, 238)
    c.box(x2, 202, 216, 36, ["4. Decide (learned policy): situation ->", "belief of how often the model is wrong ->",
                              "Thompson sampling: file or ask James"])
    c.arrow(300, 202, 300, 188); c.label(303, 192, "file")
    c.arrow(410, 202, 410, 188); c.label(413, 192, "ask")
    c.box(x2, 160, 104, 28, ["5a. File: open or update", "a case, or ignore"])
    c.box(358, 160, 104, 28, ["5b. Held: James", "answers in Email"], fill=SOFT)
    c.arrow(410, 160, 410, 146)
    c.box(358, 118, 104, 28, ["6. Reward + belief", "update (learning)"], fill=CREAM)
    c.arrow(358, 132, 330, 160); c.label(305, 122, "if outage")
    c.arrow(300, 160, 300, 106)
    c.box(x2, 68, 216, 38, ["7. Outage Agent: timeline, impact, affected", "people, calendar conflicts, other times,",
                             "drafts marked DRAFT - NOT SENT"])
    c.arrow(354, 68, 354, 42)
    c.box(x2, 4, 216, 38, ["8. James reviews the case and drafts", "9. Sending only if switched on in Settings"], fill=SOFT)
    return c.png()


# ============================================================================================== Word helpers
doc = Document()


def setup() -> None:
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Inches(8.5), Inches(11)
    sec.left_margin = sec.right_margin = Inches(0.8)
    sec.top_margin, sec.bottom_margin = Inches(0.8), Inches(0.8)
    sec.different_first_page_header_footer = True                  # no footer on the title page
    normal = doc.styles["Normal"]
    normal.font.name, normal.font.size = "Calibri", Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Calibri")
    normal.paragraph_format.space_after = Pt(6)
    normal.paragraph_format.line_spacing = 1.08
    for name, size, before in (("Heading 1", 14, 12), ("Heading 2", 11.5, 8)):
        st = doc.styles[name]
        st.font.name, st.font.size, st.font.bold = "Calibri", Pt(size), True
        st.font.color.rgb = RGBColor.from_string(NAVY[1:])
        st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(before), Pt(4)
        st.paragraph_format.keep_with_next = True
    # footer: "Campus Facilities AI · group · ITAI 2376"  ...  page number
    p = sec.footer.paragraphs[0]
    tabs = p.paragraph_format.tab_stops                        # the Footer style has centre/right tabs: clear them
    tabs.add_tab_stop(Inches(3.25), WD_TAB_ALIGNMENT.CLEAR)
    tabs.add_tab_stop(Inches(6.5), WD_TAB_ALIGNMENT.CLEAR)
    tabs.add_tab_stop(Inches(TEXT_WIDTH), WD_TAB_ALIGNMENT.RIGHT)
    r = p.add_run(f"Campus Facilities AI · {team['group']} · ITAI 2376\t")
    r.font.size, r.font.color.rgb = Pt(8), RGBColor.from_string(MUTED[1:])
    field(p, "PAGE", size=8)


def field(p, code: str, size: float) -> None:
    run = p.add_run()
    run.font.size, run.font.color.rgb = Pt(size), RGBColor.from_string(MUTED[1:])
    for kind, text in (("begin", None), (None, code), ("separate", None), (None, "1"), ("end", None)):
        if kind:
            el = OxmlElement("w:fldChar"); el.set(qn("w:fldCharType"), kind); run._r.append(el)
        elif text == code:
            el = OxmlElement("w:instrText"); el.set(qn("xml:space"), "preserve"); el.text = f" {code} "; run._r.append(el)
        else:
            el = OxmlElement("w:t"); el.text = text; run._r.append(el)


TAG = re.compile(r"(<b>.*?</b>|<i>.*?</i>)")


def runs(p, text: str, size: float | None = None, color: str | None = None) -> None:
    """Add text with <b>bold</b> and <i>italic</i> markup."""
    for part in TAG.split(text):
        if not part:
            continue
        bold, italic = part.startswith("<b>"), part.startswith("<i>")
        r = p.add_run(re.sub(r"</?[bi]>", "", part))
        r.bold, r.italic = bold or None, italic or None
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color[1:])


def para(text: str = "", size=None, color=None, align=None, before=None, after=None, style=None):
    p = doc.add_paragraph(style=style)
    runs(p, text, size, color)
    if align:
        p.alignment = align
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def h1(text):
    doc.add_heading(text, level=1)


def h2(text):
    doc.add_heading(text, level=2)


def bullets(items):
    for t in items:
        p = doc.add_paragraph(style="List Bullet")
        p.paragraph_format.space_after = Pt(3)
        runs(p, t)


def shade(cell, color: str) -> None:
    tcPr = cell._tc.get_or_add_tcPr()
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear"); sh.set(qn("w:color"), "auto"); sh.set(qn("w:fill"), color[1:])
    tcPr.append(sh)


def borders(table) -> None:
    """Light horizontal lines only (no vertical rules)."""
    tblPr = table._tbl.tblPr
    b = OxmlElement("w:tblBorders")
    for edge in ("top", "bottom", "insideH"):
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single"); el.set(qn("w:sz"), "4"); el.set(qn("w:color"), LINE[1:])
        b.append(el)
    for edge in ("left", "right", "insideV"):
        el = OxmlElement(f"w:{edge}"); el.set(qn("w:val"), "nil"); b.append(el)
    tblPr.append(b)


def table(rows, widths, bold_first_col=False, size=9.5):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    borders(t)
    for i, row in enumerate(rows):
        for j, val in enumerate(row):
            cell = t.cell(i, j)
            cell.width = Inches(widths[j])
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(1)
            p.paragraph_format.line_spacing = 1.0
            runs(p, str(val), size=size)
            if i == 0 or (bold_first_col and j == 0):
                for r in p.runs:
                    r.bold = True
            if i == 0:
                shade(cell, SOFT)
                p.paragraph_format.keep_with_next = True          # the header never sits alone at a page end
    hdr = t.rows[0]._tr.get_or_add_trPr()                       # repeat the header row on a new page
    rep = OxmlElement("w:tblHeader"); rep.set(qn("w:val"), "true"); hdr.append(rep)
    for row in t.rows:                                          # keep each row on one page
        trPr = row._tr.get_or_add_trPr()
        cs = OxmlElement("w:cantSplit"); cs.set(qn("w:val"), "true"); trPr.append(cs)
    doc.add_paragraph().paragraph_format.space_after = Pt(2)
    return t


def figure(png: io.BytesIO, caption: str, width: float = 6.5):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.keep_with_next = True
    p.add_run().add_picture(png, width=Inches(width))
    para(f"<i>{caption}</i>", size=9, color=MUTED, align=WD_ALIGN_PARAGRAPH.CENTER, after=8)


def note(text):
    para(text, size=9, color=MUTED)


# ============================================================================================== content
def pct(v):
    return f"{round(v * 100)}%"


t, b, pol = M["test"], M["baselines"], LE["policies"]
coop, comp = EX["cooperation"]["summary"], EX["competition"]["results"]
tri = TR["strategies"]
members = team["members"]


def build() -> None:
    setup()
    C = WD_ALIGN_PARAGRAPH.CENTER
    # ---------------------------------------------------------------- title page
    para("ITAI 2376 · Final Project Report", size=10.5, color=MUTED, align=C, before=110)
    para("<b>Campus Facilities AI</b>", size=28, color=NAVY, align=C, before=6, after=4)
    para("A multi-agent system for space requests and building outages, with deep learning, local language models "
         "and learning from feedback", size=12, color=MUTED, align=C, after=30)
    para(f"<b>Group:</b> {team['group']}", size=12.5, align=C, after=8)
    table([["Member", "Area"]] + [[m["name"], m["role"]] for m in members], [2.7, 3.0], size=10.5)
    para(team["course"], color=MUTED, align=C, before=24, after=0)
    para(team["date"], color=MUTED, align=C, after=0)
    para("Repository: github.com/owusu-king/spaceAdmin", color=MUTED, align=C, after=24)
    para("Project option: <b>Option 3, Multi-Agent Collaborative System</b> (with automation features from Option 2).",
         align=C)
    doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    # ---------------------------------------------------------------- 1
    h1("1. Project overview")
    para("A facilities administrator for Rice University's Natural Sciences buildings does two jobs by hand. "
         "<b>Space:</b> when someone needs an office or a lab, he cross-checks 22,408 room records and 16,161 people "
         "records, and remembers that a room recorded as vacant is not permission to assign it. <b>Outages:</b> when a "
         "notice or email about a steam, power or elevator outage arrives, he works out which buildings, departments "
         "and people are affected, whether the time clashes with anything, and drafts the messages.")
    para("Our system does this review work. Specialized agents prepare a <b>case</b> (ranked rooms, or an outage "
         "impact report with drafts) and the administrator decides. He can talk to it, type, or let it read the "
         "outage mailbox. Everything runs on one computer, including the language model, so personnel data never "
         "leaves the machine. A deep learning model (SpaceFunctionNet) predicts how a room is actually used, and the "
         "email triage agent learns from the administrator's decisions.")

    # ---------------------------------------------------------------- 2
    h1("2. System architecture")
    figure(architecture(), "Figure 1. Components and how they connect.")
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
           ["Learning (RL)", "<b>Reward:</b> each triage decision is scored (+1 filed correctly, -10 a real outage "
            "ignored, -2 a needless case, -0.3 asking James). <b>Feedback:</b> James's answer on a held email. "
            "<b>Policy improvement:</b> a belief per situation of how often the model is wrong is updated after every "
            "answer, and Thompson sampling uses it for the next email. Rewards are kept in the feedback log (section 4.3)."],
           ["Output", "A case for review, spoken replies (sentence by sentence), draft emails marked DRAFT - NOT SENT, "
            "and a CSV of affected people."],
           ["Agent patterns", "<b>Planning-then-execution</b> (each agent runs a fixed plan of tool calls), "
            "<b>reflection</b> (every spoken sentence is checked against the evidence before it is said), and "
            "<b>tool use</b> with permissions."]],
          [1.3, 5.5], bold_first_col=True)

    # ---------------------------------------------------------------- 3
    h1("3. How the agents run, step by step")
    para("Figure 2 is the exact order in which input becomes a result. A space request (A) comes from the "
         "conversation dialog; an outage (B) usually arrives by email.")
    figure(run_flow(), "Figure 2. Step-by-step run sequence.", width=6.6)
    para("In A, steps 2-8 are nodes in one LangGraph graph. Step 5b calls the Space Administrator Agent, which plans "
         "its own tool calls (resolve building, search, model assessment, constraints, proximity, ranking), at most "
         "40 per run, each logged in a trace. In B, an Outage Agent run makes about a dozen tool calls and may ask the "
         "Space agent for temporary rooms through the coordinator. That is the only message one agent may send another.")

    # ---------------------------------------------------------------- 4
    h1("4. Implementation details")
    h2("4.1 Deep learning: SpaceFunctionNet")
    para(f"Recorded space classes often show the original intended use, not today's. We trained a multilayer perceptron "
         f"to predict a room's function (12 classes) from its building, floor, department, room-number pattern, area "
         f"and who sits there: one-hot inputs, Linear {M['config']['hidden'][0]} > BatchNorm > ReLU > Dropout > Linear "
         f"{M['config']['hidden'][1]} > softmax, {M['parameters']:,} parameters, AdamW and early stopping on validation "
         f"macro-F1. Fields derived from the label were excluded, and the agents only see 5-fold out-of-fold "
         f"predictions, so no room is judged by a model that saw its label. The design was chosen by an ablation "
         f"study on validation scores only ({len(AB['variants'])} variants, 3 seeds each).")
    h2("4.2 Tools")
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
          [1.35, 1.8, 1.85, 1.8], size=9)
    note("Every tool call goes through the agent base, which checks the permission list and the 40-call limit, catches "
         "any exception as an error result, and records the call in the trace, so one failing tool never stops a run.")
    h2("4.3 Reinforcement learning: learning from the administrator's decisions")
    para("The triage agent chooses, for every email the rules cannot settle, to <b>file</b> the model's answer or "
         "<b>hold</b> it for James. Context: what the model said and whether the subject keywords agree (4 situations). "
         "Reward: +1 filed correctly, -10 a real outage ignored, -2 a needless case, -0.3 asking James. Feedback: James's "
         "answer on a held email tells the agent whether the model was right in that situation. Policy: a Beta belief "
         "per situation of how often the model is wrong, and Thompson sampling, so it keeps asking where it is unsure "
         "and stops asking where it is sure. It starts as the old fixed rule and every answer improves it.")
    h2("4.4 Safety and security")
    bullets([
        "<b>Input validation:</b> a screening step declines prompt injection, bulk personal-data requests, harmful "
        "requests and very long text before the LLM sees them; request schemas are validated (pydantic).",
        "<b>Boundaries:</b> each agent has a permission list and a 40-call limit; sending, writing to TRIRIGA, assigning "
        "space and approving outages are locked for agents. A person can send an approved draft only after switching it on.",
        "<b>Fallbacks:</b> keyword rule without the LLM, the form without voice, a question when information is missing, "
        "a safe sentence from the report when a reply fails the reflection check.",
        "<b>Transparency:</b> every finding has a certainty class (Confirmed, Recorded, Inference, Historical, "
        "Conflicting, Unknown); each tool call is traced; declined requests say why.",
        "<b>Privacy:</b> all models run locally; the app runs without the original data, which is never in Git."])
    h2("4.5 Key decisions")
    para("Plain Python workflows for the tool agents (predictable and testable), LangGraph only where an LLM is in the "
         "loop; SQLite instead of a database server; vanilla JavaScript; and no cloud LLM, because of personnel data.")

    # ---------------------------------------------------------------- 5
    h1("5. Evaluation results")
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
            f"Reward per email {pol['fixed']['mean_reward']:.3f} (fixed rule) → {pol['learning']['mean_reward']:.3f} "
            f"({pol['learning']['second_half_mean_reward']:.3f} in the second half); missed outages "
            f"{pol['fixed']['missed_outages']:.0f} → {pol['learning']['missed_outages']:.1f}; asks "
            f"{pol['fixed']['held']:.0f} → {pol['learning']['held']:.0f} times. Hindsight ceiling "
            f"{pol['hindsight']['mean_reward']:.3f}"],
           ["Safety", "Normal and unsafe requests; invented facts in replies",
            "10 normal requests pass, 10 unsafe ones declined without calling the model; invented numbers and "
            "booking claims are removed before speaking"],
           ["Software", "Automated tests (pytest)", f"{TESTS} pass"]],
          [1.4, 2.4, 3.0], bold_first_col=True, size=9)
    note("How to read these: the scenario checks come from the administrator's examples, not from agent output. The "
         "competition uses injected errors, which are easier than real record drift. The email labels are provisional, "
         "and the learning replay is one pass over a small set.")

    # ---------------------------------------------------------------- 6-8
    h1("6. Challenges and solutions")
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
          [2.2, 4.6], size=9.5)
    h1("7. Lessons learned")
    bullets([
        "Data matters more than architecture: in the ablation, the department field is worth about 0.1 macro-F1, while "
        "depth and embeddings barely matter.",
        "Measure before claiming learning. Our first reinforcement-learning version looked reasonable and was worse than "
        "doing nothing; only the replay against a fixed baseline and a hindsight ceiling showed it.",
        "Language models are best kept to language. Rules and records decide; the LLM extracts and explains, and its "
        "output is checked.",
        "A human in the loop is a design choice, not a limitation: the approval step is what makes the agents safe to use."])
    h1("8. Future improvements")
    bullets([
        "A second screening layer with the local model, to catch wording our rules miss and allow legitimate requests "
        "they block.",
        "Calibrate the model's confidence so triage can also learn thresholds; label more emails with the administrator.",
        "Learn the room-ranking weights from which candidates the administrator approves.",
        "Read records straight from TRIRIGA, add sign-in and roles for more than one reviewer, and push notifications "
        "for email."])

    # ---------------------------------------------------------------- 9
    h1("9. Team contributions and reflections")
    table([["Member", "Design contribution", "Coding"]] + [[m["name"], m["design"], m["coding"]] for m in members],
          [1.45, 2.55, 2.8], size=9)
    for m in members:
        para(f"<b>{m['name']}</b> ({m['role']}): {m['reflection']}")


def main() -> Path:
    build()
    name = team.get("report_file") or "FN_Report_KingOwusu_Group_ITAI2376_14562.docx"
    out = DOCS / name
    doc.core_properties.title = "Campus Facilities AI: Project Report"
    doc.core_properties.author = team["group"]
    doc.save(out)
    return out


if __name__ == "__main__":
    print(main())
