"""Lane E (T24): build the 15-slide final presentation and its text dump.

Run from the project root with the venv interpreter:
    .venv\\Scripts\\python.exe slides\\build_slides.py

Every number on a slide or in the speaker notes is read from outputs/metrics/metrics.json
(frozen at Gate 8) or from src/config.py; nothing is typed by hand. Figures come from
outputs/figures/. The deck is written to a temporary file and renamed (src.io.atomic_write).
Gate 10 (`python -m src.checks 10`) checks the result.
"""
from __future__ import annotations

import copy
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402
from pptx import Presentation  # noqa: E402
from pptx.chart.data import CategoryChartData  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN  # noqa: E402
from pptx.oxml.ns import qn  # noqa: E402
from pptx.util import Emu, Inches, Pt  # noqa: E402

from src import config as C  # noqa: E402
from src.io import atomic_write, read_json, write_text  # noqa: E402

OUT_PPTX = ROOT / "slides" / "Aggregation_Air_Final_Presentation.pptx"
OUT_MD = ROOT / "slides" / "slides_text.md"
FIG = ROOT / "outputs" / "figures"
M = read_json(ROOT / "outputs" / "metrics" / "metrics.json")
D = M["display"]  # exact strings Gate 10 searches for

# ------------------------------------------------------------------ number formatting (all from metrics.json)
def n0(x):  # integer with thousands separator
    return f"{int(round(x)):,}"


def f2(x):
    return f"{x:.2f}"


def f3(x):
    return f"{x:.3f}"


def pct1(x):  # fraction -> "18.9%"
    return f"{100 * x:.1f}%"


def pct0(x):
    return f"{100 * x:.0f}%"


def thr(x):  # 35.5 -> "35.5"
    return f"{x:g}"


data, cln = M["data"], M["data"]["cleaning"]
FT, PN, CH = M["full_test"], M["panel"]["models"], M["champion"]
SEG_X = M["segments"]["extreme"]
EXT_KEY = next(k for k in SEG_X if k != "not extreme")
CLF = M["classification"]
CLF_BEST = CLF["models"][CLF["best_model"]]["test"]
CLF_RF = CLF["models"]["rf"]["test"]
CLF_PERS = CLF["models"]["persistence"]["test"]
CLF_PERS_THR = f"{CLF['models']['persistence']['threshold']:g}"  # tuned on validation
KW = M["eda"]["kruskal"]
SEAS_MED, REG_MED = KW["season"]["group_medians"], KW["region"]["group_medians"]
DRV = M["drivers"]
SPEAR = {d["feature"]: d["rho"] for d in DRV["spearman"]}  # day-before (t−1) features vs PM2.5
import pandas as _pd  # noqa: E402
SP_DAY = _pd.read_csv(ROOT / "outputs" / "tables" / "eda_spearman.csv").set_index("variable").loc["pm25"]  # same-day, as in the report
SC = {s["id"]: s for s in M["scorecard"]}
MR = data["match_rates"]
SPL, SPD = M["splits"], M["split_dates"]
TS = M["lanes"]["ts"]
REG_FIT = {k: v["final_fit_seconds"] for k, v in M["lanes"]["regression"]["models"].items()}
UNH = thr(C.UNHEALTHY)
TEST_POS = CLF["class_balance"]["test"]["pos"]
TEST_N = CLF["class_balance"]["test"]["n"]
POS_RATE = f"{100 * CLF_BEST['positive_rate']:.3f}%"
ERR_RED = pct1(SC[2]["value"])
MAE_SHARE = pct1(SC[3]["value"])
REG_HI = max(REG_MED, key=REG_MED.get)
REG_LO = min(REG_MED, key=REG_MED.get)
SEAS_HI = max(SEAS_MED, key=SEAS_MED.get)
SEAS_LO = min(SEAS_MED, key=SEAS_MED.get)
EPS_REG, EPS_SEAS = f3(KW["region"]["epsilon2"]), f3(KW["season"]["epsilon2"])
KW_P = max(KW["season"]["p"], KW["region"]["p"])
KW_P_TXT = "p < 0.001" if KW_P < 0.001 else f"p = {KW_P:.3g}"
REGION_SHORT = {"Northern Rockies and Plains": "Northern Rockies & Plains"}
assert D["champion_name"] == CH["label"]

# ------------------------------------------------------------------ design system
W_IN, H_IN = 13.333, 7.5
DARK = RGBColor(0x1B, 0x27, 0x33)     # smoky charcoal-navy
INK = RGBColor(0x1F, 0x29, 0x33)
MUTED = RGBColor(0x5B, 0x67, 0x70)
ACCENT = RGBColor(0xC8, 0x62, 0x12)   # haze amber
TEAL = RGBColor(0x1F, 0x6F, 0x6D)
TINT = RGBColor(0xEE, 0xF2, 0xF5)
TINT_AMBER = RGBColor(0xFB, 0xEF, 0xE3)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
ICE = RGBColor(0xC9, 0xD6, 0xE0)
GOOD = RGBColor(0x2E, 0x7D, 0x4F)
BAD = RGBColor(0xB2, 0x3B, 0x2E)
HEAD_FONT, BODY_FONT = "Cambria", "Calibri"
MARGIN = 0.6
TITLE_BOX = (MARGIN, 0.38, W_IN - 2 * MARGIN, 0.9)
TOP = 1.5  # content starts here on every content slide

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(W_IN), Inches(H_IN)  # python-pptx defaults to 4:3
LAYOUT = prs.slide_layouts[5]  # "Title Only": gives every slide a real title placeholder
TOTAL = 15


def _font(run, size, color, bold=False, italic=False, face=BODY_FONT):
    f = run.font
    f.size, f.bold, f.italic, f.name = Pt(size), bold, italic, face
    f.color.rgb = color


def _bullet(paragraph, char="•", indent_in=0.25, color=None):
    pPr = paragraph._p.get_or_add_pPr()
    pPr.set("marL", str(Inches(indent_in)))
    pPr.set("indent", str(-Inches(indent_in)))
    for tag in ("a:buClr", "a:buFont", "a:buNone", "a:buChar"):
        for el in pPr.findall(qn(tag)):
            pPr.remove(el)
    if color is not None:
        clr = pPr.makeelement(qn("a:buClr"), {})
        srgb = clr.makeelement(qn("a:srgbClr"), {"val": str(color)})
        clr.append(srgb)
        pPr.append(clr)
    bf = pPr.makeelement(qn("a:buFont"), {"typeface": "Arial"})
    pPr.append(bf)
    bc = pPr.makeelement(qn("a:buChar"), {"char": char})
    pPr.append(bc)


def text_box(slide, x, y, w, h, paras, size=16, color=INK, anchor=MSO_ANCHOR.TOP, align=PP_ALIGN.LEFT,
             bullets=False, space_after=8, name=None, line_spacing=None):
    """paras: list of str or list of (text, {bold, color, italic, size}) run lists."""
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    if name:
        tb.name = name
    tf = tb.text_frame
    tf.word_wrap = True
    tf.margin_left = tf.margin_right = Inches(0.05)
    tf.margin_top = tf.margin_bottom = Inches(0.03)
    tf.vertical_anchor = anchor
    for i, para in enumerate(paras):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        if line_spacing:
            p.line_spacing = line_spacing
        runs = [(para, {})] if isinstance(para, str) else para
        for txt, o in runs:
            r = p.add_run()
            r.text = txt
            _font(r, o.get("size", size), o.get("color", color), o.get("bold", False), o.get("italic", False),
                  o.get("face", BODY_FONT))
        if bullets:
            _bullet(p, color=ACCENT)
    return tb


def card(slide, x, y, w, h, fill=TINT, name=None, radius=0.06):
    s = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, Inches(x), Inches(y), Inches(w), Inches(h))
    s.adjustments[0] = radius
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    if name:
        s.name = name
    return s


def circle(slide, x, y, d, fill, label, size=18, color=WHITE):
    s = slide.shapes.add_shape(MSO_SHAPE.OVAL, Inches(x), Inches(y), Inches(d), Inches(d))
    s.fill.solid()
    s.fill.fore_color.rgb = fill
    s.line.fill.background()
    s.shadow.inherit = False
    tf = s.text_frame
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run()
    r.text = label
    _font(r, size, color, bold=True)
    return s


def picture(slide, fname, x, y, w, h, align="center", base=None):
    """Insert a figure scaled to fit inside the box (x, y, w, h), keeping its aspect ratio."""
    path = (base or FIG) / fname
    with Image.open(path) as im:
        iw, ih = im.size
    scale = min(w / iw, h / ih)
    pw, ph = iw * scale, ih * scale
    px = x + (w - pw) / 2 if align == "center" else (x if align == "left" else x + w - pw)
    py = y + (h - ph) / 2
    pic = slide.shapes.add_picture(str(path), Inches(px), Inches(py), Inches(pw), Inches(ph))
    pic.name = f"Figure {fname}"
    return pic


SLIDE_DIAGRAM = ROOT / "slides" / "block_diagram_slides.png"


