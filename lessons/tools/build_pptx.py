#!/usr/bin/env python3
"""Builds lessons/pptx/NN.pptx from lessons/data/NN.json. Usage: build_pptx.py [n ...] [--data-dir D] [--out-dir D]"""
import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.dml import MSO_LINE_DASH_STYLE
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, MSO_AUTO_SIZE, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt

ROOT = Path(__file__).resolve().parents[2]
SERIES = "מדורת השבט"
BODY, DISPLAY = "Arial", "David"


def rgb(h):
    return RGBColor.from_string(h)


STONE, PAPER, INK, MUTED, RULE = map(rgb, ("F0EEE7", "FAF9F5", "17202B", "5C6570", "D9D5CA"))
TCHELET, SEC, TRAD, REL = map(rgb, ("1F47A3", "2B7A8B", "B5761A", "557336"))
LANES = {"sec": (SEC, "חילוני"), "trad": (TRAD, "מסורתי"), "rel": (REL, "דתי")}
STRANDS = (SEC, TRAD, REL)


# ---------- text ----------

def lines_needed(text, size, width_in):
    """Conservative word wrap estimate: average Hebrew glyph in Arial is about half an em."""
    per_line = max(1, int(width_in * 72 / (size * 0.52)))
    count = 0
    for para in str(text).split("\n"):
        used = 0
        count += 1
        for word in para.split():
            need = len(word) + (1 if used else 0)
            if used + need > per_line and used:
                count += 1
                used = len(word)
            else:
                used += need
    return count


def fit(texts, width_in, height_in, top, floor=20, gap=0.0, spacing=1.15):
    """Largest size in [floor, top] at which all paragraphs fit the box."""
    for size in range(top, floor - 1, -1):
        h = sum(lines_needed(t, size, width_in) for t in texts) * size * spacing / 72
        h += gap * size / 72 * (len(texts) - 1)
        if h <= height_in:
            return size
    print(f"  warning: text may overflow at {floor}pt: {str(texts[0])[:50]}...", file=sys.stderr)
    return floor


def style_run(run, size, color, font, bold):
    f = run.font
    f.size, f.bold = Pt(size), bold
    f.color.rgb = color
    f.name = font  # a:latin
    rpr = run._r.get_or_add_rPr()
    rpr.set("lang", "he-IL")
    anchor = rpr.find(qn("a:latin"))
    for tag in ("a:ea", "a:cs"):
        el = rpr.find(qn(tag))
        if el is None:
            el = rpr.makeelement(qn(tag), {})
            anchor.addnext(el)
        el.set("typeface", font)
        anchor = el


def write(frame, paras, size, color=INK, font=BODY, bold=False, align=PP_ALIGN.RIGHT,
          anchor=MSO_ANCHOR.TOP, gap=0.0):
    frame.word_wrap = True
    frame.auto_size = MSO_AUTO_SIZE.NONE
    frame.margin_left = frame.margin_right = Inches(0.05)
    frame.margin_top = frame.margin_bottom = Inches(0.02)
    frame.vertical_anchor = anchor
    frame.clear()
    for i, text in enumerate(paras):
        p = frame.paragraphs[0] if i == 0 else frame.add_paragraph()
        p.alignment = align
        p.line_spacing = 1.0
        p.space_after = Pt(size * gap)
        ppr = p._p.get_or_add_pPr()
        ppr.set("rtl", "1")
        run = p.add_run()
        run.text = str(text)
        style_run(run, size, color, font, bold)
        end = p._p.find(qn("a:endParaRPr"))
        if end is not None:
            end.set("lang", "he-IL")


def box(slide, x, y, w, h, paras, size, **kw):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    write(tb.text_frame, paras, size, **kw)
    return tb


def place(ph, x, y, w, h):
    ph.left, ph.top, ph.width, ph.height = Inches(x), Inches(y), Inches(w), Inches(h)


# ---------- shapes ----------

def rect(slide, x, y, w, h, fill=None, line=None, shape=MSO_SHAPE.RECTANGLE, width=1.0):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(width)
    s.shadow.inherit = False
    st = s._element.find(qn("p:style"))  # drop theme style so no viewer adds effects
    if st is not None:
        s._element.remove(st)
    return s


def curve(slide, points, color, width=3.0):
    pts = [(int(Inches(x)), int(Inches(y))) for x, y in points]
    fb = slide.shapes.build_freeform(pts[0][0], pts[0][1], scale=1.0)
    fb.add_line_segments(pts[1:], close=False)
    s = fb.convert_to_shape()
    s.fill.background()
    s.line.color.rgb = color
    s.line.width = Pt(width)
    s.shadow.inherit = False
    st = s._element.find(qn("p:style"))
    if st is not None:
        s._element.remove(st)
    return s


