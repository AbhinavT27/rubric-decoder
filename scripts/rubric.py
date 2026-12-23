#!/usr/bin/env python3
"""Decode an assignment: where the points are, what separates the top level from the next, and every hard requirement.

Usage:
  python3 scripts/rubric.py --rubric rubric.txt [--prompt prompt.txt]     # writes .rubric/decoded.json, prints a digest
  python3 scripts/rubric.py --demo

Every run also writes checklist.md next to decoded.json (.rubric/checklist.md by default): a printable
Markdown checklist with "- [ ]" boxes, the hard requirements first, then one group per rubric criterion
(in the rubric's own order) with its points and what full credit needs.

Rubric formats it reads:
  * a table (pipes, tabs or 2+ spaces) with a criteria column, level columns and a points column,
    or points in the level headers like "Exemplary (20)"
  * lines like "Thesis (20 pts): clear, arguable claim" or "Thesis - 20 points"
The prompt is read for hard requirements: word or page counts, number of sources, citation style,
formatting, required parts (counterargument, works cited, abstract...), file type and due date.
"""
import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LEVEL_WORDS = re.compile(r"exemplary|excellent|exceeds|advanced|distinguished|proficient|meets|accomplished|good|satisfactory|"
                         r"developing|approaching|emerging|needs improvement|fair|beginning|novice|unsatisfactory|poor|missing|"
                         r"^[a-f][+-]?$|^\d$|^level \d", re.I)
STOP = set("""a an the and or of to in on for with by is are be as at that this it its from into each every all any some not no
which their they there than then also more most very well clearly mostly some may might but if so such these those own uses use
using used is was were has have had does do done""".split())
NUMWORD = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10}


class RubricError(ValueError):
    pass


def split_table(lines):
    if sum(l.count("|") >= 2 for l in lines) >= len(lines) * 0.6:
        return [[c.strip() for c in l.strip().strip("|").split("|")] for l in lines if not re.match(r"^\s*\|?\s*:?-{2,}", l)]
    if sum("\t" in l for l in lines) >= len(lines) * 0.6:
        return [[c.strip() for c in l.split("\t")] for l in lines]
    if sum(bool(re.search(r"\S\s{2,}\S", l)) for l in lines) >= len(lines) * 0.6:
        return [re.split(r"\s{2,}", l.strip()) for l in lines]
    return None


def num(s):
    m = re.search(r"(\d+(?:\.\d+)?)", s or "")
    return float(m.group(1)) if m else None


def parse_rubric(text):
    lines = [l.rstrip() for l in text.replace("\r\n", "\n").split("\n") if l.strip()]
    if not lines:
        raise RubricError("the rubric is empty")
    rows = split_table(lines)
    criteria = []
    if rows and len(rows) >= 2 and len(rows[0]) >= 3:
        head = rows[0]
        pts_col = next((j for j, h in enumerate(head) if re.search(r"^(pts|points|score|total|weight|max)\b", h.strip(), re.I)), None)
        level_cols = [j for j, h in enumerate(head) if j not in (0, pts_col) and h.strip()]
        for r in rows[1:]:
            r = r + [""] * (len(head) - len(r))
            name = r[0].strip()
            if not name or re.match(r"^total", name, re.I):
                continue
            pts = num(r[pts_col]) if pts_col is not None else None
            levels = {}
            for j in level_cols:
                levels[re.sub(r"\s*\(.*?\)\s*", "", head[j]).strip()] = r[j].strip()
            if pts is None:  # points in level headers, e.g. "Exemplary (20)": the top one is the max
                hp = [num(head[j]) for j in level_cols if re.search(r"\d", head[j])]
                pts = max(hp) if hp else None
            criteria.append({"name": name, "points": pts, "levels": levels})
    else:
        line_rx = re.compile(r"^\s*(?:[-*•]|\d+[.)])?\s*(.+?)\s*(?:[-–:(]\s*)(\d+(?:\.\d+)?)\s*(?:pts?|points?|%)\)?\s*[:.\-–]?\s*(.*)$", re.I)
        for l in lines:
            m = line_rx.match(l)
            if m:
                criteria.append({"name": m.group(1).strip(" -:"), "points": float(m.group(2)), "levels": {"Full credit": m.group(3).strip()} if m.group(3).strip() else {}})
            elif criteria and l.startswith((" ", "\t")):
                criteria[-1]["levels"].setdefault("Full credit", "")
                criteria[-1]["levels"]["Full credit"] = (criteria[-1]["levels"]["Full credit"] + " " + l.strip()).strip()
    if not criteria:
        raise RubricError("couldn't find criteria with points. Paste the rubric as a table, or as lines like 'Thesis (20 pts): ...'")
    missing = [c["name"] for c in criteria if c["points"] is None]
    total = sum(c["points"] or 0 for c in criteria)
    for c in criteria:
        c["percent"] = round(100 * (c["points"] or 0) / total, 1) if total else None
        lv = [v for v in c["levels"].values() if v]
        c["top_vs_next"] = diff_phrases(lv[0], lv[1]) if len(lv) >= 2 else []
        c["full_credit_needs"] = atoms(lv[0]) if lv else []
        c["keywords"] = keywords(" ".join([c["name"]] + lv[:1]))
    order = sorted(criteria, key=lambda c: -(c["points"] or 0))
    pts_set = {c["points"] for c in criteria if c["points"] is not None}
    return {"criteria": criteria, "total": total, "points_missing_for": missing, "equal_weights": len(pts_set) == 1 and len(criteria) > 1,
            "priority_order": [c["name"] for c in order],
            "top_two_share": round(100 * sum((c["points"] or 0) for c in order[:2]) / total, 1) if total else None}