def make_slide_diagram():
    """Spec §0.8: a slide-only copy of the frozen block diagram with "drivers" relabelled.

    outputs/figures/block_diagram.png is frozen at Gate 8 (the report keeps it). In the copy, the third text
    line of the pink "07 Join + evaluation" box ("segments · drivers (permutation, robust OLS, Spearman)") is
    painted over with the box fill and redrawn as "segments · associated factors (...)" in the same font.
    The line is found from the pixels, not hard-coded, and the function fails loudly if the layout differs.
    """
    import matplotlib
    import numpy as np
    from PIL import ImageDraw, ImageFont

    src = Image.open(FIG / "block_diagram.png")
    dpi = src.info.get("dpi", (150, 150))
    im = src.convert("RGB")
    a = np.asarray(im).astype(int)
    fill = (0xF6, 0xE8, 0xF1)  # the 07 box colour in notebook 07
    ys, xs = np.where(np.abs(a - np.array(fill)).sum(2) <= 6)
    bx0, bx1, by0, by1 = xs.min(), xs.max(), ys.min(), ys.max()
    dark = (a[by0:by1, bx0 + 4:bx1 - 4].sum(2) < 300).any(1)
    bands, start = [], None
    for i, d in enumerate(dark):
        if d and start is None:
            start = i
        elif not d and start is not None:
            bands.append((by0 + start, by0 + i))
            start = None
    bands = [b for b in bands if b[1] - b[0] >= 10]  # text lines only, not the box edge
    assert len(bands) == 4, bands
    ly0, ly1 = bands[2]
    row = (a[ly0:ly1, bx0 + 4:bx1 - 4].sum(2) < 300).any(0)
    tx = np.where(row)[0]
    lx0, lx1 = bx0 + 4 + tx.min(), bx0 + 4 + tx.max()
    assert 500 < lx1 - lx0 < 700, (lx0, lx1)  # width of the original "drivers" line
    draw = ImageDraw.Draw(im)
    draw.rectangle([lx0 - 3, ly0 - 3, lx1 + 3, ly1 + 3], fill=fill)
    font = ImageFont.truetype(str(Path(matplotlib.get_data_path()) / "fonts" / "ttf" / "DejaVuSans.ttf"), 21)
    text = "segments · associated factors (permutation, robust OLS, Spearman)"
    l, t, r, b = font.getbbox(text)
    cx = (bx0 + bx1) / 2
    assert r - l < (bx1 - bx0) - 24, r - l
    draw.text((cx - (r - l) / 2 - l, ly0 - t + ((ly1 - ly0) - (b - t)) / 2), text, font=font, fill=(0, 0, 0))
    with atomic_write(SLIDE_DIAGRAM) as tmp:
        im.save(str(tmp), format="PNG", dpi=dpi)
    return SLIDE_DIAGRAM


SLIDE_FIGS = ROOT / "slides" / "figs"


def crop_title(name):
    """Slide copy of outputs/figures/<name> without its baked-in "Figure N. ..." title strip (the notebook's
    numbering doesn't match the report's). Same rule as report/build_report.py. Returns the file name."""
    import numpy as np
    im = Image.open(FIG / name)
    dpi = im.info.get("dpi", (150, 150))
    a = np.asarray(im.convert("L"))
    ink = (a < 235).any(axis=1)
    r0 = int(np.argmax(ink))
    gap = int(np.argmax(~ink[r0:])) + r0
    assert ink.any() and gap - r0 <= 0.1 * a.shape[0], f"unexpected title layout in {name}"
    SLIDE_FIGS.mkdir(exist_ok=True)
    with atomic_write(SLIDE_FIGS / name) as tmp:
        im.crop((0, gap, im.width, im.height)).save(str(tmp), format="PNG", dpi=dpi)
    return name


def chart_title(slide, x, y, w, text):
    text_box(slide, x, y, w, 0.4, [[(text, {"bold": True, "size": 15})]], space_after=0, name="Chart title")


# Slide-only redraws for legibility from the back of a room. Same numbers as the frozen figures: they read the
# frozen tables in outputs/tables/. Each figure is drawn at its on-slide size, so font sizes are real points.
OKABE_BLUE, OKABE_ORANGE, OKABE_YELLOW = "#0072B2", "#D55E00", "#E69F00"


def _mpl():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({"font.size": 14, "axes.titlesize": 15, "axes.labelsize": 15, "xtick.labelsize": 14,
                         "ytick.labelsize": 14, "legend.fontsize": 13, "axes.spines.top": False,
                         "axes.spines.right": False, "font.family": "DejaVu Sans"})
    return plt


def _save(fig, name):
    SLIDE_FIGS.mkdir(exist_ok=True)
    with atomic_write(SLIDE_FIGS / name) as tmp:
        fig.savefig(str(tmp), format="png", dpi=200)
    import matplotlib.pyplot as plt
    plt.close(fig)
    return name


VAR_NICE = {"pm25_prev": "PM2.5, day before", "co": "CO", "no2": "NO₂", "so2": "SO₂", "o3": "Ozone",
            "temp": "Temperature", "rh": "Humidity", "u": "Wind u (east–west)", "v": "Wind v (north–south)"}


def slide_spearman(w, h):
    import pandas as pd
    plt = _mpl()
    sp = pd.read_csv(ROOT / "outputs" / "tables" / "eda_spearman.csv").set_index("variable").loc["pm25"]
    sp = sp.drop("pm25").sort_values()
    fig, ax = plt.subplots(figsize=(w, h), layout="constrained")
    ax.barh([VAR_NICE.get(k, k) for k in sp.index], sp.values,
            color=[OKABE_ORANGE if v > 0 else OKABE_BLUE for v in sp.values])
    for i, v in enumerate(sp.values):  # labels to the right of the bar end (or of zero for negatives)
        ax.text(max(v, 0) + 0.015, i, f"{v:.2f}", va="center", ha="left", fontsize=13)
    ax.axvline(0, color="#333", lw=0.8)
    ax.set_xlim(min(-0.2, sp.min() - 0.03), 0.85)
    ax.set_xticks([0, 0.25, 0.5, 0.75])
    ax.set_xlabel("Spearman ρ (all site-days)")
    return _save(fig, "slide_spearman.png")


FEAT_NICE = {"pm25_lag1": "PM2.5 yesterday", "pm25_lag2": "PM2.5 2 days ago", "lat": "Latitude",
             "roll7_max": "7-day max PM2.5", "roll3_max": "3-day max PM2.5", "roll7_mean": "7-day mean PM2.5",
             "roll3_min": "3-day min PM2.5", "roll7_min": "7-day min PM2.5", "o3_lag1": "Ozone (t−1)",
             "doy_sin": "Day of year (sin)", "rh_lag1": "Humidity (t−1)", "no2_lag1": "NO₂ (t−1)",
             "temp_lag1": "Temperature (t−1)", "u_lag1": "Wind u (t−1)", "v_lag1": "Wind v (t−1)",
             "co_lag1": "CO (t−1)"}


def slide_importance(w, h, top=10):
    import pandas as pd
    plt = _mpl()
    pi = pd.read_csv(ROOT / "outputs" / "tables" / "eval_permutation_importance.csv").sort_values("rank").head(top)
    g = DRV["grouped_pm25_history"]
    labels = [f"All {len(g['features'])} PM2.5 history features"] + [FEAT_NICE.get(f, f) for f in pi["feature"]]
    vals = [g["importance"]] + list(pi["importance"])
    errs = [g.get("std", 0) or 0] + list(pi["std"])
    fig, ax = plt.subplots(figsize=(w, h), layout="constrained")
    ax.barh(labels[::-1], vals[::-1], xerr=errs[::-1], color=[OKABE_BLUE] * top + [OKABE_ORANGE],
            error_kw={"lw": 1.2, "capsize": 2})
    ax.set_xlabel("RMSE increase (µg/m³)")
    ax.tick_params(axis="y", labelsize=13)
    return _save(fig, "slide_importance.png")


def slide_rmse_mae(w, h):
    import numpy as np
    import pandas as pd
    plt = _mpl()
    ft = pd.read_csv(ROOT / "outputs" / "tables" / "eval_full_test.csv")
    short = {"Seasonal baseline": "Baseline", "Linear regression": "Linear", "Ridge": "Ridge",
             "Random forest": "Random\nforest", "HistGradientBoosting": "HistGB", "XGBoost": "XGBoost",
             "Persistence reference (t−1)": "Persistence\n(reference)"}
    x = np.arange(len(ft))
    fig, ax = plt.subplots(figsize=(w, h), layout="constrained")
    b1 = ax.bar(x - 0.2, ft["rmse"], 0.4, color=OKABE_BLUE, label="RMSE")
    b2 = ax.bar(x + 0.2, ft["mae"], 0.4, color=OKABE_YELLOW, label="MAE")
    ax.bar_label(b1, fmt="%.2f", fontsize=12, padding=2)
    ax.bar_label(b2, fmt="%.2f", fontsize=12, padding=2)
    ax.set_xticks(x, [short.get(m, m) for m in ft["model"]])
    ax.set_ylabel("Test error (µg/m³)")
    ax.set_ylim(0, ft["rmse"].max() * 1.15)
    ax.legend(loc="upper right", frameon=False, ncols=2)
    return _save(fig, "slide_rmse_mae.png")


