#!/usr/bin/env python3
"""Lint a Marp slide deck.

    python slidecheck.py deck.md [--minutes 10] [--json]

Errors (exit code 1): no `marp: true` front matter, a slide with no title, more than 6 bullets,
a bullet over 20 words, a code block over 15 lines, an image that doesn't exist on disk.
Warnings: bullets over 12 words, more than 60 words of text on a slide, a content slide with no
speaker notes, and a slide count far from about one per minute.

Standard library only, so it runs anywhere Claude Code runs.
"""
import argparse
import json
import os
import re
import sys

MAX_BULLETS, BULLET_WARN, BULLET_ERR, WORDS_WARN, CODE_MAX = 6, 12, 20, 60, 15

# Marp directive keys: an HTML comment made only of these is a directive, anything else is a speaker note.
DIRECTIVES = {
    "theme", "style", "headingDivider", "size", "math", "paginate", "header", "footer", "class",
    "backgroundColor", "backgroundImage", "backgroundPosition", "backgroundRepeat", "backgroundSize",
    "color", "transition", "lang", "title", "description", "author", "image", "keywords", "url", "marp",
}
SEP = re.compile(r"^\s*(---|\*\*\*|___)\s*$")
FENCE = re.compile(r"^\s*(```|~~~)")
HEADING = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
BULLET = re.compile(r"^(\s*)([-*+]|\d+[.)])\s+(.*)$")
IMAGE = re.compile(r"!\[([^\]]*)\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
COMMENT = re.compile(r"<!--(.*?)-->", re.S)
INLINE_CODE = re.compile(r"`[^`]*`")


def split_deck(text):
    """-> (front_matter or None, [slide text, ...]). Separators inside code fences don't split."""
    lines = text.splitlines()
    front = None
    i = 0
    if lines and lines[0].strip() == "---":
        for j in range(1, len(lines)):
            if lines[j].strip() == "---":
                front = "\n".join(lines[1:j])
                i = j + 1
                break
    slides, cur, fenced = [], [], False
    for line in lines[i:]:
        if FENCE.match(line):
            fenced = not fenced
        if not fenced and SEP.match(line):
            slides.append("\n".join(cur))
            cur = []
        else:
            cur.append(line)
    slides.append("\n".join(cur))
    # a separator right after the front matter or at the very end makes an empty slide; drop those
    return front, [s for s in slides if s.strip()]


def is_directive(body):
    body = body.strip()
    if not body:
        return True
    for line in body.splitlines():
        m = re.match(r"^\s*_?([A-Za-z]+)\s*:", line)
        if not m or m.group(1) not in DIRECTIVES:
            return False
    return True


def words(s):
    s = re.sub(r"`[^`]*`", "x", s)                       # inline code counts as one word
    s = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", s)     # links/images -> their text
    s = re.sub(r"\$[^$]*\$", "x", s)                     # inline math as one word
    s = re.sub(r"[*_~#>|]", " ", s)
    return [w for w in s.split() if re.search(r"\w", w)]


def check_slide(n, slide, deck_dir):
    issues = []
    notes = [b for b in COMMENT.findall(slide) if not is_directive(b)]
    body = COMMENT.sub("", slide)
    title, bullets, text_words, fenced, code_len, images = None, [], 0, False, 0, []
    for line in body.splitlines():
        if FENCE.match(line):
            if fenced and code_len > CODE_MAX:
                issues.append(("error", f"code block of {code_len} lines (max {CODE_MAX}); keep only the lines that make the point"))
            fenced, code_len = not fenced, 0
            continue
        if fenced:
            code_len += 1
            continue
        for _alt, src in IMAGE.findall(INLINE_CODE.sub("", line)):   # `![](x)` in inline code is text, not an image
            images.append(src)
        h = HEADING.match(line)
        if h:
            title = title or h.group(2)
            continue
        b = BULLET.match(line)
        if b:
            bullets.append(b.group(3))
        text_words += len(words(IMAGE.sub("", line)))
    if fenced and code_len > CODE_MAX:
        issues.append(("error", f"code block of {code_len} lines (max {CODE_MAX})"))

    only_image = not title and images and text_words == 0
    if not title:
        issues.append(("warning" if only_image else "error",
                       "full-bleed image slide with no title" if only_image else "no title (start the slide with a # heading stating its point)"))
    if len(bullets) > MAX_BULLETS:
        issues.append(("error", f"{len(bullets)} bullets (max {MAX_BULLETS}); split the slide or use a figure"))
    for b in bullets:
        k = len(words(b))
        if k > BULLET_ERR:
            issues.append(("error", f"bullet of {k} words (max {BULLET_ERR}): \"{b[:50]}...\""))
        elif k > BULLET_WARN:
            issues.append(("warning", f"bullet of {k} words (aim for {BULLET_WARN} or fewer): \"{b[:50]}...\""))
    if text_words > WORDS_WARN:
        issues.append(("warning", f"{text_words} words of text (aim for {WORDS_WARN} or fewer); move detail into the speaker notes"))
    for src in images:
        if re.match(r"^(https?:|data:)", src):
            continue
        if not os.path.exists(os.path.join(deck_dir, src)):
            issues.append(("error", f"image not found: {src}"))
    content = n > 1 and (bullets or text_words > 8 or images)
    if content and not notes:
        issues.append(("warning", "no speaker notes (add <!-- what to say --> at the end of the slide)"))
    return {"slide": n, "title": title, "bullets": len(bullets), "words": text_words, "notes": bool(notes), "issues": issues}


def check(path, minutes=None):
    text = open(path, encoding="utf-8").read()
    front, slides = split_deck(text)
    deck_issues = []
    if front is None or not re.search(r"^\s*marp\s*:\s*true\s*$", front, re.M):
        deck_issues.append(("error", "front matter must contain `marp: true` (see templates/talk.md)"))
    deck_dir = os.path.dirname(os.path.abspath(path))
    results = [check_slide(i + 1, s, deck_dir) for i, s in enumerate(slides)]
    if minutes:
        n = len(slides)
        lo, hi = max(1, round(minutes * 0.5)), max(3, round(minutes * 1.5) + 1)
        if n < lo or n > hi:
            deck_issues.append(("warning", f"{n} slides for {minutes} minutes (expected about {lo}-{hi}; budget ~1 per minute)"))
    sevs = [sev for sev, _ in deck_issues] + [sev for r in results for sev, _ in r["issues"]]
    errors, warnings = sevs.count("error"), sevs.count("warning")
    return {"file": path, "slides": len(slides), "errors": errors, "warnings": warnings,
            "deck": deck_issues, "per_slide": results}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("deck")
    ap.add_argument("--minutes", type=float)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)
    r = check(a.deck, a.minutes)
    if a.json:
        print(json.dumps(r, indent=1))
    else:
        for sev, msg in r["deck"]:
            print(f"deck: {sev}: {msg}")
        for s in r["per_slide"]:
            for sev, msg in s["issues"]:
                print(f"slide {s['slide']} ({(s['title'] or 'untitled')[:40]}): {sev}: {msg}")
        print(f"{r['slides']} slides, {r['errors']} errors, {r['warnings']} warnings")
    return 1 if r["errors"] else 0


if __name__ == "__main__":
    sys.exit(main())