def strands(slide, x0, x1, y, spread, amp, converge=True, width=3.0):
    """Three threads flowing right to left; converge=True brings them together at the left end."""
    for i, color in enumerate(STRANDS):
        pts = []
        for k in range(81):
            u = k / 80  # 0 = right end
            s = u * u * (3 - 2 * u)
            off = (i - 1) * spread * (1 - s if converge else s)
            wave = amp * math.sin(u * math.pi * 3 + i * 2 * math.pi / 3)
            pts.append((x1 - (x1 - x0) * u, y + off + wave))
        curve(slide, pts, color, width)


def base(prs, layout, lesson, index, total):
    slide = prs.slides.add_slide(prs.slide_layouts[layout])
    bg = slide.background.fill
    bg.solid()
    bg.fore_color.rgb = STONE
    for y in (0.10, 0.22):  # tallit stripes
        rect(slide, 0, y, 13.333, 0.055, fill=TCHELET)
    if index > 1:
        box(slide, 7.0, 7.02, 5.8, 0.34, [f"{SERIES} · שיעור {lesson}"], 12, color=MUTED)
        box(slide, 0.5, 7.02, 2.0, 0.34, [f"{index} / {total}"], 12, color=MUTED, align=PP_ALIGN.LEFT)
    return slide


def heading(slide, text, x=0.7, y=0.45, w=11.95, h=1.05):
    title = slide.shapes.title
    place(title, x, y, w, h)
    write(title.text_frame, [text], fit([text], w - 0.15, h, 40, floor=26), font=DISPLAY, bold=True,
          anchor=MSO_ANCHOR.BOTTOM)


# ---------- layouts, one per slide type ----------

def s_title(slide, d, x, lesson):
    title = slide.shapes.title
    place(title, 1.2, 1.35, 11.3, 2.45)
    write(title.text_frame, [x["title"]], fit([x["title"]], 10.8, 2.15, 60, floor=32), font=DISPLAY, bold=True,
          anchor=MSO_ANCHOR.BOTTOM)
    sub = slide.placeholders[1]
    place(sub, 1.2, 4.05, 11.3, 1.2)
    write(sub.text_frame, [x["sub"]], fit([x["sub"]], 11.0, 1.15, 28), color=MUTED)
    rect(slide, 12.6, 1.55, 0.09, 3.55, fill=TCHELET)
    box(slide, 6.5, 0.6, 6.0, 0.55, [f"{SERIES} · שיעור {lesson}"], 24, color=TCHELET, bold=True, font=DISPLAY)
    if d.get("years"):
        box(slide, 0.8, 0.6, 4.0, 0.55, [d["years"]], 24, color=MUTED, font=DISPLAY, align=PP_ALIGN.LEFT)
    strands(slide, 0.0, 13.333, 6.25, 0.7, 0.16, width=4)