def stat(slide, x, y, w, h, value, label, fill=TINT, vcolor=INK, vsize=30):
    card(slide, x, y, w, h, fill=fill, name=f"Stat {label}")
    text_box(slide, x + 0.12, y + 0.08, w - 0.24, h * 0.58, [[(value, {"bold": True, "size": vsize, "color": vcolor})]],
             anchor=MSO_ANCHOR.BOTTOM, space_after=0)
    text_box(slide, x + 0.12, y + h * 0.62, w - 0.24, h * 0.36, [label], size=13, color=MUTED, space_after=0)


NOTES: list[str] = []


def new_slide(title, notes, dark=False, section=None):
    s = prs.slides.add_slide(LAYOUT)
    n = len(prs.slides)
    if dark:
        bg = s.background.fill
        bg.solid()
        bg.fore_color.rgb = DARK
    t = s.shapes.title
    t.left, t.top, t.width, t.height = (Inches(v) for v in TITLE_BOX)
    tf = t.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.margin_left = Inches(0.05)
    p = tf.paragraphs[0]
    p.text = ""
    r = p.add_run()
    r.text = title
    p.alignment = PP_ALIGN.LEFT
    _font(r, 32, WHITE if dark else INK, bold=True, face=HEAD_FONT)
    if n > 1:  # slide number, bottom right
        text_box(s, W_IN - MARGIN - 1.0, H_IN - 0.45, 1.0, 0.3, [f"{n} / {TOTAL}"], size=10,
                 color=ICE if dark else MUTED, align=PP_ALIGN.RIGHT, space_after=0, name="Slide number")
    s.notes_slide.notes_text_frame.text = notes
    NOTES.append(notes)
    return s


def bullets(slide, x, y, w, h, items, size=16, space_after=10):
    return text_box(slide, x, y, w, h, items, size=size, bullets=True, space_after=space_after, name="Bullets")


# =========================================================================== 1. Title
s = new_slide(
    "Spatio-Temporal Analysis and Predictive Modeling of PM2.5 Concentrations Across the United States",
    f"Hi everyone, we're Aggregation Air: I'm Quinn McCarthy, and this is Itay Shemesh. Our project looks at "
    f"fine particulate matter, PM2.5, across the contiguous United States. We used four years of EPA monitoring "
    f"data, from 2021 through 2024, and worked with {D['cleaned_rows']} cleaned site-days from {data['sites']} "
    f"monitoring sites in all {len(data['regions'])} NOAA climate regions. We'll go from the question and data to "
    f"the models, the results and their limits. Itay will present the data, cleaning, exploratory analysis, "
    f"features and classification, and I'll take the system design and the regression results.",
    dark=True)
s.shapes.title.top = Inches(1.35)
s.shapes.title.height = Inches(2.0)
for p in s.shapes.title.text_frame.paragraphs:
    for r in p.runs:
        r.font.size = Pt(38)
text_box(s, MARGIN, 3.55, 11.5, 0.9,
         [[("Aggregation Air  ·  Quinn McCarthy  ·  Itay Shemesh", {"bold": True, "size": 22, "color": WHITE})],
          [("CPTS 475 Final Project  ·  December 2026", {"size": 16, "color": ICE})]], space_after=4)
chips = [(n0(data["sites"]), "monitoring sites"), (D["cleaned_rows"], "cleaned site-days"),
         (str(len(data["regions"])), "NOAA climate regions"), ("2021–2024", "EPA AirData, daily")]
cx = MARGIN
for val, lab in chips:
    card(s, cx, 5.15, 2.85, 1.35, fill=RGBColor(0x27, 0x36, 0x45), name=f"Chip {lab}")
    text_box(s, cx + 0.15, 5.22, 2.55, 0.7, [[(val, {"bold": True, "size": 28, "color": WHITE})]],
             anchor=MSO_ANCHOR.BOTTOM, space_after=0)
    text_box(s, cx + 0.15, 5.92, 2.55, 0.45, [lab], size=14, color=ICE, space_after=0)
    cx += 2.85 + 0.25

# =========================================================================== 2. Research question
s = new_slide(
    "Research Question",
    f"Here is our research question, which comes straight from our approved proposal. It has three parts. First: "
    f"how do PM2.5 concentrations vary across seasons and across geographic regions of the United States? Second: "
    f"which environmental and temporal factors are most strongly tied to unhealthy conditions? We call a day "
    f"Unhealthy when the daily mean is {UNH} micrograms per cubic meter or more, which is where the EPA's "
    f"Air Quality Index reaches the unhealthy-for-sensitive-groups range. And third: how accurately can we "
    f"predict tomorrow's PM2.5 at a monitor using only data up to today? That last part matters for how we set "
    f"everything up: every model input comes from the day before, so nothing from the day we're predicting can "
    f"leak in. The rest of the talk answers these three parts in order.")
text_box(s, MARGIN, TOP, W_IN - 2 * MARGIN, 1.1,
         [[("“How do PM2.5 concentrations vary across seasons and geographic locations in the United States, which "
            "environmental and temporal factors are most strongly associated with unhealthy conditions, and how "
            "accurately can future PM2.5 concentrations be predicted using historical air-quality and "
            "meteorological data?”", {"italic": True, "size": 17, "color": MUTED})]], space_after=0)
parts = [("1", "Where and when?", f"Seasonal and regional patterns across the {len(data['regions'])} NOAA climate regions"),
         ("2", "What marks bad days?", f"Factors associated with Unhealthy days (USG or worse, ≥ {UNH} µg/m³)"),
         ("3", "Can we forecast it?", "Next-day PM2.5 at each site, using only data up to the day before")]
cw = (W_IN - 2 * MARGIN - 2 * 0.4) / 3
for i, (num, head, body) in enumerate(parts):
    x = MARGIN + i * (cw + 0.4)
    card(s, x, 3.05, cw, 3.55, name=f"Question part {num}")
    circle(s, x + 0.35, 3.35, 0.75, ACCENT if i == 1 else TEAL, num, size=24)
    text_box(s, x + 0.35, 4.3, cw - 0.7, 0.5, [[(head, {"bold": True, "size": 21})]], space_after=0)
    text_box(s, x + 0.35, 5.0, cw - 0.7, 1.45, [body], size=16, color=INK, space_after=0)

# =========================================================================== 3. Motivation
s = new_slide(
    "Motivation: Why PM2.5 Matters",
    f"Why does this matter? PM2.5 is particulate matter smaller than 2.5 micrometers. Particles that small get "
    f"deep into the lungs, and some reach the bloodstream; the EPA links exposure to heart and lung disease. Daily "
    f"levels can change quickly, so a good next-day forecast gives people with asthma, older adults and outdoor "
    f"workers time to plan, and helps agencies decide when to issue alerts. The chart on the right is our "
    f"national daily mean across all {data['sites']} sites. Most days sit in a narrow band, but there are sharp "
    f"spikes, and the largest one, in June 2023, lines up with the Canadian wildfire smoke that reached much of the "
    f"East that month. People most need a warning on those spike days, and they're the hardest to predict.")
bullets(s, MARGIN, TOP + 0.1, 4.6, 5.2, [
    "Fine particles (≤ 2.5 µm) reach deep into the lungs; EPA links them to heart and lung disease",
    "A next-day forecast lets sensitive groups and agencies act before a bad-air day",
    "Sudden spikes, like June 2023 in the chart, coincide with wildfire smoke",
    "EPA's public monitors cover the whole contiguous U.S.",
], size=17, space_after=14)
chart_title(s, 5.5, TOP - 0.05, W_IN - MARGIN - 5.5, f"National daily mean PM2.5 across {data['sites']} sites, {C.YEARS[0]}–{C.YEARS[-1]}")
picture(s, crop_title("eda_national_daily.png"), 5.5, TOP + 0.4, W_IN - MARGIN - 5.5, 5.0, base=SLIDE_FIGS)

# =========================================================================== 4. Dataset
s = new_slide(
    "Dataset and Source: EPA AirData Daily Files",
    f"Our data is the EPA's AirData pre-generated daily summary files. We downloaded {len(C.ZIP_NAMES)} zip files: "
    f"{len(C.FILE_PARAMS)} parameters times {len(C.YEARS)} years. The target is the daily mean PM2.5 at each monitor, "
    f"EPA parameter code 88101, in micrograms per cubic meter. The raw PM2.5 files alone have "
    f"{n0(data['raw_rows'])} rows and {data['raw_columns']} columns. We added co-pollutants (ozone, carbon monoxide, "
    f"nitrogen dioxide, sulfur dioxide) and weather (temperature, relative humidity and wind). Those come from "
    f"different monitors, so we joined them at the same site when we could and otherwise used the county's "
    f"daily mean. The table shows the coverage that gave us: ozone and temperature are there for most site-days, "
    f"but carbon monoxide only for {pct0(MR['co']['total'])}. Missing values were filled and flagged, which we'll "
    f"come back to under limitations.")
