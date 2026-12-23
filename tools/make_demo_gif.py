#!/usr/bin/env python3
"""Build assets/demo.gif from the real photo run (samples/short-story-rubric.png -> tests/runs/screenshot.md). Needs Pillow."""
import re
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H, PAD = 900, 560, 26
BG, INK, HEAD, ACC, MUTED = (247, 247, 252), (30, 30, 40), (52, 64, 140), (52, 64, 140), (112, 114, 126)
SANS = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
f, fb, fh, fs = (ImageFont.truetype(SANS, 17), ImageFont.truetype(BOLD, 17), ImageFont.truetype(BOLD, 24), ImageFont.truetype(SANS, 14))
PILL = "Rubric Decoder  |  rubric in, where the points are out"


def clean(s):
    s = re.sub(r"[\U0001F300-\U0001FAFF\u2600-\u27BF\uFE0F]", "", s)
    return s.replace("**", "").replace("*", "").replace("`", "").replace("- [ ]", "☐").strip()


def base(title):
    im = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(im)
    d.rectangle([0, 0, W, 46], fill=HEAD)
    d.text((PAD, 12), PILL, font=fb, fill=(255, 255, 255))
    if title:
        d.text((PAD, 60), title, font=fh, fill=HEAD)
    return im, d


def text_frame(title, lines, foot="Made-up sample rubric. Real run of the skill."):
    im, d = base(title)
    y = 102
    for color, bold, text in lines:
        for i, part in enumerate(textwrap.wrap(clean(text), 82) or [""]):
            if y > H - 50:
                break
            d.text((PAD, y), part, font=fb if bold and i == 0 else f, fill=color)
            y += 22
        y += 4
    d.text((PAD, H - 28), foot, font=fs, fill=MUTED)
    return im


def section(run, emoji):
    m = re.search(rf"#### {emoji}[^\n]*\n(.*?)(?=\n#### |\Z)", run, re.S)
    return m.group(1).strip() if m else ""


def main():
    run = (ROOT / "tests" / "runs" / "screenshot.md").read_text()
    im, d = base(None)
    shot = Image.open(ROOT / "samples" / "short-story-rubric.png").convert("RGB")
    shot.thumbnail((W - 2 * PAD, H - 110))
    im.paste(shot, ((W - shot.width) // 2, 70))
    d.text((PAD, H - 40), "\"took a pic of the rubric for my short story, what should i focus on\"", font=fb, fill=INK)
    frames, dur = [im], [3800]
    rows = [l for l in section(run, "🎯").splitlines() if l.startswith("|") and not l.startswith("|---") and "Criterion" not in l]
    lines = [(ACC if "**" in r else INK, "**" in r, "   ".join(c.strip() for c in r.strip("|").split("|"))) for r in rows]
    head = run.splitlines()[1]
    frames.append(text_frame("Where the points are", [(INK, False, head), (INK, False, "")] + lines)); dur.append(6000)
    top = [l for l in section(run, "🔍").splitlines() if l.startswith("- ")][:3]
    frames.append(text_frame("What gets you the A box", [(INK, True, l) for l in top])); dur.append(9000)
    hid = [l for l in section(run, "🫥").splitlines() if l.startswith("- ")][:3]
    frames.append(text_frame("Hidden priorities", [(INK, False, l) for l in hid])); dur.append(8000)
    chk = [l for l in section(run, "✅").splitlines() if l.startswith("- [ ]")]
    frames.append(text_frame("Before you submit", [(INK, False, l) for l in chk[:10]]
                             + [(MUTED, False, "It decodes and plans. It never writes the story for you.")])); dur.append(7000)
    out = ROOT / "assets" / "demo.gif"
    frames[0].save(out, save_all=True, append_images=frames[1:], duration=dur, loop=0, optimize=True)
    frames[2].save(ROOT / "assets" / "demo-top-level-frame.png")
    print(out, out.stat().st_size)


if __name__ == "__main__":
    main()
