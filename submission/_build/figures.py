"""Make the figures of the four parts.

    python submission/_build/figures.py            # all figures
    python submission/_build/figures.py erd        # one group: erd, planning, stakeholders, uiux

- erd: the SVGs written by erd.js (run `node erd.js` first) -> PNG for Word.
- planning: Gantt chart and risk matrix (matplotlib).
- stakeholders: power / interest grid (matplotlib).
- uiux: sitemap and user-flow diagrams (HTML -> PNG), screen previews for the document, the copy of
  design/screens and design/tokens, and the offline gallery index.html.
"""
import re
import sys
from pathlib import Path

from build import BUILD, ROOT, TMP, browser

DB = ROOT / "03_Database_Design"
PLAN = ROOT / "01_Project_Planning"
STAKE = ROOT / "02_Stakeholder_Analysis"
UIUX = ROOT / "04_UI_UX_Design"
REPO = ROOT.parent
NAVY, BLUE, AMBER, MUTED, BORDER, BG = "#1B2B4A", "#2F5E9E", "#E9A25A", "#5A6577", "#DCE2EA", "#F6F7F4"
GOOD, ERROR, WARN = "#1F7A4D", "#B3261E", "#8A4808"


def screenshot_html(html_path, png_path, width, height, scale=2):
    browser("--hide-scrollbars", f"--window-size={width},{height}", f"--force-device-scale-factor={scale}",
            "--virtual-time-budget=10000", f"--screenshot={png_path}", html_path.as_uri())


def svg_to_png(svg_path, png_path, scale=2):
    text = svg_path.read_text(encoding="utf-8")
    w = float(re.search(r'width="([\d.]+)pt"', text).group(1)) * 4 / 3
    h = float(re.search(r'height="([\d.]+)pt"', text).group(1)) * 4 / 3
    html = TMP / f"{svg_path.stem}.html"
    html.write_text(f'<!doctype html><html><body style="margin:0;background:#fff">'
                    f'<img src="{svg_path.as_uri()}" style="display:block;width:{w:.0f}px;height:{h:.0f}px">'
                    f'</body></html>', encoding="utf-8")
    screenshot_html(html, png_path, round(w), round(h), scale)
    print(f"  {png_path.relative_to(ROOT)}")


def erd():
    for svg in sorted(DB.glob("erd*.svg")):
        svg_to_png(svg, svg.with_suffix(".png"))


# ---------------------------------------------------------------------------------------------------
# Part 1: Gantt chart and risk matrix
# ---------------------------------------------------------------------------------------------------

STREAMS = {  # workstream -> colour (the six workstreams of the proposal, plus whole-team work)
    "Computer vision": BLUE,
    "Machine learning": "#D98A3A",
    "Clinical rules": GOOD,
    "Backend": NAVY,
    "Frontend": "#7A5BA6",
    "QA, docs, deployment": "#6B7686",
    "Whole team": "#B3261E",
}

# (task, workstream, first week, last week, done?)  Week 0 = the proposal (September 2026);
# week 1 = the week of 6 October 2026, when the work started.
GANTT = [
    ("Proposal", "QA, docs, deployment", 0, 0, True),
    ("Technical guide (English + Arabic)", "QA, docs, deployment", 1, 1, True),
    ("Datasets chosen, licences checked, downloaded", "Machine learning", 1, 1, True),
    ("Prototype: live coach for 3 exercises", "Computer vision", 1, 1, True),
    ("Presentation (deck + website)", "QA, docs, deployment", 1, 1, True),
    ("Data pipeline, phases 1-7", "Machine learning", 1, 2, True),
    ("Code explained line by line (EN + AR)", "QA, docs, deployment", 2, 2, True),
    ("Presentation update", "QA, docs, deployment", 4, 4, True),
    ("UI/UX design: 29 screens (Stitch)", "Frontend", 4, 4, True),
    ("Planning, stakeholders, database design", "Whole team", 4, 4, True),
    ("Approve designs, answer open questions, SPEC", "Whole team", 5, 5, False),
    ("Test the prototype on real people", "Computer vision", 5, 6, False),
    ("ML models: baselines, quality, mistakes, ONNX", "Machine learning", 5, 7, False),
    ("Database + backend API (auth, plans, sessions)", "Backend", 5, 7, False),
    ("Live session in the browser (5 exercises)", "Computer vision", 5, 7, False),
    ("Thresholds and messages reviewed by a physiotherapist", "Clinical rules", 6, 8, False),
    ("Patient and physiotherapist portals", "Frontend", 7, 9, False),
    ("Integration: models, alerts, reports, summaries", "Backend", 9, 10, False),
    ("Evaluation: angles, rep counting, FPS, SUS survey", "QA, docs, deployment", 10, 11, False),
    ("Deployment: Docker, CI/CD, HTTPS hosting", "QA, docs, deployment", 11, 11, False),
    ("Final report, demo video, presentation", "Whole team", 12, 12, False),
]
MILESTONES = [(4, "M1"), (7, "M2"), (9, "M3"), (11, "M4"), (12, "M5")]
NOW = 4.15  # 31 October 2026: day 5 of week 4 (a week's bar spans week - 0.4 .. week + 0.4)