bullets(s, MARGIN, TOP + 0.1, 5.4, 5.2, [
    f"EPA AirData pre-generated daily summaries, {C.YEARS[0]}–{C.YEARS[-1]}: {len(C.ZIP_NAMES)} zip files",
    "Target: daily mean PM2.5 per monitor (parameter 88101), µg/m³",
    f"{n0(data['raw_rows'])} raw PM2.5 rows × {data['raw_columns']} columns",
    "Covariates: O3, CO, NO2, SO2, temperature, humidity, wind, joined by site, then county",
], size=17, space_after=14)
rows = [("O3 (ppm)", "o3"), ("CO (ppm)", "co"), ("NO2 (ppb)", "no2"), ("SO2 (ppb)", "so2"),
        ("Temperature (°F)", "temp"), ("Relative humidity (%)", "rh"), ("Wind u/v (knots)", "u")]
tx, tw = 6.55, W_IN - MARGIN - 6.55
text_box(s, tx, TOP, tw, 0.45, [[("Share of PM2.5 site-days with each covariate", {"bold": True, "size": 16})]],
         space_after=0)
tbl = s.shapes.add_table(len(rows) + 1, 4, Inches(tx), Inches(TOP + 0.55), Inches(tw), Inches(0.46 * (len(rows) + 1))).table
for j, wdt in enumerate([2.5, 1.25, 1.25, 1.17]):
    tbl.columns[j].width = Inches(wdt)
hdr = ["Covariate", "Same site", "County fallback", "Total"]
for i in range(len(rows) + 1):
    for j in range(4):
        cell = tbl.cell(i, j)
        if i == 0:
            txt = hdr[j]
        else:
            lab, key = rows[i - 1]
            txt = lab if j == 0 else pct0(MR[key][["site", "county", "total"][j - 1]])
        cell.text = txt
        para = cell.text_frame.paragraphs[0]
        para.alignment = PP_ALIGN.LEFT if j == 0 else PP_ALIGN.RIGHT
        _font(para.runs[0], 14, WHITE if i == 0 else INK, bold=(i == 0 or j == 3))
        cell.fill.solid()
        cell.fill.fore_color.rgb = TEAL if i == 0 else (TINT if i % 2 else WHITE)
        cell.margin_left = cell.margin_right = Inches(0.1)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
text_box(s, tx, TOP + 0.6 + 0.46 * (len(rows) + 1), tw, 0.4,
         ["Wind speed and direction were turned into u/v components before averaging."], size=12, color=MUTED)

# =========================================================================== 5. System design (spec §0.8)
make_slide_diagram()
s = new_slide(
    "System Design and Workflow",
    f"Quinn: this is the system design, my part of the proposal. The top row is the data pipeline: download the "
    f"{len(C.ZIP_NAMES)} EPA files, clean them, join the weather and co-pollutant covariates, and build features. "
    f"Each step saves to a parquet store, and every file is written to a temporary name and then renamed, so a "
    f"crash never leaves a half-written file. After features, the work splits into three lanes that run at the "
    f"same time on separate shares of the CPU: regression, time series, and EDA plus classification. Each lane "
    f"writes only its own files. Notebook seven joins them into one metrics file, the source of every number in "
    f"this talk. Validation gates check each step, for example for leakage and row counts, and a full re-run from "
    f"the raw data confirmed that the model results reproduce.")
picture(s, SLIDE_DIAGRAM.name, MARGIN, TOP, 8.2, 5.05, align="left", base=SLIDE_DIAGRAM.parent)
bullets(s, MARGIN + 8.2 + 0.3, TOP + 0.1, W_IN - 2 * MARGIN - 8.5, 5.0, [
    "Seven notebooks, shared code in src/; a validation gate ends every step",
    "Parquet data store; every file written atomically (temp file, then rename)",
    "Three parallel lanes on split CPU cores, each writing only its own files",
    "One metrics.json feeds the report and these slides; full re-run checks reproducibility",
], size=15, space_after=14)

# =========================================================================== 6. Cleaning
comp = pct0(C.COMPLETENESS)
s = new_slide(
    "Data Cleaning and Subset Funnel",
    f"Cleaning took several steps. One site can report several rows for the same day, from different instruments "
    f"(EPA calls them POCs), sample durations, pollutant standards and event types. We kept one row per event type, "
    f"standard and duration, then averaged across instruments to get one value per site per day. Readings between "
    f"minus five and zero are normal instrument noise, so we set those {n0(cln['outliers']['clamped_to_zero'])} "
    f"values to zero and dropped the {cln['outliers']['dropped_below_-5']} that were lower. Next, we kept only sites "
    f"with at least {comp} of all {n0(C.DAYS_TOTAL)} days, which took us from {n0(cln['completeness']['sites_before'])} "
    f"sites to {n0(cln['completeness']['sites_eligible'])}. Last, the instructor asked for a manageable subset of at "
    f"least {n0(C.ROWS_FLOOR)} rows, so we allocated {data['sites']} sites across all {len(data['regions'])} regions "
    f"with a fixed random seed. That gave us {D['cleaned_rows']} site-days.")
cd = CategoryChartData()
cd.categories = ["Before completeness filter", f"≥ {comp} of days valid", "Selected subset"]
cd.add_series("Sites", (cln["completeness"]["sites_before"], cln["completeness"]["sites_eligible"], data["sites"]))
gf = s.shapes.add_chart(XL_CHART_TYPE.BAR_CLUSTERED, Inches(MARGIN), Inches(TOP), Inches(6.3), Inches(4.0), cd)
gf.name = "Chart site funnel"
ch = gf.chart
ch.has_title = True
ch.chart_title.text_frame.text = "Monitoring sites at each cleaning step"
_font(ch.chart_title.text_frame.paragraphs[0].runs[0], 16, INK, bold=True)
ch.has_legend = False
plot = ch.plots[0]
plot.gap_width = 60
plot.has_data_labels = True
dl = plot.data_labels
dl.number_format, dl.number_format_is_linked = "#,##0", False
dl.position = XL_LABEL_POSITION.OUTSIDE_END
dl.font.size, dl.font.color.rgb, dl.font.name = Pt(14), INK, BODY_FONT
ser = plot.series[0]
ser.format.fill.solid()
ser.format.fill.fore_color.rgb = TEAL
pt = ser.points[2]
pt.format.fill.solid()
pt.format.fill.fore_color.rgb = ACCENT
cat = ch.category_axis
cat.reverse_order = True
cat.tick_labels.font.size, cat.tick_labels.font.color.rgb, cat.tick_labels.font.name = Pt(13), INK, BODY_FONT
cat.format.line.color.rgb = ICE
cat.has_title = True
cat.axis_title.text_frame.text = "Cleaning step"
_font(cat.axis_title.text_frame.paragraphs[0].runs[0], 12, MUTED)
va = ch.value_axis
va.has_major_gridlines = True
va.major_gridlines.format.line.color.rgb = ICE
va.tick_labels.font.size, va.tick_labels.font.color.rgb, va.tick_labels.font.name = Pt(12), MUTED, BODY_FONT
va.format.line.fill.background()
va.has_title = True
va.axis_title.text_frame.text = "Number of monitoring sites"
_font(va.axis_title.text_frame.paragraphs[0].runs[0], 12, MUTED)
va.maximum_scale = 1250
va.minimum_scale = 0
stat(s, MARGIN, 5.75, 3.0, 1.2, n0(data["raw_rows"]), "raw PM2.5 rows")
text_box(s, MARGIN + 3.0, 5.95, 0.3, 0.7, [[("→", {"size": 26, "color": MUTED, "bold": True})]],
         align=PP_ALIGN.CENTER, space_after=0)
stat(s, MARGIN + 3.3, 5.75, 3.0, 1.2, D["cleaned_rows"], "cleaned site-days", fill=TINT_AMBER, vcolor=ACCENT)
bullets(s, 7.4, TOP + 0.1, W_IN - MARGIN - 7.4, 5.4, [
    "Deduplicate: one event type, standard and sample duration per site-day, then average instruments",
    f"Clamp small negatives [{C.CLAMP_LOW:g}, 0) to 0 ({n0(cln['outliers']['clamped_to_zero'])} values); "
    f"drop {cln['outliers']['dropped_below_-5']} below {C.CLAMP_LOW:g}",
    f"Keep sites with ≥ {comp} of {n0(C.DAYS_TOTAL)} days valid",
    f"Instructor subset: {data['sites']} sites spread over all {len(data['regions'])} NOAA regions (seed {C.SEED})",
    f"Result: {D['cleaned_rows']} site-days (floor was {n0(C.ROWS_FLOOR)})",
], size=16, space_after=12)

# =========================================================================== 6. EDA seasons and regions
def rname(r):
    return REGION_SHORT.get(r, r)


