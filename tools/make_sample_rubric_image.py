#!/usr/bin/env python3
"""Draw samples/short-story-rubric.png: a made-up rubric grid, like a photo of a handout, for the screenshot demo."""
import textwrap
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
F = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
FB = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
head = ["Criteria", "A (full marks)", "B", "C", "Pts"]
rows = [
    ["Plot & Conflict", "A clear central conflict that builds to a turning point and a resolution that follows from the character's choice.", "Clear conflict; resolution feels rushed or convenient.", "Conflict is unclear or never resolved.", "25"],
    ["Character", "Main character wants something specific and changes by the end; shown through actions and dialogue.", "Main character is clear but changes little.", "Characters are flat or confusing.", "25"],
    ["Show, Don't Tell", "Uses sensory details and dialogue to reveal emotion instead of naming it.", "Some sensory detail; emotions often named directly.", "Mostly tells.", "20"],
    ["Dialogue Format", "Correct punctuation and a new paragraph for each speaker.", "A few formatting errors.", "Many formatting errors.", "10"],
    ["Conventions", "Virtually no spelling or grammar errors.", "Some errors that don't confuse the reader.", "Errors confuse the reader.", "10"],
    ["Revision Notes", "Attaches peer review sheet and lists three specific changes made.", "Attaches peer review sheet with general changes.", "No peer review sheet.", "10"],
]
W = 1500
colw = [230, 470, 330, 330, 90]
f, fb, ft = ImageFont.truetype(F, 19), ImageFont.truetype(FB, 20), ImageFont.truetype(FB, 30)
wraps = [[textwrap.wrap(c, max(8, int(colw[i] / 10.5))) for i, c in enumerate(r)] for r in rows]
heights = [max(len(w) for w in r) * 25 + 24 for r in wraps]
H = 150 + 50 + sum(heights) + 80
img = Image.new("RGB", (W, H), (250, 248, 242))
d = ImageDraw.Draw(img)
d.text((40, 30), "English 9 · Short Story Rubric", font=ft, fill=(30, 30, 40))
d.text((40, 78), "Story length: 1,000-2,000 words. Due Monday. Attach your peer review sheet.", font=f, fill=(70, 70, 80))
x0, y = 40, 140
d.rectangle([x0, y, x0 + sum(colw), y + 46], fill=(225, 230, 240))
x = x0
for i, h in enumerate(head):
    d.text((x + 10, y + 12), h, font=fb, fill=(20, 20, 30))
    x += colw[i]
y += 46
for r, hgt in zip(wraps, heights):
    x = x0
    for i, lines in enumerate(r):
        for k, line in enumerate(lines):
            d.text((x + 10, y + 12 + k * 25), line, font=fb if i in (0, 4) else f, fill=(25, 25, 35))
        x += colw[i]
    d.line([x0, y + hgt, x0 + sum(colw), y + hgt], fill=(180, 180, 190), width=2)
    y += hgt
x = x0
for wdt in colw + [0]:
    d.line([x, 140, x, y], fill=(180, 180, 190), width=2)
    x += wdt
d.text((x0 + sum(colw) - 200, y + 20), "Total: 100", font=fb, fill=(20, 20, 30))
out = ROOT / "samples" / "short-story-rubric.png"
img.save(out)
print(out, img.size)