def gantt():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Patch

    plt.rcParams.update({"font.family": ["Segoe UI", "Arial"], "font.size": 9})
    fig, ax = plt.subplots(figsize=(8.6, 6.6), dpi=220)
    n = len(GANTT)
    for i, (task, stream, a, b, done) in enumerate(GANTT):
        y = n - 1 - i
        color = STREAMS[stream]
        ax.barh(y, b - a + 0.8, left=a - 0.4, height=0.62, color=color, alpha=1 if done else 0.28,
                edgecolor=color, linewidth=1.2)
        ax.text(-0.75, y, task, ha="right", va="center", color="#16233D", fontsize=9.5)
        if done:
            ax.text(b + 0.48, y, "done", va="center", fontsize=7, color=GOOD)
    for w, label in MILESTONES:  # a milestone is due at the end of its week
        ax.plot(w + 0.4, n + 0.15, marker="D", color=NAVY, markersize=6, clip_on=False)
        ax.text(w + 0.4, n + 0.75, label, ha="center", fontsize=8, color=NAVY, fontweight="bold")
    ax.axvline(NOW, color=ERROR, linestyle="--", linewidth=1.2)
    ax.text(NOW + 0.08, -0.95, "today (31 Oct)", color=ERROR, fontsize=8)
    ax.set_xlim(-0.6, 12.6)
    ax.set_ylim(-1.2, n + 1.1)
    ax.set_xticks(range(0, 13))
    ax.set_xticklabels(["Prop."] + [f"W{w}" for w in range(1, 13)])
    ax.set_yticks([])
    ax.xaxis.tick_top()
    ax.grid(axis="x", color="#E3E8EF", linewidth=0.8)
    ax.set_axisbelow(True)
    for s in ("left", "right", "bottom", "top"):
        ax.spines[s].set_visible(False)
    handles = [Patch(color=c, label=s) for s, c in STREAMS.items()]
    handles += [Patch(facecolor="white", edgecolor="#5A6577", label="light bar = planned")]
    fig.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, 0.005), ncol=4, frameon=False, fontsize=8.5)
    fig.subplots_adjust(left=0.43, right=0.985, top=0.9, bottom=0.13)
    out = PLAN / "gantt.png"
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print(f"  {out.relative_to(ROOT)}")


# (id, short name, likelihood 1-3, impact 1-3)
RISKS = [
    ("R1", "Depth-sensor training data vs phone camera", 3, 3),
    ("R2", "Prototype not yet tested on people", 3, 2),
    ("R3", "No physiotherapist review yet", 3, 3),
    ("R4", "Small datasets: mistake F1 target", 2, 2),
    ("R5", "Weak phones under 20 FPS", 2, 2),
    ("R6", "Five people for a large plan", 2, 3),
    ("R7", "Non-commercial dataset licences", 1, 2),
    ("R8", "Health data privacy (Law 151/2020)", 2, 3),
    ("R9", "Camera position distorts 2D angles", 2, 3),
    ("R10", "Open design questions delay the frontend", 2, 2),
    ("R11", "Language-model summaries slow or wrong", 2, 1),
    ("R12", "Camera needs HTTPS when deployed", 1, 3),
    ("R13", "Late integration of models, web and API", 2, 3),
]