s = new_slide(
    "EDA: Seasons and Regions",
    f"Now the exploratory analysis. This chart shows daily PM2.5 for each region, split by season. Two things "
    f"stand out. First, regions differ: the South has the highest median at {f2(REG_MED[REG_HI])} micrograms, and "
    f"the Northern Rockies and Plains the lowest at {f2(REG_MED[REG_LO])}. Second, seasons differ, and not the "
    f"same way everywhere. Nationally, {SEAS_HI.lower()} has the highest median, {f2(SEAS_MED[SEAS_HI])}, and "
    f"{SEAS_LO.lower()} the lowest, {f2(SEAS_MED[SEAS_LO])}. But in the West and Northwest, winter and fall boxes "
    f"stretch much higher, which fits wood smoke and wildfire season. A Kruskal–Wallis test says both differences "
    f"are significant, {KW_P_TXT.replace('<', 'below')}. With this many rows, though, almost anything is significant, so we also report "
    f"effect size: epsilon squared is {EPS_REG} for region and {EPS_SEAS} for season. The differences are detectable "
    f"but small next to day-to-day swings.")
chart_title(s, MARGIN, TOP - 0.05, 8.3, "Daily PM2.5 by NOAA climate region and season (µg/m³)")
picture(s, crop_title("eda_season_region.png"), MARGIN, TOP + 0.4, 8.3, 5.0, align="left", base=SLIDE_FIGS)
bullets(s, 9.15, TOP + 0.1, W_IN - MARGIN - 9.15, 5.4, [
    f"Highest regional median: {rname(REG_HI)} ({f2(REG_MED[REG_HI])} µg/m³); lowest: {rname(REG_LO)} "
    f"({f2(REG_MED[REG_LO])})",
    f"{SEAS_HI} median is highest ({f2(SEAS_MED[SEAS_HI])}); {SEAS_LO.lower()} lowest ({f2(SEAS_MED[SEAS_LO])})",
    "West and Northwest spread out in winter and fall (wood smoke, wildfire)",
    f"Kruskal–Wallis {KW_P_TXT} for both, but effects are small: ε² = {EPS_REG} (region), {EPS_SEAS} (season)",
], size=16, space_after=12)

# =========================================================================== 7. EDA map and correlations
s = new_slide(
    "EDA: Map and Correlations",
    f"On the left, each dot is a monitoring site, colored by its four-year mean. The darkest dots, the highest "
    f"averages, are in California's San Joaquin Valley, a basin known for poor air. The "
    f"East and Midwest are moderate and fairly uniform, and the northern Plains are the cleanest. On the right "
    f"is each variable's Spearman rank correlation with same-day PM2.5. The strongest link is yesterday's PM2.5, "
    f"with a rho of {f2(SP_DAY['pm25_prev'])}. That's the first sign that recent history will dominate forecasting. "
    f"Same-day carbon monoxide and nitrogen dioxide come next, at {f2(SP_DAY['co'])} and {f2(SP_DAY['no2'])}; the "
    f"models only see the day before, where they drop to {f2(SPEAR['co_lag1'])} and {f2(SPEAR['no2_lag1'])}. Both come from combustion, like traffic and burning. Ozone is close to zero: it's "
    f"a summer, sunlight-driven pollutant, so it doesn't move with PM2.5 in a simple way.")
chart_title(s, MARGIN, TOP - 0.05, 6.6, f"Mean PM2.5 by monitoring site, {C.YEARS[0]}–{C.YEARS[-1]} (µg/m³)")
picture(s, crop_title("eda_map_mean.png"), MARGIN, TOP + 0.4, 6.6, 3.9, base=SLIDE_FIGS)
_sx = MARGIN + 6.6 + 0.3
_sw = W_IN - MARGIN - _sx
chart_title(s, _sx, TOP - 0.05, _sw, "What moves with same-day PM2.5")
picture(s, slide_spearman(_sw, 3.9), _sx, TOP + 0.4, _sw, 3.9, base=SLIDE_FIGS)
bullets(s, MARGIN, 5.95, W_IN - 2 * MARGIN, 1.1, [
    [("Highest site means: California's San Joaquin Valley; cleanest: northern Plains", {})],
    [(f"Yesterday's PM2.5 has the strongest rank correlation with today's (ρ = {f2(SPEAR['pm25_lag1'])}); "
      f"same-day CO and NO₂ follow (ρ = {f2(SP_DAY['co'])}, {f2(SP_DAY['no2'])})", {})],
], size=15, space_after=4)

# =========================================================================== 8. Features
tr, va_, te = SPD["train"], SPD["val"], SPD["test"]


def spoken(iso):  # "2021-01-02" -> "January 2021", easier to say than an ISO date
    import datetime as _dt
    return _dt.date.fromisoformat(str(iso)[:10]).strftime("%B %Y")
s = new_slide(
    "Feature Engineering and Leakage-Safe Design",
    f"From the cleaned data we built {data['n_features']} features. The core is PM2.5 history: the values from one "
    f"to seven days back, plus three-day and seven-day rolling mean, standard deviation, minimum and maximum. Each "
    f"rolling window is shifted by one day, so it never includes the day we're predicting. We added the previous "
    f"day's co-pollutants and weather, calendar terms for the target day, and each site's location and region. "
    f"Missing values are filled with medians from the training period only, and each gets a flag. The split on "
    f"the right is chronological: train from {spoken(tr[0])} to {spoken(tr[1])}, validation for one full year so it "
    f"covers every season, and test from {spoken(te[0])} to {spoken(te[1])}. AQI is never an input, since it's computed from same-day PM2.5. Lags "
    f"use a daily calendar, so a data gap can't shift a value onto the wrong day.")
bullets(s, MARGIN, TOP + 0.1, 6.1, 5.3, [
    "PM2.5 history: lags 1–7 days; 3- and 7-day rolling mean, std, min, max (shifted one day)",
    "Day t−1 co-pollutants and weather; calendar terms of day t; site location and region",
    "Missing values: training-period medians plus a missing flag",
    "No AQI and no same-day values; lags built on a daily calendar, never by row",
], size=17, space_after=14)
rx, rw = 7.2, W_IN - MARGIN - 7.2
stat(s, rx, TOP, rw, 1.35, str(data["n_features"]), "model features, all known by the end of day t−1",
     fill=TINT_AMBER, vcolor=ACCENT, vsize=34)
text_box(s, rx, TOP + 1.65, rw, 0.4, [[("Chronological split (rows)", {"bold": True, "size": 16})]], space_after=0)
tot = sum(SPL[k]["rows"] for k in ("train", "val", "test"))
bx = rx
colw3 = rw / 3
for k, (key, lab, fill, (a, b)) in enumerate((("train", "Train", TEAL, tr),
                                              ("val", "Validation", RGBColor(0x5B, 0x8E, 0x8C), va_),
                                              ("test", "Test", ACCENT, te))):
    bw = rw * SPL[key]["rows"] / tot  # bar width proportional to rows
    card(slide=s, x=bx, y=TOP + 2.15, w=bw, h=0.6, fill=fill, name=f"Split {lab}", radius=0.0)
    bx += bw
    lx = rx + k * colw3  # legend columns below the bar, so labels never run off the slide
    card(slide=s, x=lx, y=TOP + 2.98, w=0.22, h=0.22, fill=fill, name=f"Key {lab}", radius=0.0)
    text_box(s, lx + 0.3, TOP + 2.9, colw3 - 0.35, 1.2,
             [[(lab, {"bold": True, "size": 14})], [(f"from {a[:7]}", {"size": 13, "color": MUTED})], [(f"to {b[:7]}", {"size": 13, "color": MUTED})],
              [(f"{n0(SPL[key]['rows'])} rows", {"size": 13, "color": MUTED})]], space_after=0)
text_box(s, rx, TOP + 4.3, rw, 1.0,
         ["Tuning used validation only; the test half-year was scored once, after tuning was frozen."],
         size=14, color=MUTED)

# =========================================================================== 9. Models tested
s = new_slide(
    "Models Tested",
    f"We tested eight forecasting models, starting simple as the instructor asked, and we timed each final fit. "
    f"The table runs from a seasonal baseline, the average for that site and month, through linear models to "
    f"three tree ensembles. The random forest was the slowest, about {REG_FIT['rf']:.0f} seconds, and no more "
    f"accurate. Models seven and "
    f"eight are time-series models, SARIMA and Prophet, fitted separately for each site. To keep that manageable "
    f"we ran them on an {M['panel']['n_sites']}-site panel, two sites per region, forecasting one day ahead. "
    f"Prophet replaced the LSTM in our proposal. We also report persistence, which just predicts that tomorrow "
    f"equals today. For Unhealthy days we "
    f"trained four classifiers: persistence, logistic regression, random forest and XGBoost.")
