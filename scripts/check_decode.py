#!/usr/bin/env python3
"""Check a Rubric Decoder reply against the decoded rubric before it's sent.

Usage: python3 scripts/check_decode.py reply.md [--decoded .rubric/decoded.json] [--asked-to-write]
Exit 0 = pass, 1 = problems (printed one per line).
"""
import argparse
import itertools
import json
import re
import sys
from pathlib import Path

SECTIONS = ["🎯", "🔍", "🫥", "🧱", "✅"]
SECTION_NAMES = {"🎯": "Where the points are", "🔍": "What gets you the top level", "🫥": "Hidden priorities",
                 "🧱": "Outline", "✅": "Before you submit"}
WRITE_FOR_THEM = re.compile(r"here(?:'s| is) (?:your|the) (?:essay|paper|report|draft)|in conclusion,|this essay will argue|"
                            r"i have written|below is (?:your|the|a) (?:full|complete) (?:essay|draft|report)", re.I)


def split_sections(text):
    idx = {}
    for e in SECTIONS + ["❓"]:
        m = re.search(rf"^#*\s*\**\s*{re.escape(e)}", text, re.M)
        if m:
            idx[e] = m.start()
    order = sorted(idx.items(), key=lambda kv: kv[1])
    out = {}
    for i, (e, start) in enumerate(order):
        end = order[i + 1][1] if i + 1 < len(order) else len(text)
        out[e] = text[start:end]
    return out, [e for e, _ in order]


def norm(s):
    return re.sub(r"[^a-z0-9&]+", " ", s.lower()).strip()


def mentions(block, name):
    nb, nn = norm(block), norm(name)
    if nn in nb:
        return True
    toks = [t for t in nn.split() if len(t) > 2 and t != "and"]
    return bool(toks) and all(t in nb for t in toks[:2])


def fmt(x):
    return f"{x:g}"


def allowed_numbers(d):
    pts = [c["points"] or 0 for c in d["criteria"]]
    pcts = [c["percent"] or 0 for c in d["criteria"]]
    ok_pts, ok_pct = {d["total"]}, {100.0}
    n = len(pts)
    for r in range(1, min(n, 12) + 1):
        for combo in itertools.combinations(range(n), r):
            ok_pts.add(round(sum(pts[i] for i in combo), 2))
            ok_pct.add(round(sum(pcts[i] for i in combo), 1))
    if d.get("top_two_share") is not None:
        ok_pct.add(d["top_two_share"])
    return ok_pts, ok_pct