def atoms(desc):
    """Split a top-level descriptor into the separate things it asks for."""
    parts = re.split(r";|,\s*(?:and\s+)?|\s+and\s+(?=[a-z]+s?\b(?:\s|$))|\.\s+", desc.strip().rstrip("."))
    out = [p.strip() for p in parts if len(p.strip()) > 2]
    return out[:10]


def words(s):
    return [w for w in re.findall(r"[a-z][a-z'-]+", s.lower())]


def keywords(s):
    return sorted({w for w in words(s) if w not in STOP and len(w) > 3})


def diff_phrases(top, nxt):
    """Words and short phrases in the top level that the next level doesn't have: what the extra points are for."""
    tw, nw = words(top), set(words(nxt))
    out, cur = [], []
    for w in tw:
        if w not in nw and w not in STOP:
            cur.append(w)
        else:
            if cur:
                out.append(" ".join(cur)); cur = []
    if cur:
        out.append(" ".join(cur))
    seen, res = set(), []
    for p in out:
        if p not in seen and len(p) > 3:
            seen.add(p); res.append(p)
    return res[:8]


def parse_prompt(text):
    t = text.replace("\r\n", "\n")
    reqs = []

    def add(kind, value, src):
        reqs.append({"kind": kind, "value": value, "text": src.strip()})

    def scope_of(m):
        before = t[max(0, m.start() - 40):m.start()].lower()
        hit = re.findall(r"\b(abstract|summary|reflection|introduction|conclusion|caption|bio|title)\b", before)
        return hit[-1] if hit else None

    for m in re.finditer(r"(\d[\d,]*)\s*(?:-|–|to)\s*(\d[\d,]*)\s*words", t, re.I):
        sc = scope_of(m)
        add("word count", f"{m.group(1)}-{m.group(2)} words" + (f" ({sc})" if sc else ""), m.group(0))
    for m in re.finditer(r"(?:at least|minimum of|no fewer than|max(?:imum)?(?: of)?|no more than|under|up to)?\s*(\d[\d,]*)\s*words(?:\s*(?:max(?:imum)?|min(?:imum)?))?", t, re.I):
        if not any(m.group(1) in r["value"] for r in reqs if r["kind"] == "word count"):
            sc = scope_of(m)
            add("word count", m.group(0).strip() + (f" ({sc})" if sc else ""), m.group(0))
    for m in re.finditer(r"(\d+)\s*(?:-|–|to)\s*(\d+)[- ]minutes?|\b(\d+)[- ]minutes?\b", t, re.I):
        add("time limit", m.group(0).strip(), m.group(0))
    for m in re.finditer(r"(\d+)\s*(?:-|–|to)?\s*(\d+)?\s*pages?", t, re.I):
        add("page count", m.group(0).strip(), m.group(0))
    for m in re.finditer(r"(?:at least|minimum of|a minimum of|no fewer than)?\s*(\d+|one|two|three|four|five|six|seven|eight|nine|ten)\s+(?:\w+\s){0,2}(sources|references|citations|articles|studies)", t, re.I):
        n = m.group(1).lower()
        add("sources", f"{NUMWORD.get(n, n)} {m.group(0).split()[-1]}", m.group(0))
    for style in ["MLA", "APA", "Chicago", "IEEE", "Harvard", "ACS", "AMA"]:
        m = re.search(rf"\b{style}\b(?:\s*\d+(?:th)?)?", t)
        if m:
            add("citation style", m.group(0), m.group(0))
    for m in re.finditer(r"double[- ]spaced|single[- ]spaced|\b1[0-2]\s*-?\s*(?:pt|point)\b[^,\n.]*|times new roman|1[- ]inch margins", t, re.I):
        add("formatting", m.group(0), m.group(0))
    for part in ["counterargument", "counter-argument", "opposing view", "works cited", "bibliography", "reference list", "abstract",
                 "thesis", "conclusion", "introduction", "figures?", "graphs?", "tables?", "appendix", "reflection", "title page",
                 "hypothesis", "methods", "results", "discussion", "data", "code", "screenshots?", "peer review", "outline", "annotated"]:
        m = re.search(rf"\b({part})\b", t, re.I)
        if m:
            sent = re.search(rf"[^.\n]*\b{part}\b[^.\n]*", t, re.I).group(0)
            if re.search(r"must|should|include|required|address|use|submit|need|attach|provide|respond", sent, re.I):
                add("required part", m.group(1).lower(), sent)
    m = re.search(r"[^.\n]*\b(?:submit|upload|turn in)\b[^\n]*?(?:\.docx|\bpdf\b|\.pptx|\.ipynb|\.py\b|\.zip|google doc)[^\n]*", t, re.I)
    if m:
        add("file type", re.sub(r"^[-*•\s]+", "", m.group(0)).strip().rstrip("."), m.group(0))
    m = re.search(r"\bdue\b:?\s*([^\n]*?)(?:\.\s|\.$|\n|$)", t, re.I)
    if m and m.group(1).strip():
        add("due", m.group(1).strip(" :."), m.group(0))
    for m in re.finditer(r"[^.\n]*\b(don'?t|do not|doesn'?t count|never|must not|not allowed|cannot|can'?t|won'?t be accepted|late (?:work|submissions?))\b[^.\n]*", t, re.I):
        add("rule", m.group(0).strip(), m.group(0))
    # dedupe
    seen, out = set(), []
    for r in reqs:
        k = (r["kind"], r["value"].lower())
        if k not in seen:
            seen.add(k); out.append(r)
    return out


