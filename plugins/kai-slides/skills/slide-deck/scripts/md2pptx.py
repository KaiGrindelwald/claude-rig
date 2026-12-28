#!/usr/bin/env python3
"""Convert a Marp deck to an editable PowerPoint file (also opens in Google Slides and Keynote).

    pip install python-pptx
    python md2pptx.py deck.md -o deck.pptx

Marp's own --pptx export renders every slide as a picture. This builds real objects instead:
titles, bulleted text (nesting kept), images, code in a monospace box and speaker notes, on a
16:9 deck using PowerPoint's default theme, so collaborators can restyle and edit it.
Not converted: math (left as $...$ text), tables (left as text), and Marp CSS styling.
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from slidecheck import BULLET, COMMENT, FENCE, HEADING, IMAGE, INLINE_CODE, is_directive, split_deck  # noqa: E402

from pptx import Presentation  # noqa: E402
from pptx.util import Emu, Inches, Pt  # noqa: E402

W, H = Inches(13.333), Inches(7.5)
MARGIN, TOP = Inches(0.6), Inches(1.5)


def plain(s):
    """Markdown inline -> text: drop emphasis markers and link targets, keep the words."""
    s = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", s)
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", s)
    s = re.sub(r"(\*\*|__|\*|_|~~)(.+?)\1", r"\2", s)
    return s.replace("`", "").strip()


def parse_slide(md):
    notes = [b.strip() for b in COMMENT.findall(md) if not is_directive(b)]
    body = COMMENT.sub("", md)
    out = {"title": None, "level": None, "items": [], "images": [], "code": [], "notes": "\n\n".join(notes)}
    fenced, code = False, []
    for line in body.splitlines():
        if FENCE.match(line):
            if fenced:
                out["code"].append("\n".join(code))
            fenced, code = not fenced, []
            continue
        if fenced:
            code.append(line)
            continue
        for _alt, src in IMAGE.findall(INLINE_CODE.sub("", line)):
            out["images"].append(src)
        h = HEADING.match(line)
        if h and out["title"] is None:
            out["title"], out["level"] = plain(h.group(2)), len(h.group(1))
            continue
        if h:                                   # later headings (a subtitle, a sub-point) become text
            out["items"].append((0, plain(h.group(2))))
            continue
        b = BULLET.match(line)
        if b:
            out["items"].append((min(4, len(b.group(1).replace("\t", "  ")) // 2), plain(b.group(3))))
            continue
        t = plain(IMAGE.sub("", line))
        if t:
            out["items"].append((0, t))
    return out


def fit(path, box_w, box_h):
    from PIL import Image
    with Image.open(path) as im:
        w, h = im.size
    k = min(box_w / w, box_h / h)
    return int(w * k), int(h * k)


def build(deck_path, out_path):
    text = open(deck_path, encoding="utf-8").read()
    _, slides = split_deck(text)
    base = os.path.dirname(os.path.abspath(deck_path))
    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H
    L_TITLE, L_CONTENT, L_TITLE_ONLY = prs.slide_layouts[0], prs.slide_layouts[1], prs.slide_layouts[5]
    for i, md in enumerate(slides):
        s = parse_slide(md)
        imgs = [os.path.join(base, p) for p in s["images"] if not re.match(r"^(https?:|data:)", p) and os.path.exists(os.path.join(base, p))]
        is_title = s["level"] == 1 and not imgs and not s["code"] and len(s["items"]) <= 3
        if is_title:
            sl = prs.slides.add_slide(L_TITLE)
            sl.shapes.title.text = s["title"] or ""
            sub = sl.placeholders[1]
            sub.text = "\n".join(t for _, t in s["items"])
        else:
            # text on the left and visuals (images, code) on the right when a slide has both; otherwise full width
            visuals = bool(imgs or s["code"])
            sl = prs.slides.add_slide(L_CONTENT if s["items"] else L_TITLE_ONLY)
            t = sl.shapes.title
            t.text = s["title"] or ""
            t.left, t.top, t.width, t.height = MARGIN, Inches(0.35), W - 2 * MARGIN, Inches(1.0)
            full = W - 2 * MARGIN
            text_w = full // 2 if visuals else full
            if s["items"]:
                ph = sl.placeholders[1]
                ph.left, ph.top, ph.width, ph.height = MARGIN, TOP, Emu(text_w), H - TOP - Inches(0.5)
                tf = ph.text_frame
                for j, (lvl, txt) in enumerate(s["items"]):
                    p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                    p.text, p.level = txt, lvl
            x0 = MARGIN + (text_w + Inches(0.2) if s["items"] else 0)
            box_w = W - MARGIN - x0
            n_vis = len(imgs) + len(s["code"])
            box_h = (H - TOP - Inches(0.5)) // max(1, n_vis)
            k = 0
            for img in imgs:
                w, h = fit(img, int(box_w), int(box_h))
                sl.shapes.add_picture(img, int(x0 + (box_w - w) / 2), int(TOP + k * box_h), w, h)
                k += 1
            for code in s["code"]:
                tb = sl.shapes.add_textbox(int(x0), int(TOP + k * box_h), int(box_w), int(box_h))
                tf = tb.text_frame
                tf.word_wrap = True
                for j, line in enumerate(code.splitlines() or [""]):
                    p = tf.paragraphs[0] if j == 0 else tf.add_paragraph()
                    p.text = line
                    for r in p.runs:
                        r.font.name, r.font.size = "Consolas", Pt(14)
                k += 1
        if s["notes"]:
            sl.notes_slide.notes_text_frame.text = s["notes"]
    prs.save(out_path)
    return len(slides)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("deck")
    ap.add_argument("-o", "--out")
    a = ap.parse_args(argv)
    out = a.out or os.path.splitext(a.deck)[0] + "-editable.pptx"
    n = build(a.deck, out)
    print(f"wrote {out} ({n} slides)")


if __name__ == "__main__":
    main()