def s_question(slide, d, x, lesson):
    heading(slide, x["title"])
    rect(slide, 1.0, 1.85, 11.33, 4.35, fill=PAPER, line=RULE, shape=MSO_SHAPE.ROUNDED_RECTANGLE).adjustments[0] = 0.06
    box(slide, 1.6, 2.15, 10.1, 3.75, [x["text"]], fit([x["text"]], 9.9, 3.6, 48, floor=24), font=DISPLAY,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
    ring = rect(slide, 1.45, 1.4, 0.9, 0.9, fill=STONE, line=TCHELET, shape=MSO_SHAPE.OVAL, width=2)
    write(ring.text_frame, ["?"], 32, color=TCHELET, font=DISPLAY, bold=True, align=PP_ALIGN.CENTER,
          anchor=MSO_ANCHOR.MIDDLE)
    strands(slide, 1.0, 12.33, 6.6, 0.25, 0.08)


def s_text(slide, d, x, lesson):
    heading(slide, x["title"])
    b = x["bullets"]
    row = 5.0 / len(b)
    size = min(fit([t], 10.5, row - 0.25, 34) for t in b)
    for i, t in enumerate(b):
        y = 1.8 + i * row
        rect(slide, 12.3, y + 0.1, 0.12, row - 0.3, fill=STRANDS[i % 3])
        box(slide, 1.3, y, 10.8, row - 0.1, [t], size, anchor=MSO_ANCHOR.MIDDLE)
    curve(slide, [(0.55 + 0.12 * math.sin(k / 6), 1.8 + k * 0.1) for k in range(50)], TCHELET, 2)


def s_quote(slide, d, x, lesson):
    heading(slide, x["title"], w=10.6)
    box(slide, 11.45, 0.55, 1.3, 1.6, ["”"], 110, color=TCHELET, font=DISPLAY, align=PP_ALIGN.RIGHT)
    quote = x["quote"].strip()
    box(slide, 1.1, 1.8, 10.7, 3.95, [quote], fit([quote], 10.5, 3.9, 40), font=DISPLAY, anchor=MSO_ANCHOR.MIDDLE)
    rect(slide, 12.05, 2.0, 0.09, 3.6, fill=TCHELET)
    box(slide, 1.1, 5.95, 10.7, 0.95, [x["cite"]], fit([x["cite"]], 10.5, 0.9, 24), color=MUTED)


def s_voices(slide, d, x, lesson):
    heading(slide, x["title"])
    w, gap = 3.8, 0.27
    size = min(fit([v["line"]], w - 0.5, 3.05, 32) for v in x["voices"])
    for i, v in enumerate(x["voices"]):
        color, label = LANES[v["lane"]]
        left = 13.333 - 0.69 - w - i * (w + gap)  # first voice on the right
        rect(slide, left, 1.75, w, 5.05, fill=PAPER, line=RULE)
        rect(slide, left, 1.75, w, 0.14, fill=color)
        box(slide, left + 0.2, 2.05, w - 0.4, 0.35, [label], 20, color=color, bold=True)
        box(slide, left + 0.2, 2.4, w - 0.4, 0.9, [v["name"]], fit([v["name"]], w - 0.5, 0.85, 26, floor=20),
            font=DISPLAY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        rect(slide, left + w - 1.25, 3.38, 1.0, 0.04, fill=color)
        box(slide, left + 0.2, 3.55, w - 0.4, 3.15, [v["line"]], size)


def s_compare(slide, d, x, lesson):
    heading(slide, x["title"])
    size = min(fit(c["points"], 4.9, 3.75, 32, gap=0.5) for c in x["cols"])
    for i, c in enumerate(x["cols"]):
        color = (TCHELET, TRAD)[i]
        left = 6.95 if i == 0 else 0.7
        head = rect(slide, left, 1.75, 5.68, 0.95, fill=color)
        write(head.text_frame, [c["head"]], fit([c["head"]], 5.3, 0.85, 30, floor=20), color=PAPER,
              font=DISPLAY, bold=True, align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE)
        rect(slide, left, 2.7, 5.68, 4.2, fill=PAPER, line=RULE)
        body = box(slide, left + 0.2, 2.88, 5.28, 3.95, c["points"], size, gap=0.5)
        for p in body.text_frame.paragraphs:
            ppr = p._p.pPr
            ppr.set("marL", str(Inches(0.3)))  # PowerPoint reads marL as the start side, which is the right side here
            ppr.set("indent", str(-Inches(0.3)))
            ppr.insert(len(ppr), ppr.makeelement(qn("a:buFont"), {"typeface": BODY}))
            ppr.append(ppr.makeelement(qn("a:buChar"), {"char": "•"}))
    ring = rect(slide, 6.42, 1.98, 0.5, 0.5, fill=STONE, line=INK, shape=MSO_SHAPE.DIAMOND)
    ring.line.width = Pt(1.5)


def s_timeline(slide, d, x, lesson):
    heading(slide, x["title"])
    ev = x["events"]
    row = 5.1 / len(ev)
    size = min(fit([e["text"]], 9.3, row - 0.06, 30) for e in ev)
    rect(slide, 10.83, 1.75 + row / 2, 0.05, row * (len(ev) - 1), fill=TCHELET)
    for i, e in enumerate(ev):
        y = 1.75 + i * row
        color = STRANDS[i % 3]
        rect(slide, 10.71, y + row / 2 - 0.15, 0.3, 0.3, fill=STONE, line=color, shape=MSO_SHAPE.OVAL, width=3.5)
        box(slide, 11.15, y, 1.75, row, [e["year"]], fit([e["year"]], 1.6, row, 32, floor=20), color=color,
            font=DISPLAY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
        box(slide, 0.9, y, 9.55, row, [e["text"]], size, anchor=MSO_ANCHOR.MIDDLE)


def s_task(slide, d, x, lesson):
    heading(slide, x["title"])
    steps = x["steps"]
    row = 5.1 / len(steps)
    size = min(fit([t], 8.4, row - 0.18, 28) for t in steps)
    for i, t in enumerate(steps):
        y = 1.75 + i * row
        num = rect(slide, 12.05, y + row / 2 - 0.3, 0.6, 0.6, fill=TCHELET, shape=MSO_SHAPE.OVAL)
        write(num.text_frame, [str(i + 1)], 20, color=PAPER, bold=True, align=PP_ALIGN.CENTER,
              anchor=MSO_ANCHOR.MIDDLE)
        num.text_frame.margin_left = num.text_frame.margin_right = Emu(0)
        box(slide, 3.2, y, 8.65, row, [t], size, anchor=MSO_ANCHOR.MIDDLE)
        if i:
            rect(slide, 3.2, y, 9.45, 0.015, fill=RULE)
    rect(slide, 0.6, 2.9, 2.3, 2.3, fill=PAPER, line=TRAD, shape=MSO_SHAPE.OVAL, width=5)
    box(slide, 0.6, 3.25, 2.3, 1.0, [str(x["minutes"])], 54, color=TRAD, font=DISPLAY, bold=True,
        align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.BOTTOM)
    box(slide, 0.6, 4.25, 2.3, 0.45, ["דקות"], 22, color=MUTED, align=PP_ALIGN.CENTER)


def s_exit(slide, d, x, lesson):
    heading(slide, x["title"])
    card = rect(slide, 0.9, 1.8, 11.55, 4.65, fill=PAPER, line=TCHELET, width=2.25)
    card.line.dash_style = MSO_LINE_DASH_STYLE.DASH
    box(slide, 1.5, 2.05, 10.35, 2.5, [x["text"]], fit([x["text"]], 10.1, 2.4, 40, floor=24), font=DISPLAY,
        anchor=MSO_ANCHOR.MIDDLE)
    for k in range(2):  # writing lines
        rect(slide, 1.55, 5.25 + k * 0.7, 10.25, 0.015, fill=MUTED)
    box(slide, 8.5, 4.55, 3.35, 0.4, ["שם:"], 20, color=MUTED)
    strands(slide, 0.9, 12.45, 6.72, 0.18, 0.05)


LAYOUTS = {"title": s_title, "question": s_question, "text": s_text, "quote": s_quote, "voices": s_voices,
           "compare": s_compare, "timeline": s_timeline, "task": s_task, "exit": s_exit}


def build(n, data_dir, out_dir):
    d = json.loads((data_dir / f"{n:02d}.json").read_text("utf-8"))
    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
    for i, x in enumerate(d["slides"], 1):
        slide = base(prs, 0 if x["type"] == "title" else 5, n, i, len(d["slides"]))
        LAYOUTS[x["type"]](slide, d, x, n)
        if x.get("notes"):
            tf = slide.notes_slide.notes_text_frame
            write_notes(tf, x["notes"])
    prs.core_properties.title = f"{SERIES} · שיעור {n}: {d.get('title', '')}"
    prs.core_properties.language = "he-IL"
    # python-pptx's template carries its own editor name, comment and 2013 dates
    prs.core_properties.author = prs.core_properties.last_modified_by = SERIES
    prs.core_properties.comments = ""
    prs.core_properties.created = prs.core_properties.modified = datetime.now(timezone.utc).replace(tzinfo=None)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / f"{n:02d}.pptx"
    prs.save(out)
    print(out)


def write_notes(tf, notes):
    tf.clear()
    for i, line in enumerate(str(notes).split("\n")):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = PP_ALIGN.RIGHT
        p._p.get_or_add_pPr().set("rtl", "1")
        run = p.add_run()
        run.text = line
        run.font.name = BODY
        rpr = run._r.get_or_add_rPr()
        rpr.set("lang", "he-IL")
        cs = rpr.makeelement(qn("a:cs"), {"typeface": BODY})
        rpr.find(qn("a:latin")).addnext(cs)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("n", nargs="*", type=int)
    ap.add_argument("--data-dir", type=Path, default=ROOT / "lessons/data")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "lessons/pptx")
    a = ap.parse_args()
    numbers = a.n or sorted(int(p.stem) for p in a.data_dir.glob("[0-9][0-9].json"))
    failed = 0
    for n in numbers:
        try:
            build(n, a.data_dir, a.out_dir)
        except Exception as e:  # keep going: one bad lesson should not block the rest
            failed += 1
            print(f"lesson {n:02d} failed: {type(e).__name__}: {e}", file=sys.stderr)
    sys.exit(1 if failed or not numbers else 0)


if __name__ == "__main__":
    main()