POLISH = re.compile(r"style|mechanic|grammar|spelling|format|mla|apa|chicago|citation|reference|convention|neatness|proofread|writing quality|quality of writing|clarity", re.I)
SECTION_ORDER = ["title", "abstract", "summary", "introduction", "background", "hypothesis", "method", "procedure", "materials", "result",
                 "data", "analysis", "discussion", "conclusion", "reflection", "reference", "appendix"]
STRUCT = re.compile(r"organi[sz]ation|structure|flow|coherence", re.I)
THESIS = re.compile(r"thesis|claim|position|purpose|introduction|hypothesis|research question", re.I)


SYNONYMS = {"teamwork": ["group", "team", "member", "collaborat", "partner"], "collaboration": ["group", "team", "member", "partner"],
            "delivery": ["present", "presentation", "speak", "talk"], "visual": ["slide", "image", "poster", "graph", "chart", "figure"],
            "evidence": ["source", "cite", "citation", "research", "data"], "organization": ["structure", "paragraph", "outline"],
            "style": ["writing", "tone", "voice"], "mechanic": ["grammar", "spelling", "proofread"], "thesis": ["position", "claim", "argue", "argument"],
            "analysis": ["analyze", "analyse", "explain", "interpret"], "q&a": ["question"], "qa": ["question"], "question": ["q&a"], "revision": ["revise", "peer review", "draft"]}
GENERIC = {"content", "quality", "overall", "effort", "completion", "completeness", "understanding", "ideas", "development", "writing", "accuracy"}