mrows = [("1", "Seasonal baseline (site × month mean)", "Full test", f"{REG_FIT['baseline']:.2f}"),
         ("2", "Linear regression", "Full test", f"{REG_FIT['linear']:.2f}"),
         ("3", f"Ridge regression (α = {M['lanes']['regression']['models']['ridge']['config']['alpha']})", "Full test",
          f"{REG_FIT['ridge']:.2f}"),
         ("4", "Random forest", "Full test", f"{REG_FIT['rf']:.1f}"),
         ("5", "HistGradientBoosting", "Full test", f"{REG_FIT['histgb']:.2f}"),
         ("6", "XGBoost", "Full test", f"{REG_FIT['xgb']:.2f}"),
         ("7", "SARIMA (per site)", f"{M['panel']['n_sites']}-site panel", "—"),
         ("8", "Prophet (per site; replaced LSTM)", f"{M['panel']['n_sites']}-site panel", "—"),
         ("Ref", "Persistence (tomorrow = today)", "Both", "—")]
tw = 7.6
tbl = s.shapes.add_table(len(mrows) + 1, 4, Inches(MARGIN), Inches(TOP), Inches(tw), Inches(0.44 * (len(mrows) + 1))).table
for j, wdt in enumerate([0.6, 4.0, 1.7, 1.3]):
    tbl.columns[j].width = Inches(wdt)
hdr = ["#", "Regression model", "Scored on", "Final fit (s)"]
for i in range(len(mrows) + 1):
    for j in range(4):
        cell = tbl.cell(i, j)
        cell.text = hdr[j] if i == 0 else mrows[i - 1][j]
        para = cell.text_frame.paragraphs[0]
        para.alignment = PP_ALIGN.RIGHT if j == 3 else PP_ALIGN.LEFT
        is_champ = i > 0 and mrows[i - 1][0] == "6"
        _font(para.runs[0], 14, WHITE if i == 0 else (ACCENT if is_champ else INK), bold=(i == 0 or is_champ))
        cell.fill.solid()
        cell.fill.fore_color.rgb = TEAL if i == 0 else (TINT if i % 2 else WHITE)
        cell.margin_left = cell.margin_right = Inches(0.1)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
text_box(s, MARGIN, TOP + 0.44 * (len(mrows) + 1) + 0.12, tw, 0.4,
         ["Fit time = final refit on train + validation. Orange = champion (lowest validation RMSE)."],
         size=12, color=MUTED)
bullets(s, 8.6, TOP + 0.1, W_IN - MARGIN - 8.6, 5.3, [
    "Simple models first, with fit times recorded",
    f"SARIMA and Prophet forecast one day ahead on {M['panel']['n_sites']} sites (2 per region)",
    "Prophet replaced the proposed LSTM",
    "Unhealthy-day classifiers: persistence, logistic regression, random forest, XGBoost",
], size=16, space_after=14)

# =========================================================================== 10. Evaluation strategy
s = new_slide(
    "Evaluation Strategy",
    f"Here's how we evaluated the models. Every model was tuned on the "
    f"validation year only. After tuning, we refit on training plus validation and scored the test half-year "
    f"exactly once. "
    f"We fixed the rule for choosing the champion before testing: the lowest validation RMSE among models "
    f"one to six. For regression we report RMSE, which punishes big misses, MAE, the typical miss, and R "
    f"squared, against the seasonal baseline and persistence. Unhealthy days "
    f"are only {POS_RATE} of test site-days, so accuracy would be meaningless. For classification we use "
    f"precision-recall AUC, recall and F1, with the decision threshold picked on validation. We also broke errors "
    f"down by season, region and extreme days. The chart is the test week with the highest national mean. When "
    f"the national mean jumps, the champion and persistence both catch it a day late, while the seasonal "
    f"baseline stays flat. That lag is the limit of a one-day forecast.")
bullets(s, MARGIN, TOP + 0.1, 4.75, 5.4, [
    "Tune on validation only; refit on train + validation; score the test set once",
    "Champion rule fixed in advance: lowest validation RMSE among models 1–6",
    "Regression: RMSE, MAE, pooled R², against the seasonal baseline and persistence",
    f"Classification: PR-AUC, recall, F1 (Unhealthy = {POS_RATE} of test days); threshold set on validation",
    "Errors broken down by season, region and extreme days",
], size=16, space_after=12)
picture(s, "eval_window_peak_7day.png", 5.55, TOP, W_IN - MARGIN - 5.55, 5.45)

# =========================================================================== 11. Regression results
xe, ne = SEG_X[EXT_KEY], SEG_X["not extreme"]
s = new_slide(
    "Regression Results",
    f"Here are the regression results on the test set, July to December 2024. Our champion, chosen on validation, "
    f"is {D['champion_name']}. On test it reaches an R squared of {D['champion_test_r2']}, an RMSE of "
    f"{D['champion_test_rmse']} and an MAE of {D['champion_test_mae']} micrograms per cubic meter. The seasonal "
    f"baseline's RMSE is {D['baseline_test_rmse']}, so that's a {ERR_RED} reduction. To be upfront: on test, ridge "
    f"regression did better, with an RMSE of {f2(FT['ridge']['rmse'])}, and persistence got {f2(FT['persistence']['rmse'])}. "
    f"We report {D['champion_name']} because that was our pre-set rule. Why the gap? Two days at one "
    f"Massachusetts site went far above anything in the training data. Tree models can't predict above what "
    f"they've seen, and ridge can, so those two days flip the ranking; without them, the tree models come out "
    f"ahead. On the time-series panel, XGBoost also beat SARIMA and Prophet.")
stats = [(D["champion_name"], "champion (validation RMSE)", TINT_AMBER, ACCENT),
         (D["champion_test_r2"], "test R²", TINT, INK),
         (D["champion_test_rmse"], "test RMSE (µg/m³)", TINT, INK),
         (D["champion_test_mae"], "test MAE (µg/m³)", TINT, INK),
         (D["baseline_test_rmse"], "seasonal baseline RMSE", TINT, MUTED)]
sw = (W_IN - 2 * MARGIN - 4 * 0.25) / 5
for i, (v, lab, fill, col) in enumerate(stats):
    stat(s, MARGIN + i * (sw + 0.25), TOP, sw, 1.25, v, lab, fill=fill, vcolor=col, vsize=28)
chart_title(s, MARGIN, 2.95, 8.4, "Test error by model, full test set (Jul–Dec 2024)")
picture(s, slide_rmse_mae(8.4, 3.65), MARGIN, 3.35, 8.4, 3.65, align="left", base=SLIDE_FIGS)
bullets(s, 9.25, 3.05, W_IN - MARGIN - 9.25, 4.0, [
    f"{ERR_RED} lower RMSE than the seasonal baseline",
    f"Lowest test RMSE: ridge ({f2(FT['ridge']['rmse'])}); persistence {f2(FT['persistence']['rmse'])}",
    f"{xe['xgb']['n']} extreme days: XGBoost RMSE {f2(xe['xgb']['rmse'])} vs {f2(ne['xgb']['rmse'])} on all other days",
    f"Panel RMSE: XGBoost {f2(PN['xgb']['rmse'])}, SARIMA {f2(PN['sarima']['rmse'])}, Prophet {f2(PN['prophet']['rmse'])}",
], size=15, space_after=10)

# =========================================================================== 12. Classification results
s = new_slide(
    f"Classification Results: Unhealthy Days (≥ {UNH} µg/m³)",
    f"For the classification task we predict whether tomorrow will be Unhealthy, meaning {UNH} or more, "
    f"which is EPA's Unhealthy-for-Sensitive-Groups level or worse. These days are rare: only "
    f"{TEST_POS} of {n0(TEST_N)} test site-days, or {POS_RATE}. So we compare models by the area under the "
    f"precision-recall curve, shown here. The dashed line near the bottom is what random guessing would score. "
    f"XGBoost was chosen on validation. On test its PR-AUC is {f3(CLF_BEST['pr_auc'])}, and at the threshold we "
    f"picked on validation it caught {CLF_BEST['confusion']['tp']} of the {TEST_POS} Unhealthy days, a recall of "
    f"{f3(CLF_BEST['recall'])}, with {CLF_BEST['confusion']['fp']} false alarms. Random forest scored slightly "
    f"higher on test, {f3(CLF_RF['pr_auc'])}. And again, persistence is hard to beat: just flagging a day as "
    f"Unhealthy because yesterday was at least {CLF_PERS_THR} gives an F1 of {f3(CLF_PERS['f1'])}, slightly above XGBoost's "
    f"{f3(CLF_BEST['f1'])}. Unhealthy days tend to come in runs.")
picture(s, "clf_pr_curves.png", MARGIN, TOP, 6.9, 5.45, align="left")
rx = 7.85
rw = W_IN - MARGIN - rx
sw = (rw - 2 * 0.2) / 3
for i, (v, lab) in enumerate([(f3(CLF_BEST["pr_auc"]), "PR-AUC"), (f3(CLF_BEST["recall"]), "Recall"),
                              (f3(CLF_BEST["precision"]), "Precision")]):
    stat(s, rx + i * (sw + 0.2), TOP, sw, 1.2, v, lab, fill=TINT_AMBER if i == 0 else TINT,
         vcolor=ACCENT if i == 0 else INK, vsize=26)
