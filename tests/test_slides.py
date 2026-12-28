"""kai-slides: the slide linter and the editable-PPTX converter (python-pptx tests skip if it isn't installed)."""
import importlib.util
import pathlib
import textwrap

import pytest

SKILL = pathlib.Path(__file__).resolve().parents[1] / "plugins" / "kai-slides" / "skills" / "slide-deck"


def load(name):
    spec = importlib.util.spec_from_file_location(name, SKILL / "scripts" / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    import sys
    sys.path.insert(0, str(SKILL / "scripts"))
    spec.loader.exec_module(mod)
    return mod


sc = load("slidecheck")


def deck(tmp_path, body, front="marp: true\ntheme: kai"):
    p = tmp_path / "deck.md"
    p.write_text(f"---\n{front}\n---\n\n" + textwrap.dedent(body).strip() + "\n", encoding="utf-8")
    return p


def issues(r, sev=None):
    out = [(s, m) for s, m in r["deck"]] + [(s, m) for x in r["per_slide"] for s, m in x["issues"]]
    return [m for s, m in out if sev is None or s == sev]


def test_template_is_clean():
    r = sc.check(str(SKILL / "templates" / "talk.md"), minutes=7)
    assert r["errors"] == 0 and r["warnings"] == 0, issues(r)


def test_missing_marp_front_matter(tmp_path):
    r = sc.check(str(deck(tmp_path, "# Title", front="theme: kai")))
    assert any("marp: true" in m for m in issues(r, "error"))


def test_seven_bullets_is_an_error(tmp_path):
    bullets = "\n".join(f"- point {i}" for i in range(7))
    r = sc.check(str(deck(tmp_path, f"# T\n\n---\n\n## Too much\n\n{bullets}\n\n<!-- say it -->")))
    assert any("7 bullets" in m for m in issues(r, "error"))


def test_long_bullets(tmp_path):
    long = " ".join(["word"] * 21)
    mid = " ".join(["word"] * 14)
    r = sc.check(str(deck(tmp_path, f"# T\n\n---\n\n## S\n\n- {long}\n- {mid}\n\n<!-- n -->")))
    assert any("21 words" in m for m in issues(r, "error"))
    assert any("14 words" in m for m in issues(r, "warning"))


def test_missing_title_and_missing_image(tmp_path):
    r = sc.check(str(deck(tmp_path, "# T\n\n---\n\nJust text and ![](nope.png)")))
    errs = issues(r, "error")
    assert any("no title" in m for m in errs) and any("nope.png" in m for m in errs)


def test_image_that_exists_and_remote_images(tmp_path):
    (tmp_path / "fig.png").write_bytes(b"x")
    r = sc.check(str(deck(tmp_path, "# T\n\n---\n\n## S\n\n![](fig.png) ![](https://x.org/a.png) `![](inline-code.png)`\n\n<!-- n -->")))
    assert r["errors"] == 0, issues(r)


def test_separator_inside_code_fence_does_not_split(tmp_path):
    r = sc.check(str(deck(tmp_path, "# T\n\n---\n\n## Code\n\n```yaml\n---\na: 1\n```\n\n<!-- n -->")))
    assert r["slides"] == 2


def test_long_code_block(tmp_path):
    code = "\n".join(f"x{i} = {i}" for i in range(16))
    r = sc.check(str(deck(tmp_path, f"# T\n\n---\n\n## C\n\n```python\n{code}\n```\n\n<!-- n -->")))
    assert any("16 lines" in m for m in issues(r, "error"))


def test_directives_are_not_speaker_notes(tmp_path):
    body = "# T\n\n---\n\n<!-- _class: split -->\n\n## S\n\n- one\n- two\n- three"
    r = sc.check(str(deck(tmp_path, body)))
    assert any("no speaker notes" in m for m in issues(r, "warning"))
    r2 = sc.check(str(deck(tmp_path, body + "\n\n<!-- Note: say this -->")))
    assert not any("speaker notes" in m for m in issues(r2))


def test_slide_budget(tmp_path):
    slides = "\n\n---\n\n".join(f"## S{i}\n\nshort\n\n<!-- n -->" for i in range(20))
    r = sc.check(str(deck(tmp_path, "# T\n\n---\n\n" + slides)), minutes=5)
    assert any("for 5 minutes" in m for m in issues(r, "warning"))


def test_cli_exit_codes(tmp_path):
    good = deck(tmp_path, "# T")
    assert sc.main([str(good)]) == 0
    bad = tmp_path / "bad.md"
    bad.write_text("# no front matter\n", encoding="utf-8")
    assert sc.main([str(bad)]) == 1


def test_md2pptx_builds_editable_slides(tmp_path):
    pptx = pytest.importorskip("pptx")
    from PIL import Image
    Image.new("RGB", (400, 300), "white").save(tmp_path / "fig.png")
    p = deck(tmp_path, """
        # Title slide

        ## Subtitle here

        ---

        <!-- _class: split -->

        ## A claim title

        - first point
          - nested point
        - second point

        ![](fig.png)

        <!-- what to say -->

        ---

        ## Code slide

        ```python
        print("hi")
        ```
        """)
    m = load("md2pptx")
    out = tmp_path / "out.pptx"
    assert m.build(str(p), str(out)) == 3
    prs = pptx.Presentation(str(out))
    assert len(prs.slides) == 3
    texts = [[sh.text_frame.text for sh in s.shapes if sh.has_text_frame] for s in prs.slides]
    assert texts[0] == ["Title slide", "Subtitle here"]
    s2 = prs.slides[1]
    assert s2.shapes.title.text == "A claim title"
    body = [sh for sh in s2.placeholders if sh.placeholder_format.idx == 1][0].text_frame
    assert [(pp.text, pp.level) for pp in body.paragraphs] == [("first point", 0), ("nested point", 1), ("second point", 0)]
    assert any(sh.shape_type == 13 for sh in s2.shapes)          # picture
    assert s2.notes_slide.notes_text_frame.text == "what to say"
    assert any('print("hi")' in t for t in texts[2])