def cross_check(rub, reqs, prompt_text):
    crit_text = " ".join(c["name"] + " " + " ".join(c["levels"].values()) for c in rub["criteria"]).lower()
    prompt_only = []
    for r in reqs:
        if r["kind"] in ("due", "file type", "rule", "time limit"):
            continue
        key = {"word count": "word", "page count": "page", "sources": "source",
               "formatting": r["value"].split()[0].lower()}.get(r["kind"], r["value"].lower().split()[0])
        key = key.rstrip("s")
        if key and key not in crit_text:
            prompt_only.append(r)
    unmentioned = []
    if prompt_text:
        pw = {w.rstrip("s") for w in words(prompt_text)}
        for c in rub["criteria"]:
            raw = c["name"].lower()
            name_words = [w.rstrip("s") for w in words(raw) if w not in STOP and len(w) > 1]
            if "q&a" in raw:
                name_words.append("q&a")
            if not name_words or all(w in GENERIC for w in name_words):
                continue
            cands = set(name_words)
            for w in name_words:
                cands.update(SYNONYMS.get(w, []))
            pl = prompt_text.lower()
            if not any(cw in pw or cw in pl for cw in cands):
                unmentioned.append({"criterion": c["name"], "points": c["points"]})
    if len(unmentioned) > len(rub["criteria"]) / 2:
        return prompt_only, None  # the prompt is too short to compare against; don't flag everything
    return prompt_only, unmentioned


def word_target(reqs):
    for r in reqs:
        if r["kind"] == "word count" and not r["value"].endswith(")"):
            ns = [int(x.replace(",", "")) for x in re.findall(r"\d[\d,]*", r["value"])]
            if len(ns) == 2:
                return (ns[0] + ns[1]) // 2
            if ns:
                return ns[0]
    return None


PRES_CRIT = re.compile(r"delivery|visual|slide|eye contact|teamwork|collaborat|q ?& ?a|questions|poise|voice|pacing|time", re.I)


def minutes_target(reqs):
    for r in reqs:
        if r["kind"] == "time limit":
            ns = [int(x) for x in re.findall(r"\d+", r["value"])]
            return (ns[0] + ns[-1]) / 2 if ns else None
    return None


def presentation_plan(rub, reqs):
    cs = rub["criteria"]
    cross = [c for c in cs if PRES_CRIT.search(c["name"]) and not re.search(r"q ?& ?a|questions", c["name"], re.I)]
    qa = [c for c in cs if re.search(r"q ?& ?a|questions", c["name"], re.I)]
    content = [c for c in cs if c not in cross and c not in qa]
    mins = minutes_target(reqs)
    secs = [{"section": "Opening hook and roadmap", "criteria": [], "share": 0.12},
            {"section": "Main points", "criteria": [c["name"] for c in content], "share": 0.76},
            {"section": "Wrap-up and sources slide", "criteria": [], "share": 0.12}]
    for s_ in secs:
        s_["minutes"] = round(mins * s_["share"] * 2) / 2 if mins else None
        s_["words"] = None
    if qa:
        secs.append({"section": "Q&A prep (after the talk)", "criteria": [c["name"] for c in qa], "share": 0, "minutes": None, "words": None})
    return {"mode": "presentation", "sections": secs, "everywhere": [c["name"] for c in cross], "word_target": None, "minutes_target": mins}


STORY_CRIT = re.compile(r"plot|conflict|character|setting|narrative|story", re.I)


def story_plan(rub, reqs):
    cs = rub["criteria"]
    plot = [c["name"] for c in cs if re.search(r"plot|conflict|narrative|story", c["name"], re.I)]
    char = [c["name"] for c in cs if re.search(r"character", c["name"], re.I)]
    sett = [c["name"] for c in cs if re.search(r"setting", c["name"], re.I)]
    used = set(plot + char + sett)
    target = word_target(reqs)
    secs = [{"section": "Opening: who wants what, and where", "criteria": char + sett, "share": 0.15},
            {"section": "Rising conflict", "criteria": plot, "share": 0.45},
            {"section": "Turning point: the character's choice", "criteria": plot + char, "share": 0.25},
            {"section": "Resolution that follows from the choice", "criteria": plot, "share": 0.15}]
    for s_ in secs:
        s_["words"] = int(round(target * s_["share"] / 10.0) * 10) if target else None
    return {"mode": "story", "sections": secs, "everywhere": [c["name"] for c in cs if c["name"] not in used], "word_target": target}