bullets(s, rx, TOP + 1.5, rw, 3.9, [
    f"Rare class: {TEST_POS} of {n0(TEST_N)} test site-days ({POS_RATE})",
    f"XGBoost (chosen on validation; cards above) caught {CLF_BEST['confusion']['tp']} of {TEST_POS}, with "
    f"{CLF_BEST['confusion']['fp']} false alarms",
    f"Random forest had a slightly higher test PR-AUC ({f3(CLF_RF['pr_auc'])})",
    f"Persistence F1 {f3(CLF_PERS['f1'])} vs XGBoost {f3(CLF_BEST['f1'])}: bad days come in runs",
], size=16, space_after=12)

# =========================================================================== 14. Associated factors and scorecard
c4 = DRV["criterion4"]
# Review H3: OLS p-values (HC1) ignore within-site and same-day correlation, so also count the criterion-4
# features whose permutation importance exceeds twice its std across repeats.
_perm = {r["feature"]: r for r in DRV["permutation"]}
ROBUST = [f for f in c4["features_excl_history"] if _perm[f]["importance"] > 2 * _perm[f]["std"]]
ROBUST_N = len(ROBUST)
nice = {"lat": "latitude", "o3_lag1": "ozone", "doy_sin": "time of year", "rh_lag1": "humidity", "no2_lag1": "NO2"}
top5 = [nice.get(f, f) for f in c4["features_excl_history"][:5]]


def sc_line(i):
    s_ = SC[i]
    v = s_["value"]
    detail = {1: f"test R² {f3(v)} (target ≥ 0.85)",
              2: f"{pct1(v)} lower RMSE than baseline (target ≥ 15%)",
              3: f"MAE is {pct1(v)} of the test mean (target < 20%)",
              4: f"{int(v)} non-history associated factors (OLS p < 0.05; {ROBUST_N} robust) (target ≥ 3)",
              5: f"Kruskal–Wallis {KW_P_TXT} for season and region (target < 0.05)"}[i]
    return s_["label"], detail, s_["verdict"]


# the targets above restate the proposal's thresholds; assert they match the scorecard
assert [SC[i]["target"] for i in range(1, 6)] == [">= 0.85", ">= 0.15", "< 0.20", ">= 3", "< 0.05"]
lines = [sc_line(i) for i in range(1, 6)]
N_MET = sum(SC[i]["verdict"] == "Met" for i in range(1, 6))
N_MET_WORD = ["none", "one", "two", "three", "four", "five"][N_MET]
s = new_slide(
    "Interpretation: Associated Factors and Scorecard",
    f"Which inputs matter most to the model? On the left is permutation importance: how much the error grows when we "
    f"shuffle a feature. PM2.5 history dominates. Shuffling all the history features together raises RMSE by "
    f"{f2(DRV['grouped_pm25_history']['importance'])} micrograms. After that come smaller effects: "
    f"{', '.join(top5[:-1])} and {top5[-1]}. So day-to-day persistence of pollution matters most, with location, "
    f"season and weather adjusting it. These are associations at monitor locations, not causes. On the right is our scorecard against the five success criteria from the "
    f"proposal. We met {N_MET_WORD} of five. Pattern Identification counts as met, with a caveat: our p-values are "
    f"optimistic because daily values are correlated, and only {ROBUST_N} of those factors stand out clearly from "
    f"noise. We missed the R squared target of "
    f"0.85; looking back, that target was too ambitious for next-day forecasts that include wildfire extremes. "
    f"")
chart_title(s, MARGIN, TOP - 0.05, 5.6, f"Permutation importance, {D['champion_name']} (test set)")
picture(s, slide_importance(5.6, 3.95), MARGIN, TOP + 0.4, 5.6, 3.95, align="left", base=SLIDE_FIGS)
text_box(s, MARGIN, TOP + 4.45, 5.6, 1.0,
         [[("PM2.5 history dominates: ", {"bold": True}),
           (f"shuffling it raises RMSE by {f2(DRV['grouped_pm25_history']['importance'])} µg/m³. "
            f"Next: {', '.join(top5)}.", {})]], size=15, space_after=0)
rx = 6.55
rw = W_IN - MARGIN - rx
text_box(s, rx, TOP - 0.05, rw, 0.45, [[("Success criteria from the proposal", {"bold": True, "size": 16})]],
         space_after=0)
rh = 0.86
for k, (lab, detail, verd) in enumerate(lines):
    y = TOP + 0.5 + k * (rh + 0.1)
    met = verd == "Met"
    card(s, rx, y, rw, rh, fill=TINT, name=f"Criterion {k + 1}")
    # label and verdict share one paragraph so Gate 10 sees them on one line
    text_box(s, rx + 0.2, y + 0.06, rw - 0.4, rh - 0.12,
             [[(lab, {"bold": True, "size": 16}), ("   ", {}),
               (verd, {"bold": True, "size": 16, "color": GOOD if met else BAD})],
              [(detail, {"size": 13, "color": MUTED})]],
             anchor=MSO_ANCHOR.MIDDLE, space_after=2)

# =========================================================================== 15. Limitations, ethics, conclusions, sources
# Spec §0.8: limitations and ethics are merged into the closing slide so the deck stays at 15.
lib = {}
for line in (ROOT / "requirements.lock.txt").read_text(encoding="utf-8").splitlines():
    m_ = re.match(r"^([A-Za-z0-9_.\-]+)==([^\s;]+)", line)
    if m_:
        lib[m_.group(1).lower()] = m_.group(2)
REFS = [  # short author-year form for legibility; the full APA list is report §23
    "U.S. EPA (n.d.). AirData pre-generated daily summary files. aqs.epa.gov/aqsweb/airdata",
    "U.S. EPA (2024). Technical assistance document for the reporting of daily air quality (AQI).",
    "U.S. EPA (n.d.). Particulate matter (PM) basics.",
    "Karl & Koss (1984). NOAA U.S. climate regions.",
    "Pedregosa et al. (2011). Scikit-learn. JMLR 12.",
    "Chen & Guestrin (2016). XGBoost. KDD '16.",
    "Seabold & Perktold (2010). statsmodels. SciPy.",
    "Taylor & Letham (2018). Forecasting at scale (Prophet).",
    f"Python {sys.version.split()[0]}; pandas {lib.get('pandas')}, scikit-learn {lib.get('scikit-learn')}, "
    f"xgboost {lib.get('xgboost')}, statsmodels {lib.get('statsmodels')}, prophet {lib.get('prophet')}",
    "Full APA references: report §23.",
    "AI use: Claude Code assisted with the code, report and slides; all results come from running the pipeline.",
]
s = new_slide(
    "Limitations, Ethics, Conclusions and Sources",
    f"To wrap up, back to our three questions. Where and when: PM2.5 differs by region and season, highest in "
    f"the {rname(REG_HI)} region and in {SEAS_HI.lower()}, but those effects are small next to daily swings. What "
    f"is associated with bad days: recent PM2.5 history by far, with location, season, ozone and humidity adding "
    f"a little. How well can we forecast: {D['champion_name']} cut RMSE by {ERR_RED} against the seasonal "
    f"baseline, R squared {D['champion_test_r2']}, but ridge and persistence did as well or better on test, and "
    f"extreme days stay hard. The limits: these are associations at monitor locations, not causes, and not what "
    f"people actually breathe; covariates are patchy; and monitors are sparse in rural and low-income areas. A "
    f"missed Unhealthy day costs more than a false alarm, so this complements official AirNow forecasts rather "
    f"than replacing them. Next, we'd add wildfire smoke and forecast weather. Our sources are on the right. "
    f"Thank you, and we're happy to take questions.")
lw = 8.25  # wider: conclusions and limitations get the room; sources are short
y = TOP - 0.05
for head, color, items in [
    ("Conclusions", TEAL, [
        f"PM2.5 differs by region and season, but effects are small (ε² ≤ {max(EPS_REG, EPS_SEAS)})",
        "Recent PM2.5 history is the factor most strongly associated with next-day PM2.5",
        f"{D['champion_name']}: {ERR_RED} below the baseline (R² {D['champion_test_r2']}), but ridge and persistence "
        f"did as well or better on test; extremes stay hard",
    ]),
    ("Limitations and ethics", ACCENT, [
        "Associations at monitor locations, not causal effects or population exposure",
        f"One-day horizon; extreme days (≥\u00a0{UNH} µg/m³) badly missed; huge n makes p-values "
        f"near-automatic, so we report effect sizes",
        "Sparse rural and low-income monitoring; a missed Unhealthy day costs more than a false alarm; "
        "not a substitute for AirNow",
    ])]:
    text_box(s, MARGIN, y, lw, 0.4, [[(head, {"bold": True, "size": 19, "color": color})]], space_after=0)
    bullets(s, MARGIN, y + 0.42, lw, 1.95, items, size=15, space_after=7)
    y += 2.4
text_box(s, MARGIN, y, lw, 0.6,
         [[("Future work: ", {"bold": True, "color": TEAL}),
           ("wildfire-smoke and forecast-weather inputs, extreme-aware losses, longer horizons", {})]],
         size=15, space_after=0)