def risk_matrix():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Segoe UI", "Arial"], "font.size": 9})
    fig, ax = plt.subplots(figsize=(7.2, 5.4), dpi=200)
    colors = {1: "#E6F4EC", 2: "#FDF1E3", 3: "#FDF1E3", 4: "#F9DFC2", 6: "#F6CFCB", 9: "#EFB3AD"}
    for li in range(1, 4):
        for im in range(1, 4):
            ax.add_patch(plt.Rectangle((im - 0.5, li - 0.5), 1, 1, facecolor=colors[li * im],
                                       edgecolor="white", linewidth=3))
            cell = [r for r in RISKS if r[2] == li and r[3] == im]
            for k, (rid, *_rest) in enumerate(cell):
                ax.text(im - 0.36 + (k % 3) * 0.27, li + 0.28 - (k // 3) * 0.24, rid, fontsize=9,
                        fontweight="bold", color=NAVY, va="center",
                        bbox=dict(boxstyle="round,pad=0.25", facecolor="white", edgecolor=BORDER))
    ax.set_xlim(0.5, 3.5)
    ax.set_ylim(0.5, 3.5)
    ax.set_xticks([1, 2, 3], ["Low", "Medium", "High"])
    ax.set_yticks([1, 2, 3], ["Low", "Medium", "High"])
    ax.set_xlabel("Impact", color=NAVY, fontweight="bold")
    ax.set_ylabel("Likelihood", color=NAVY, fontweight="bold")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    out = PLAN / "risk_matrix.png"
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print(f"  {out.relative_to(ROOT)}")


def planning():
    gantt()
    risk_matrix()


# ---------------------------------------------------------------------------------------------------
# Part 2: power / interest grid
# ---------------------------------------------------------------------------------------------------

# (id, name, interest 0-10, power 0-10, label offset x, label offset y)
STAKEHOLDERS = [
    ("S1", "Patients", 9.2, 6.0, -0.25, 0),
    ("S2", "Physiotherapists", 8.8, 8.2, -0.25, 0),
    ("S3", "DEPI instructor, evaluators", 6.2, 9.3, 0.25, 0),
    ("S4", "Project team", 9.6, 7.2, -0.25, 0),
    ("S5", "Clinic managers (future)", 1.6, 7.2, 0.25, 0),
    ("S6", "Family and caregivers", 6.8, 2.8, 0.25, 0),
    ("S7", "Dataset licensors", 1.8, 6.0, 0.25, 0),
    ("S8", "Data protection authority", 1.0, 8.8, 0.25, 0),
    ("S9", "Technology providers", 1.4, 3.6, 0.25, 0),
    ("S10", "Test volunteers", 5.6, 2.0, 0.25, 0),
]


def power_interest():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    plt.rcParams.update({"font.family": ["Segoe UI", "Arial"], "font.size": 9})
    fig, ax = plt.subplots(figsize=(8, 6.2), dpi=220)
    quads = [((0, 5), "Keep satisfied", "#FDF1E3"), ((5, 5), "Manage closely", "#FBEAE8"),
             ((0, 0), "Monitor", "#EEF1F5"), ((5, 0), "Keep informed", "#E6F4EC")]
    for (x, y), label, color in quads:
        ax.add_patch(plt.Rectangle((x, y), 5, 5, facecolor=color, edgecolor="white", linewidth=3))
        ax.text(x + 0.2, y + 4.75, label.upper(), fontsize=9, fontweight="bold", color=NAVY, va="top",
                alpha=0.85)
    for sid, name, interest, power, dx, dy in STAKEHOLDERS:
        ax.scatter(interest, power, s=70, color=BLUE, edgecolor="white", linewidth=1.5, zorder=3)
        ax.text(interest + dx, power + dy, f"{sid} {name}", fontsize=8.5, color="#16233D", va="center",
                ha="left" if dx > 0 else "right", zorder=4)
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.set_xticks([0, 5, 10], ["low", "", "high"])
    ax.set_yticks([0, 5, 10], ["low", "", "high"])
    ax.set_xlabel("Interest in the project", color=NAVY, fontweight="bold")
    ax.set_ylabel("Power / influence over the project", color=NAVY, fontweight="bold")
    for s in ax.spines.values():
        s.set_visible(False)
    ax.tick_params(length=0)
    fig.tight_layout()
    out = STAKE / "power_interest_grid.png"
    fig.savefig(out, facecolor="white")
    plt.close(fig)
    print(f"  {out.relative_to(ROOT)}")


def stakeholders():
    power_interest()


# ---------------------------------------------------------------------------------------------------
# Part 4: copies of the designs, screen previews, sitemap, flows, design-system sheet, gallery
# ---------------------------------------------------------------------------------------------------

DESIGN = REPO / "design"
FIG = UIUX / "figures"

# (code, folder, title, what it shows) — the screen list of design/DESIGN.md, section 4
SCREENS = [
    ("S1", "shared/01-landing", "Landing page", "what the app does, how it works, for whom, privacy, sign in"),
    ("S2", "shared/02-sign-in", "Sign in", "one form, role switch patient / physiotherapist, invitation note"),
    ("P1", "patient/01-welcome-consent", "Welcome and consent", "first use: how it works, privacy, language, consent"),
    ("P2", "patient/02-today", "Today", "week adherence, today's exercises from the plan, last session"),
    ("P3", "patient/03-exercise-guide", "Exercise guide", "demo video, why, muscles, steps, common mistakes"),
    ("P4", "patient/04-camera-setup", "Camera setup check", "phone placement, joints-visible checklist"),
    ("P5", "patient/05-live-session", "Live session", "skeleton, live angle, rep counter, progress to target, feedback"),
    ("P6", "patient/06-pain-check", "Pain check", "0-10 scale after the exercise, high-pain safety message"),
    ("P7", "patient/07-session-summary", "Session summary", "accuracy, reps, best angle vs target, mistakes, written summary"),
    ("P8", "patient/08-progress", "My progress", "sessions, best angle over weeks vs target, accuracy, pain"),
    ("P9", "patient/09-settings", "Settings", "language, voice, text size, reminders, privacy, sign out"),
    ("T1", "therapist/01-dashboard", "Dashboard", "KPIs, needs your attention, recent sessions, most mistakes"),
    ("T2", "therapist/02-patients", "Patients", "list with adherence, accuracy trend, pain, status, add patient"),
    ("T3", "therapist/03-add-patient", "Add patient", "dialog: details, side, language, e-mail invitation"),
    ("T4", "therapist/04-patient-profile", "Patient profile", "ROM vs target, accuracy and pain trends, plan, sessions"),
    ("T5", "therapist/05-session-report", "Session report", "per-rep angles, mistakes, patient summary, PDF"),
    ("T6", "therapist/06-plan-builder", "Plan builder", "weekly plan: exercises, sets, reps, target, days, rest, progression"),
    ("T7", "therapist/07-alerts", "Alerts", "open / resolved alerts with the rule that fired, alert rules"),
]
DEVICE_NAMES = {"desktop": "desktop", "tablet": "tablet", "mobile": "phone", "mobile-ar": "phone, Arabic"}


def copy_designs():
    import shutil
    for sub in ("screens", "tokens"):
        dst = UIUX / sub
        if dst.exists():
            shutil.rmtree(dst)  # our own copy from an earlier run; design/ itself is never touched
        shutil.copytree(DESIGN / sub, dst)
    n = len(list((UIUX / "screens").rglob("*.png")))
    print(f"  copied design/screens ({n} PNG + HTML) and design/tokens")


def columns(img, max_aspect, gap=28):
    """Cut a long screenshot into side-by-side columns so it fits on a page."""
    import math
    from PIL import Image
    w, h = img.size
    n = max(1, math.ceil((h / w) / max_aspect))
    if n == 1:
        return img
    seg = math.ceil(h / n)
    out = Image.new("RGB", (n * w + (n - 1) * gap, seg), "#E3E8EF")
    for k in range(n):
        part = img.crop((0, k * seg, w, min(h, (k + 1) * seg)))
        out.paste(part, (k * (w + gap), 0))
    return out


def side_by_side(images, gap=40):
    from PIL import Image
    h = max(i.size[1] for i in images)
    out = Image.new("RGB", (sum(i.size[0] for i in images) + gap * (len(images) - 1), h), "#E3E8EF")
    x = 0
    for i in images:
        out.paste(i, (x, 0))
        x += i.size[0] + gap
    return out


def previews():
    """One picture per screen and device class for the document (smaller JPEGs; long pages in columns)."""
    from PIL import Image
    FIG.mkdir(exist_ok=True)
    made = []
    for code, folder, title, _ in SCREENS:
        d = DESIGN / "screens" / folder
        phones = [p for p in (d / "mobile.png", d / "mobile-ar.png") if p.exists()]
        if phones:
            imgs = []
            for p in phones:
                im = Image.open(p).convert("RGB")
                im = im.resize((600, round(im.size[1] * 600 / im.size[0])), Image.LANCZOS)
                imgs.append(columns(im, 2.7 if len(phones) == 1 else 4.5))  # an EN + AR pair stays whole
            out = FIG / f"{code}-phone.jpg"
            side_by_side(imgs).save(out, quality=85, optimize=True)
            made.append(out)
        for dev in ("desktop", "tablet"):
            p = d / f"{dev}.png"
            if p.exists():
                im = Image.open(p).convert("RGB")
                im = im.resize((1600, round(im.size[1] * 1600 / im.size[0])), Image.LANCZOS)
                out = FIG / f"{code}-{dev}.jpg"
                columns(im, 1.3, gap=40).save(out, quality=85, optimize=True)
                made.append(out)
    print(f"  {len(made)} previews in {FIG.relative_to(ROOT)}")


DIAGRAM_CSS = f"""
body {{ margin: 0; background: #fff; font-family: "Segoe UI", Arial, sans-serif; color: #16233D; }}
.wrap {{ padding: 28px; display: inline-block; }}
h3 {{ margin: 0 0 14px; color: {NAVY}; font-size: 20px; }}
.row {{ display: flex; align-items: stretch; gap: 0; }}
.box {{ border: 2px solid {NAVY}; border-radius: 12px; padding: 10px 12px; background: #fff; width: 150px; }}
.box .code {{ font-size: 12px; font-weight: 700; color: {BLUE}; letter-spacing: .04em; }}
.box .name {{ font-size: 15px; font-weight: 700; color: {NAVY}; margin: 2px 0 4px; }}
.box .note {{ font-size: 12px; color: {MUTED}; line-height: 1.35; }}
.box.alt {{ border-style: dashed; border-color: {MUTED}; }}
.box.warn {{ border-color: {ERROR}; background: #FBEAE8; }}
.arrow {{ align-self: center; width: 34px; text-align: center; color: {BLUE}; font-size: 24px; font-weight: 700; }}
.col {{ border-radius: 14px; padding: 14px; background: {BG}; border: 1px solid {BORDER}; width: 330px; }}
.col h4 {{ margin: 0 0 10px; font-size: 16px; color: {BLUE}; }}
.node {{ border: 2px solid {NAVY}; border-radius: 10px; background: #fff; padding: 7px 10px; margin: 6px 0; font-size: 14px; }}
.node b {{ color: {BLUE}; font-size: 12px; margin-right: 6px; }}
.node.tab {{ background: {NAVY}; color: #fff; }}
.node.tab b {{ color: {AMBER}; }}
.child {{ margin-left: 26px; position: relative; }}
.child::before {{ content: ""; position: absolute; left: -16px; top: -6px; bottom: 50%; border-left: 2px solid {BORDER}; border-bottom: 2px solid {BORDER}; width: 12px; }}
.legend {{ font-size: 12px; color: {MUTED}; margin-top: 12px; }}
"""


def html_diagram(name, body, width=1400, height=900):
    from PIL import Image, ImageChops
    html = TMP / f"{name}.html"
    fonts = ("<link rel='stylesheet' href='https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:"
             "wght@400;600;700;800&display=swap'>")
    css = DIAGRAM_CSS.replace('font-family: "Segoe UI"', 'font-family: "Plus Jakarta Sans", "Segoe UI"')
    html.write_text(f"<!doctype html><html><head><meta charset='utf-8'>{fonts}<style>{css}</style></head>"
                    f"<body><div class='wrap' id='w'>{body}</div></body></html>", encoding="utf-8")
    png = FIG / f"{name}.png"
    screenshot_html(html, png, width, height)
    im = Image.open(png).convert("RGB")
    bbox = ImageChops.difference(im, Image.new("RGB", im.size, "white")).getbbox()
    if bbox:  # trim the empty page around the drawing, keep a small margin
        m = 24
        im = im.crop((max(0, bbox[0] - m), max(0, bbox[1] - m), min(im.size[0], bbox[2] + m), min(im.size[1], bbox[3] + m)))
    im.save(png)
    print(f"  {png.relative_to(ROOT)}")


def box(code, name, note="", cls=""):
    return (f"<div class='box {cls}'><div class='code'>{code}</div><div class='name'>{name}</div>"
            f"<div class='note'>{note}</div></div>")


def flow(*items):
    parts = []
    for i, it in enumerate(items):
        if i:
            parts.append("<div class='arrow'>→</div>")
        parts.append(it)
    return "<div class='row'>" + "".join(parts) + "</div>"


def sitemap():
    def node(code, name, cls=""):
        return f"<div class='node {cls}'><b>{code}</b>{name}</div>"

    def child(html):
        return f"<div class='child'>{html}</div>"

    shared = (node("S1", "Landing page") + child(node("S2", "Sign in (patient / physiotherapist)"))
              + child(child(node("—", "Forgot password (not drawn, Q11)"))))
    patient = (node("P1", "Welcome and consent (first use)")
               + node("P2", "Today", "tab") + child(node("P3", "Exercise guide")) + child(child(node("P4", "Camera setup check")))
               + child(child(child(node("P5", "Live session")))) + child(child(child(child(node("P6", "Pain check")))))
               + child(child(child(child(child(node("P7", "Session summary"))))))
               + node("P8", "My progress", "tab") + child(node("P7", "Session summary"))
               + node("P9", "Settings", "tab"))
    therapist = (node("T1", "Dashboard", "tab") + child(node("T7", "Alerts (via Review)"))
                 + node("T2", "Patients", "tab") + child(node("T3", "Add patient (dialog)"))
                 + child(node("T4", "Patient profile")) + child(child(node("T5", "Session report")))
                 + child(child(node("T6", "Plan builder")))
                 + node("T7", "Alerts", "tab"))
    body = ("<h3>Sitemap: three areas, one sign-in</h3><div class='row' style='gap:22px'>"
            f"<div class='col'><h4>Public and shared</h4>{shared}</div>"
            f"<div class='col'><h4>Patient portal (phone first)</h4>{patient}</div>"
            f"<div class='col'><h4>Physiotherapist portal (desktop first)</h4>{therapist}</div></div>"
            "<div class='legend'>Navy boxes = the tabs / main navigation (patient: Today · Progress · Settings; "
            "physiotherapist: Dashboard · Patients · Alerts). Indented = opened from the item above. "
            "The language switch (EN | ع) is on every screen.</div>")
    html_diagram("sitemap", body, width=1300, height=1100)


def flows():
    html_diagram("flow_first_use", "<h3>Patient: first use (once)</h3>" + flow(
        box("T3", "Add patient", "the physiotherapist adds the patient; an e-mail invitation is sent"),
        box("e-mail", "Invitation link", "the patient sets a password (screen not drawn yet: Q1)", "alt"),
        box("S2", "Sign in", "role: I'm a patient"),
        box("P1", "Welcome and consent", "how it works, privacy, language, two consent boxes"),
        box("P2", "Today", "the plan is ready")), width=1300, height=420)
    html_diagram("flow_session", "<h3>Patient: a daily exercise session (the core loop)</h3>" + flow(
        box("P2", "Today", "tap Start on an exercise"),
        box("P3", "Exercise guide", "why, muscles, steps, mistakes, demo"),
        box("P4", "Camera setup", "Start is enabled only when the needed joints are visible"),
        box("P5", "Live session", "skeleton, angle, rep counter, one message at a time, voice"),
        box("P6", "Pain check", "0-10; at 7 or more: stop message + alert", "warn"),
        box("P7", "Summary", "accuracy, reps, best angle, mistakes, written summary")), width=1500, height=420)
    html_diagram("flow_plan", "<h3>Physiotherapist: new patient and plan</h3>" + flow(
        box("T2", "Patients", "+ Add patient"),
        box("T3", "Add patient", "details, side, language, invitation"),
        box("T6", "Plan builder", "exercises per week: sets, reps, target, days, rest, progression"),
        box("T6", "Publish to patient", "thresholds are examples: confirm first", "alt"),
        box("P2", "Patient's Today", "the plan appears on the patient's Today screen")), width=1300, height=420)
    html_diagram("flow_monitoring", "<h3>Physiotherapist: daily monitoring and alerts</h3>" + flow(
        box("T1", "Dashboard", "KPIs, needs your attention, recent sessions"),
        box("T7", "Alerts", "the rule that fired; Review"),
        box("T4", "Patient profile", "ROM vs target, accuracy and pain trends"),
        box("T5", "Session report", "every repetition, mistakes, PDF"),
        box("T6", "Edit plan", "or contact the patient outside the app", "alt"),
        box("T7", "Mark resolved", "with a short note")), width=1500, height=420)


def design_system_sheet():
    colors = [("Primary navy", "#1B2B4A", "buttons, app bars, selected navigation"),
              ("Secondary blue", "#2F5E9E", "links, secondary actions, ROM chart line"),
              ("Accent amber", "#E9A25A", "target marker, angle arcs (never body text)"),
              ("Background", "#F6F7F4", "page background (warm off-white)"),
              ("Ink", "#16233D", "body text"), ("Muted", "#5A6577", "secondary text"),
              ("Good", "#1F7A4D", "correct rep, on track"), ("Error", "#B3261E", "mistake, alert, high pain"),
              ("Warning", "#8A4808", "needs attention"), ("Camera stage", "#0B111E", "live session background")]
    chips = "".join(
        f"<div style='width:170px'><div style='height:64px;border-radius:12px;background:{c};"
        f"border:1px solid {BORDER}'></div><div style='font-weight:700;margin-top:6px;font-size:14px'>{n}</div>"
        f"<div style='font-family:Consolas,monospace;font-size:13px;color:{MUTED}'>{c}</div>"
        f"<div style='font-size:12px;color:{MUTED};line-height:1.3'>{u}</div></div>" for n, c, u in colors)
    type_scale = "".join(
        f"<div style='display:flex;align-items:baseline;gap:16px;margin:4px 0'>"
        f"<span style='width:90px;font-size:12px;color:{MUTED}'>{px}px · {w}</span>"
        f"<span style='font-size:{px}px;font-weight:{w};color:{NAVY};line-height:1.15'>{s}</span></div>"
        for px, w, s in [(40, 800, "Session complete"), (32, 800, "Good morning, Ahmed"), (24, 700, "Today's exercises"),
                         (18, 600, "Knee extension · 2 sets × 10 reps"), (16, 400, "Body text: Stand sideways to the camera."),
                         (14, 400, "Secondary text: Week 4 of 8 · Plan by Dr. Salma Adel")])
    buttons = (f"<div style='display:flex;gap:14px;align-items:center;margin-top:8px'>"
               f"<span style='background:{NAVY};color:#fff;border-radius:12px;padding:13px 22px;font-weight:700'>Start session</span>"
               f"<span style='border:2px solid {NAVY};color:{NAVY};border-radius:12px;padding:11px 22px;font-weight:700'>Save draft</span>"
               f"<span style='background:#E6F4EC;color:{GOOD};border-radius:999px;padding:6px 14px;font-weight:700;font-size:13px'>✓ On track</span>"
               f"<span style='background:#FBEAE8;color:{ERROR};border-radius:999px;padding:6px 14px;font-weight:700;font-size:13px'>! High pain</span>"
               f"<span style='background:#FDF1E3;color:{WARN};border-radius:999px;padding:6px 14px;font-weight:700;font-size:13px'>▲ Needs attention</span>"
               f"<span style='background:#0B111E;color:#fff;border-radius:12px;padding:8px 16px;font-size:26px;font-weight:800'>7<span style='font-size:15px;opacity:.7'> / 10</span></span>"
               f"</div>")
    body = (f"<h3>Design system “Clinical Calm”</h3>"
            f"<div style='display:grid;grid-template-columns:repeat(5,170px);gap:18px 18px'>{chips}</div>"
            f"<h3 style='margin-top:26px'>Type scale (Plus Jakarta Sans; Arabic: IBM Plex Sans Arabic)</h3>{type_scale}"
            f"<h3 style='margin-top:22px'>Buttons, chips and the rep counter</h3>{buttons}"
            f"<div class='legend'>Radius 12 px · spacing on an 8 px grid · touch targets at least 48 px · "
            f"status always = icon + word + colour, never colour alone.</div>")
    body = body.replace("font-family:Consolas", "font-family:Consolas")
    html_diagram("design_system", body, width=1100, height=1000)


GALLERY = """<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>AI Physical Therapy — screens</title>
<style>
:root {{ --navy:#1B2B4A; --blue:#2F5E9E; --bg:#F6F7F4; --ink:#16233D; --muted:#5A6577; --border:#DCE2EA; }}
* {{ box-sizing: border-box; }}
body {{ margin:0; background:var(--bg); color:var(--ink); font:15px/1.5 "Segoe UI", Arial, sans-serif; }}
header {{ background:var(--navy); color:#fff; padding:22px 24px; }}
header h1 {{ margin:0; font-size:24px; }} header p {{ margin:4px 0 0; opacity:.85; }}
main {{ max-width:1240px; margin:0 auto; padding:16px; }}
h2 {{ color:var(--navy); border-bottom:2px solid var(--blue); padding-bottom:6px; margin-top:28px; }}
.grid {{ display:grid; grid-template-columns:repeat(auto-fill, minmax(280px, 1fr)); gap:16px; }}
.card {{ background:#fff; border:1px solid var(--border); border-radius:12px; overflow:hidden; display:flex; flex-direction:column; }}
.card a.thumb {{ display:block; height:300px; overflow:hidden; background:#EEF1F5; border-bottom:1px solid var(--border); }}
.card img {{ width:100%; display:block; }}
.card .info {{ padding:10px 12px 12px; }}
.card .code {{ color:var(--blue); font-weight:700; font-size:13px; }}
.card .title {{ font-weight:700; color:var(--navy); }}
.card .what {{ color:var(--muted); font-size:13px; }}
.card .links a {{ color:var(--blue); font-size:13px; margin-right:10px; }}
</style></head>
<body><header><h1>AI Physical Therapy — UI/UX screens</h1>
<p>{count} designs of 18 screens, made in Stitch. Click a picture for the full size, or "HTML" for Stitch's code export.
All names and numbers are fictional sample data.</p></header>
<main>{sections}</main></body></html>"""


def gallery():
    groups = {"shared": "Public and shared", "patient": "Patient portal", "therapist": "Physiotherapist portal"}
    sections, count = [], 0
    for key, label in groups.items():
        cards = []
        for code, folder, title, what in SCREENS:
            if not folder.startswith(key):
                continue
            for png in sorted((UIUX / "screens" / folder).glob("*.png")):
                dev = DEVICE_NAMES[png.stem]
                rel = png.relative_to(UIUX).as_posix()
                cards.append(
                    f"<div class='card'><a class='thumb' href='{rel}'><img loading='lazy' src='{rel}' alt='{title}, {dev}'></a>"
                    f"<div class='info'><div class='code'>{code} · {dev}</div><div class='title'>{title}</div>"
                    f"<div class='what'>{what}</div><div class='links'><a href='{rel}'>PNG</a>"
                    f"<a href='{rel[:-4]}.html'>HTML</a></div></div></div>")
                count += 1
        sections.append(f"<h2>{label}</h2><div class='grid'>{''.join(cards)}</div>")
    (UIUX / "index.html").write_text(GALLERY.format(count=count, sections="".join(sections)), encoding="utf-8")
    print(f"  04_UI_UX_Design/index.html ({count} screens)")


def uiux():
    copy_designs()
    previews()
    sitemap()
    flows()
    design_system_sheet()
    gallery()


GROUPS = {"erd": erd, "planning": planning, "stakeholders": stakeholders, "uiux": uiux}

if __name__ == "__main__":
    TMP.mkdir(exist_ok=True)
    for name in sys.argv[1:] or list(GROUPS):
        print(name)
        GROUPS[name]()