def outline_plan(rub, reqs, prompt_text=""):
    """Sections in order, each tied to the criteria it earns points for, with a word budget when a length is given."""
    cs = rub["criteria"]
    if re.search(r"\b(short story|narrative|story)\b", prompt_text, re.I) or sum(bool(STORY_CRIT.search(c["name"])) for c in cs) >= 2:
        return story_plan(rub, reqs)
    if re.search(r"\b(presentation|present|slides?|speech|pitch)\b", prompt_text, re.I) or sum(bool(PRES_CRIT.search(c["name"])) for c in cs) >= 2:
        return presentation_plan(rub, reqs)
    thesis = [c for c in cs if THESIS.search(c["name"])]
    polish = [c for c in cs if POLISH.search(c["name"]) and c not in thesis]
    struct = [c for c in cs if STRUCT.search(c["name"]) and c not in thesis and c not in polish]
    body = [c for c in cs if c not in thesis and c not in polish and c not in struct]
    target = word_target(reqs)
    sec_like = [c for c in cs if any(re.search(rf"\b{k}", c["name"], re.I) for k in SECTION_ORDER)]
    if len(sec_like) >= 3:  # the rubric is already organized by report sections: follow it
        def rank(c):
            return min((i for i, k in enumerate(SECTION_ORDER) if re.search(rf"\b{k}", c["name"], re.I)), default=99)
        secs_c = sorted([c for c in cs if c not in polish or c in sec_like], key=rank)
        tp = sum(c["points"] or 0 for c in secs_c) or 1
        secs = [{"section": c["name"], "criteria": [c["name"]], "share": round((c["points"] or 0) / tp, 3)} for c in secs_c]
        for s_ in secs:
            s_["words"] = int(round(target * s_["share"] / 10.0) * 10) if target else None
        rest = [c["name"] for c in cs if c not in secs_c]
        return {"mode": "sections", "sections": secs, "everywhere": rest, "word_target": target}
    secs = [{"section": "Introduction", "criteria": [c["name"] for c in thesis], "share": 0.12}]
    bp = sum(c["points"] or 0 for c in body) or 1
    for c in body:
        secs.append({"section": c["name"], "criteria": [c["name"]], "share": round(0.78 * (c["points"] or 0) / bp, 3)})
    if not body:
        secs.append({"section": "Body", "criteria": [], "share": 0.78})
    secs.append({"section": "Conclusion", "criteria": [], "share": 0.10})
    for s_ in secs:
        s_["words"] = int(round(target * s_["share"] / 10.0) * 10) if target else None
    return {"mode": "essay", "sections": secs, "everywhere": [c["name"] for c in struct + polish], "word_target": target}


def decode(rubric_text, prompt_text=""):
    rub = parse_rubric(rubric_text)
    reqs = parse_prompt(prompt_text) if prompt_text else []
    p_only, unmentioned = cross_check(rub, reqs, prompt_text)
    return dict(rub, requirements=reqs, in_prompt_not_rubric=p_only, graded_not_in_prompt=unmentioned or [],
                prompt_too_short_to_compare=bool(prompt_text) and unmentioned is None,
                outline=outline_plan(rub, reqs, prompt_text))