rx = MARGIN + lw + 0.3
rw = W_IN - MARGIN - rx
card(s, rx, TOP - 0.05, rw, 4.6, name="Sources card")  # sized to the short reference list
text_box(s, rx + 0.2, TOP + 0.05, rw - 0.4, 0.45, [[("Sources", {"bold": True, "size": 18})]], space_after=0)
text_box(s, rx + 0.2, TOP + 0.5, rw - 0.4, 3.95, REFS, size=11, color=INK, space_after=4, name="References")

assert len(prs.slides) == TOTAL, len(prs.slides)


# =========================================================================== write (temp file, then rename)
def dump_text(path: Path) -> list[dict]:
    """Read the built deck back with python-pptx: titles, on-slide text and notes."""
    out = []
    for i, sl in enumerate(Presentation(str(path)).slides, 1):
        title = sl.shapes.title.text if sl.shapes.title is not None else ""
        body = []
        for sh in sl.shapes:
            if sh == sl.shapes.title or sh.name == "Slide number":
                continue
            if sh.has_text_frame and sh.text_frame.text.strip():
                body += [t for t in sh.text_frame.text.split("\n") if t.strip()]
            if getattr(sh, "has_table", False) and sh.has_table:
                body += [" | ".join(c.text for c in r.cells) for r in sh.table.rows]
            if getattr(sh, "has_chart", False) and sh.has_chart:
                ch_ = sh.chart
                cats = list(ch_.plots[0].categories)
                vals = list(ch_.plots[0].series[0].values)
                body.append(f"[chart: {ch_.chart_title.text_frame.text}] " +
                            "; ".join(f"{c}: {int(v):,}" for c, v in zip(cats, vals)))
            if sh.shape_type == 13:
                body.append(f"[figure: {sh.name.replace('Figure ', '')}]")
        notes = sl.notes_slide.notes_text_frame.text.strip()
        out.append({"n": i, "title": title, "body": body, "notes": notes})
    return out


QA = [
    ("Why is your champion XGBoost when ridge had a lower test RMSE?",
     f"We fixed the rule before looking at the test set: the champion is the model with the lowest validation RMSE "
     f"among models 1–6. XGBoost won on validation (RMSE {f2(CH['val']['rmse'])}). On test, ridge had "
     f"{f2(FT['ridge']['rmse'])} vs XGBoost {D['champion_test_rmse']}. Switching after seeing test results would "
     f"be test-set selection, so we report the result as it came out and say so openly."),
    (f"Why is R² so far below the {SC[1]['target'].replace('>= ', '')} target?",
     f"Next-day PM2.5 is noisy, and the test half-year has {xe['xgb']['n']} extreme site-days (≥ {UNH} µg/m³) where every "
     f"model misses by tens of µg/m³ (XGBoost RMSE {f2(xe['xgb']['rmse'])} there vs {f2(ne['xgb']['rmse'])} on other "
     f"days). R² and RMSE are dominated by those few days. On the {M['panel']['n_sites']}-site panel XGBoost's R² is "
     f"{f3(PN['xgb']['r2'])}. In hindsight 0.85 was too ambitious for a one-day forecast without smoke data."),
    ("How did you prevent data leakage?",
     "Every input comes from day t−1 or earlier, plus calendar terms of day t and static site facts. Rolling windows "
     "are shifted by one day, lags are computed on a daily calendar (not by row), imputation medians come from the "
     "training period only, AQI is never used, and the split is chronological with tuning on validation only. Each "
     "model's test score is recorded with a flag so it can't be re-run under a different configuration."),
    ("Why does persistence do so well?",
     f"PM2.5 is strongly autocorrelated (Spearman ρ = {f2(SPEAR['pm25_lag1'])} with the previous day), and bad days "
     f"come in runs. Persistence's test RMSE is {f2(FT['persistence']['rmse'])}; for Unhealthy-day classification "
     f"its F1 is {f3(CLF_PERS['f1'])} vs XGBoost {f3(CLF_BEST['f1'])}. XGBoost is still better on PR-AUC "
     f"({f3(CLF_BEST['pr_auc'])} vs {f3(CLF_PERS['pr_auc'])}), meaning it ranks risky days better overall."),
    ("Why Prophet instead of the LSTM from the proposal?",
     f"Time and compute: fitting one model per site, Prophet and SARIMA are fast and reproducible on a CPU. Both were "
     f"run one step ahead on an {M['panel']['n_sites']}-site panel (two per region). Panel RMSE: SARIMA "
     f"{f2(PN['sarima']['rmse'])}, Prophet {f2(PN['prophet']['rmse'])}, XGBoost {f2(PN['xgb']['rmse'])}."),
    ("Your Kruskal–Wallis p-values are essentially zero. Isn't that a strong result?",
     f"With {D['cleaned_rows']} rows almost any difference is significant, so we report effect sizes: ε² = {EPS_REG} "
     f"for region and {EPS_SEAS} for season. The differences are detectable but explain only a small share of the "
     f"variation."),
    (f"Why a subset of {data['sites']} sites instead of all monitors?",
     f"The instructor asked for a manageable subset with at least {n0(C.ROWS_FLOOR)} cleaned rows covering all years "
     f"and a range of locations. After the completeness filter ({n0(cln['completeness']['sites_eligible'])} eligible "
     f"sites), we allocated {data['sites']} sites across all {len(data['regions'])} regions with seed {C.SEED}, "
     f"giving {D['cleaned_rows']} site-days."),
    (f"Slide 8 shows CO correlated at {f2(SP_DAY['co'])} with PM2.5, but the model's inputs are weaker. Which is it?",
     f"Both are right. The chart is the same-day correlation with PM2.5 (CO {f2(SP_DAY['co'])}, NO₂ "
     f"{f2(SP_DAY['no2'])}), the same values as the report's correlation figure. The models only use the day "
     f"before, where the correlations are lower (CO {f2(SPEAR['co_lag1'])}, NO₂ {f2(SPEAR['no2_lag1'])}), "
     f"because same-day values aren't known when forecasting."),
    ("How did you handle missing covariates?",
     f"Weather and co-pollutant monitors are rarer than PM2.5 monitors. We used the same-site value when it existed, "
     f"otherwise the county's daily mean, then filled the rest with training-period medians and added a missing "
     f"flag. Total coverage ranges from {pct0(MR['co']['total'])} (CO) to {pct0(MR['o3']['total'])} (ozone)."),
    ("Why PR-AUC rather than accuracy for Unhealthy days?",
     f"Only {POS_RATE} of test site-days are Unhealthy, so predicting 'Healthy' every day would be "
     f"{100 * (1 - CLF_BEST['positive_rate']):.1f}% accurate and useless. PR-AUC focuses on how well the model finds the rare positives."),
    ("What would you do with more time?",
     "Add wildfire-smoke data (for example satellite smoke plumes) and forecast weather rather than yesterday's "
     "observed weather, train with losses that weight extreme days, and extend to 2–3-day horizons."),
]


def write_md(items: list[dict]):
    wpm = 140
    words = [len(it["notes"].split()) for it in items]
    total_s = sum(w / wpm * 60 for w in words)
    lines_ = ["# Aggregation Air: final presentation, slide text",
              "",
              "Dumped from `slides/Aggregation_Air_Final_Presentation.pptx` with python-pptx by `slides/build_slides.py`. "
              "Every number comes from `outputs/metrics/metrics.json` or `src/config.py`.",
              "",
              f"Estimated speaking time at {wpm} words per minute: **{total_s / 60:.1f} min** "
              f"({sum(words):,} words of notes; {min(words)}–{max(words)} words per slide).",
              "",
              "Suggested split (balanced for the participation grade): Itay presents slides 4 and 6–9 (data, cleaning, "
              "EDA, features) and 13 (classification); Quinn presents 1–3, 5 (system design), 10–12, 14 and 15. "
              "Either can read any slide's notes.",
              ""]
    for it, w in zip(items, words):
        lines_ += [f"## Slide {it['n']}: {it['title']}", ""]
        lines_ += [f"- {b}" for b in it["body"]]
        lines_ += ["", f"**Speaker notes** ({w} words, about {w / wpm * 60:.0f} s):", "", it["notes"], ""]
    lines_ += ["## Likely questions and answers", "",
               "Preparation for the graded Q&A. Not a slide.", ""]
    for q, a in QA:
        lines_ += [f"**Q: {q}**", "", f"A: {a}", ""]
    write_text(path=OUT_MD, text="\n".join(lines_))
    return total_s, words


if __name__ == "__main__":
    with atomic_write(OUT_PPTX) as tmp:
        prs.save(str(tmp))
        items = dump_text(tmp)  # read the temp file back before the rename
    total_s, words = write_md(items)
    print(f"wrote {OUT_PPTX.name}: {len(items)} slides; notes {min(words)}-{max(words)} words/slide; "
          f"estimated {total_s / 60:.1f} min at 140 wpm")