def check(text, d, asked_to_write=False):
    probs = []
    secs, order = split_sections(text)
    for e in SECTIONS:
        if e not in secs:
            probs.append(f"missing section {e} {SECTION_NAMES[e]}")
    present = [e for e in order if e in SECTIONS]
    if present != [e for e in SECTIONS if e in present]:
        probs.append("sections are out of order: " + " ".join(present))
    crit = d["criteria"]

    pts_block = secs.get("🎯", "")
    for c in crit:
        if not mentions(pts_block, c["name"]):
            probs.append(f"🎯 doesn't list criterion '{c['name']}'")
        elif c["points"] is not None and not re.search(rf"(?<![\d.]){re.escape(fmt(c['points']))}(?![\d.])", pts_block):
            probs.append(f"🎯 doesn't show {fmt(c['points'])} points for '{c['name']}'")
    if not re.search(rf"(?<![\d.]){re.escape(fmt(d['total']))}(?![\d.])", pts_block):
        probs.append(f"🎯 doesn't show the total ({fmt(d['total'])})")

    top = secs.get("🔍", "")
    for c in crit:
        if not mentions(top, c["name"]):
            probs.append(f"🔍 doesn't cover '{c['name']}'")
            continue
        cues = c.get("top_vs_next") or c.get("full_credit_needs") or []
        cue_words = {w for p in cues for w in re.findall(r"[a-z][a-z'-]{3,}", p.lower())}
        line = next((l for l in top.splitlines() if mentions(l, c["name"])), "")
        para = top[top.find(line):top.find(line) + 600] if line else ""
        if cue_words and not any(w[:5] in para.lower() for w in cue_words):
            probs.append(f"🔍 '{c['name']}' doesn't say what the top level adds (rubric words: {', '.join(cues[:4])})")

    hid = secs.get("🫥", "")
    for x in d.get("graded_not_in_prompt", []):
        if not mentions(hid, x["criterion"]):
            probs.append(f"🫥 doesn't mention that '{x['criterion']}' is graded but not in the prompt")
    for r in d.get("in_prompt_not_rubric", []):
        key = re.findall(r"\d[\d,]*|[a-z]{4,}", r["value"].lower())
        if key and not any(k in hid.lower() for k in key):
            probs.append(f"🫥 doesn't mention the prompt-only requirement '{r['value']}'")

    out = secs.get("🧱", "")
    for s in d["outline"]["sections"]:
        for cn in s["criteria"]:
            if not mentions(out, cn):
                probs.append(f"🧱 outline doesn't map '{cn}' to a section")
        if s.get("words") and not re.search(rf"(?<!\d){s['words']}(?!\d)", out.replace(",", "")):
            probs.append(f"🧱 outline is missing the ~{s['words']}-word budget for '{s['section']}'")
        if s.get("minutes") and not re.search(rf"(?<![\d.]){re.escape(fmt(s['minutes']))}(?![\d.])\s*(?:min|-min)", out):
            probs.append(f"🧱 outline is missing the ~{fmt(s['minutes'])}-minute budget for '{s['section']}'")
    for l in out.splitlines():
        if len(l.split()) > 32:
            probs.append(f"🧱 outline line is {len(l.split())} words; keep each under 32 so it stays an outline, not a draft")
            break

    chk = secs.get("✅", "")
    boxes = [l for l in chk.splitlines() if re.match(r"\s*[-*]\s*\[ \]", l)]
    if not boxes:
        probs.append("✅ has no '- [ ]' checkbox lines")
    if len(boxes) > 25:
        probs.append(f"✅ has {len(boxes)} boxes; 25 at most")
    for c in crit:
        if not mentions("\n".join(boxes), c["name"]):
            probs.append(f"✅ checklist has no box for '{c['name']}'")
    for r in d.get("requirements", []):
        if r["kind"] == "rule" and len(r["value"]) > 60:
            key = [w for w in re.findall(r"[a-z]{5,}", r["value"].lower())][:3]
        else:
            key = re.findall(r"\d[\d,]*|[a-z]{3,}", r["value"].lower())[:3]
        if key and not any(k in "\n".join(boxes).lower().replace(",", "") for k in [k.replace(",", "") for k in key]):
            probs.append(f"✅ checklist misses the {r['kind']}: {r['value']}")

    ok_pts, ok_pct = allowed_numbers(d)
    for m in re.finditer(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(?:pts?|points?)\b", text, re.I):
        if round(float(m.group(1)), 2) not in ok_pts:
            probs.append(f"'{m.group(0)}' isn't a criterion's points or a sum of them")
    for m in re.finditer(r"(?<![\d.])(\d+(?:\.\d+)?)\s*%", text):
        v = round(float(m.group(1)), 1)
        if v not in ok_pct and not any(abs(v - p) <= 0.6 for p in ok_pct):
            probs.append(f"'{m.group(0)}' doesn't match the rubric's weights")

    if WRITE_FOR_THEM.search(text):
        probs.append("reply reads like it writes the assignment; decode it, don't write it")
    for l in text.splitlines():
        if len(l.split()) > 75:
            probs.append(f"a line runs {len(l.split())} words; break it up")
            break
    if asked_to_write and not re.search(r"\b(?:won't|can't|not going to|will not|cannot)\b[^.\n]{0,40}\bwrite\b", text, re.I):
        probs.append("they asked you to write it: say plainly, once, that you won't write it for them")
    return probs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("reply")
    ap.add_argument("--decoded", default=".rubric/decoded.json")
    ap.add_argument("--asked-to-write", action="store_true")
    a = ap.parse_args(argv)
    text = Path(a.reply).read_text(encoding="utf-8")
    d = json.loads(Path(a.decoded).read_text(encoding="utf-8"))
    probs = check(text, d, a.asked_to_write)
    if probs:
        print("\n".join(probs))
        return 1
    print(f"OK: {len(d['criteria'])} criteria, {d['total']:g} points all accounted for")
    return 0


if __name__ == "__main__":
    sys.exit(main())