def digest(d):
    L = [f"{len(d['criteria'])} criteria, {d['total']:g} points. " + ("Every criterion weighs the same." if d["equal_weights"] else f"Top two hold {d['top_two_share']}% of the grade.")]
    for c in sorted(d["criteria"], key=lambda c: -(c["points"] or 0)):
        L.append(f"  {c['name']}: {c['points']:g} pts ({c['percent']}%)" + (f"  | top vs next: {', '.join(c['top_vs_next'])}" if c["top_vs_next"] else f"  | full credit needs: {' / '.join(c['full_credit_needs'])}"))
    if d["requirements"]:
        L.append("Hard requirements:")
        L += [f"  - {r['kind']}: {r['value']}" for r in d["requirements"]]
    if d["in_prompt_not_rubric"]:
        L.append("In the prompt but not graded by name in the rubric: " + "; ".join(f"{r['kind']} ({r['value']})" for r in d["in_prompt_not_rubric"]))
    if d.get("prompt_too_short_to_compare"):
        L.append("The prompt is too short to say which criteria it leaves out.")
    if d["graded_not_in_prompt"]:
        pts = sum(x["points"] or 0 for x in d["graded_not_in_prompt"])
        L.append(f"Graded but never mentioned in the prompt ({pts:g} pts): " + ", ".join(f"{x['criterion']} ({x['points']:g})" for x in d["graded_not_in_prompt"]))
    o = d["outline"]
    L.append("Outline plan" + (f" (~{o['word_target']} words)" if o["word_target"] else "") + ":")
    for s_ in o["sections"]:
        L.append(f"  {s_['section']}" + (f" ~{s_['words']} words" if s_.get("words") else "") + (f" ~{s_['minutes']:g} min" if s_.get("minutes") else "") + (f" -> {', '.join(s_['criteria'])}" if s_["criteria"] else ""))
    if o["everywhere"]:
        L.append("  Everywhere: " + ", ".join(o["everywhere"]))
    if d["points_missing_for"]:
        L.append("No points found for: " + ", ".join(d["points_missing_for"]))
    return "\n".join(L)


def _md(s):
    """One line of plain text, safe inside a Markdown list item or heading."""
    s = " ".join(str(s).split())
    return re.sub(r"([\\`*_\[\]<>|])", r"\\\1", s)


def checklist_md(d, title="Rubric checklist"):
    """Printable point-by-point checklist built only from the decoded JSON."""
    pts = lambda x: "points not found" if x is None else f"{x:g} pts"
    L = [f"# {_md(title)}", "",
         f"{len(d['criteria'])} criteria, {d['total']:g} points. Tick each box before you submit.", ""]
    if d.get("requirements"):
        L += ["## Hard requirements (from the prompt)", ""]
        L += [f"- [ ] **{_md(r['kind'].capitalize())}:** {_md(r['value'])}" for r in d["requirements"]]
        L.append("")
    for i, c in enumerate(d["criteria"], 1):
        share = f", {c['percent']:g}% of the grade" if c.get("percent") is not None else ""
        L.append(f"## {i}. {_md(c['name'])} ({pts(c['points'])}{share})")
        L.append("")
        levels = [(k, v) for k, v in c["levels"].items() if v]
        if levels:
            L.append(f"Full credit ({_md(levels[0][0])}): {_md(levels[0][1])}")
            L.append("")
        needs = c.get("full_credit_needs") or []
        if needs:
            L += [f"- [ ] {_md(n[0].upper() + n[1:])}" for n in needs]
        else:
            L.append(f"- [ ] Meets the top level for {_md(c['name'])}")
        if c.get("top_vs_next") and len(levels) >= 2:
            L.append(f"- [ ] Has what the next level ({_md(levels[1][0])}) lacks: {_md(', '.join(c['top_vs_next']))}")
        L.append("")
    if d.get("points_missing_for"):
        L += ["## Ask your teacher", "", "- [ ] No points listed for: " + _md(", ".join(d["points_missing_for"])), ""]
    L.append("Made with Rubric Decoder from your rubric's own words. Your teacher's rubric is the final word.")
    return "\n".join(L) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--rubric")
    ap.add_argument("--prompt")
    ap.add_argument("--out", default=".rubric/decoded.json")
    ap.add_argument("--demo", action="store_true")
    a = ap.parse_args(argv)
    if a.demo or not a.rubric:
        a.rubric, a.prompt = str(ROOT / "samples" / "essay-rubric.txt"), str(ROOT / "samples" / "essay-prompt.txt")
    try:
        rt = Path(a.rubric).read_text(encoding="utf-8")
        pt = Path(a.prompt).read_text(encoding="utf-8") if a.prompt else ""
        d = decode(rt, pt)
    except FileNotFoundError as e:
        print(f"error: no file at {e.filename}", file=sys.stderr); return 2
    except RubricError as e:
        print(f"error: {e}", file=sys.stderr); return 2
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    check = out.parent / "checklist.md"
    check.write_text(checklist_md(d), encoding="utf-8")
    print(digest(d))
    print(f"Saved {out}")
    print(f"Export: {check} (printable point-by-point checklist)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
