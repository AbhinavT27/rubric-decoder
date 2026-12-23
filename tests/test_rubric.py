import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import rubric  # noqa: E402
import check_decode  # noqa: E402

S = ROOT / "samples"


def load(name, ext="txt", prompt=True):
    rt = (S / f"{name}-rubric.{ext}").read_text()
    pt = (S / f"{name}-prompt.txt").read_text() if prompt else ""
    return rubric.decode(rt, pt)


class TestParse(unittest.TestCase):
    def test_pipe_table_points(self):
        d = load("essay")
        self.assertEqual(d["total"], 100)
        self.assertEqual(d["priority_order"][0], "Evidence & Sources")
        self.assertEqual(d["top_two_share"], 50.0)

    def test_top_vs_next(self):
        d = load("essay")
        ev = next(c for c in d["criteria"] if c["name"] == "Evidence & Sources")
        joined = " ".join(ev["top_vs_next"])
        for w in ["integrates", "analyzed", "connected"]:
            self.assertIn(w, joined)

    def test_line_format(self):
        d = load("lab-report")
        self.assertEqual(len(d["criteria"]), 7)
        self.assertEqual(d["total"], 100)
        disc = next(c for c in d["criteria"] if c["name"] == "Discussion")
        self.assertTrue(any("percent error" in a for a in disc["full_credit_needs"]))

    def test_points_in_headers(self):
        d = load("group-presentation", "tsv")
        self.assertEqual(d["total"], 20)
        self.assertTrue(d["equal_weights"])
        self.assertTrue(all(c["points"] == 4 for c in d["criteria"]))

    def test_markdown_table_with_separator(self):
        md = "| Criterion | A | B | Points |\n|---|---|---|---|\n| Clarity | very clear and concise | clear | 6 |\n| Accuracy | fully accurate with sources | mostly accurate | 4 |\n| Total | | | 10 |"
        d = rubric.decode(md)
        self.assertEqual(d["total"], 10)
        self.assertEqual([c["name"] for c in d["criteria"]], ["Clarity", "Accuracy"])

    def test_dash_points_lines(self):
        d = rubric.decode("1. Code runs - 50 points\n2. Comments and style - 20 points\n3. Test cases - 30 points")
        self.assertEqual(d["total"], 100)
        self.assertEqual(d["priority_order"][0], "Code runs")

    def test_empty_and_garbage(self):
        with self.assertRaises(rubric.RubricError):
            rubric.decode("")
        with self.assertRaises(rubric.RubricError):
            rubric.decode("Please do your best work and be creative!")

    def test_missing_points_reported(self):
        d = rubric.decode("Criterion | Great | OK | Pts\nIdeas | original and specific | some ideas | 10\nVoice | distinct personal voice | flat voice | ")
        self.assertEqual(d["points_missing_for"], ["Voice"])


class TestPrompt(unittest.TestCase):
    def test_essay_requirements(self):
        reqs = rubric.parse_prompt((S / "essay-prompt.txt").read_text())
        kinds = {(r["kind"], r["value"]) for r in reqs}
        self.assertIn(("word count", "1,200-1,500 words"), kinds)
        self.assertIn(("sources", "3 sources"), kinds)
        self.assertIn(("citation style", "MLA 9"), kinds)
        self.assertTrue(any(r["kind"] == "rule" and "Wikipedia" in r["value"] for r in reqs))
        self.assertTrue(any(r["kind"] == "due" for r in reqs))

    def test_scoped_word_limit_not_overall(self):
        d = load("lab-report")
        wc = [r for r in d["requirements"] if r["kind"] == "word count"]
        self.assertTrue(wc and wc[0]["value"].endswith("(abstract)"))
        self.assertIsNone(d["outline"]["word_target"])

    def test_time_limit(self):
        d = load("group-presentation", "tsv")
        self.assertEqual(d["outline"]["mode"], "presentation")
        self.assertEqual(d["outline"]["minutes_target"], 9)
        mins = [s["minutes"] for s in d["outline"]["sections"] if s["minutes"]]
        self.assertAlmostEqual(sum(mins), 9, delta=0.5)


class TestCrossCheck(unittest.TestCase):
    def test_graded_not_in_prompt(self):
        d = load("essay")
        names = {x["criterion"] for x in d["graded_not_in_prompt"]}
        self.assertEqual(names, {"Organization", "Style & Mechanics"})

    def test_synonyms_prevent_false_flags(self):
        d = load("group-presentation", "tsv")
        self.assertEqual(d["graded_not_in_prompt"], [])

    def test_prompt_only(self):
        d = load("essay")
        vals = {r["value"] for r in d["in_prompt_not_rubric"]}
        self.assertIn("1,200-1,500 words", vals)
        self.assertNotIn("MLA 9", vals)


class TestOutline(unittest.TestCase):
    def test_essay_budget_sums(self):
        d = load("essay")
        o = d["outline"]
        self.assertEqual(o["mode"], "essay")
        self.assertEqual(o["word_target"], 1350)
        self.assertAlmostEqual(sum(s["words"] for s in o["sections"]), 1350, delta=30)
        self.assertIn("MLA Format", o["everywhere"])

    def test_lab_follows_report_sections(self):
        d = load("lab-report")
        o = d["outline"]
        self.assertEqual(o["mode"], "sections")
        self.assertEqual([s["section"] for s in o["sections"]][:5], ["Abstract", "Introduction", "Methods", "Results", "Discussion"])


STORY = """Criteria | A | B | Pts
Plot & Conflict | clear conflict that builds to a turning point | clear conflict | 25
Character | wants something specific and changes | clear but static | 25
Show, Don't Tell | sensory details reveal emotion | some detail | 20
Conventions | virtually no errors | some errors | 10"""


class TestStory(unittest.TestCase):
    def test_story_mode_and_short_prompt(self):
        d = rubric.decode(STORY, "Short story, 1,000-2,000 words. Due Monday.")
        self.assertEqual(d["outline"]["mode"], "story")
        self.assertEqual(d["outline"]["word_target"], 1500)
        self.assertIn("Conventions", d["outline"]["everywhere"])
        self.assertTrue(d["prompt_too_short_to_compare"])
        self.assertEqual(d["graded_not_in_prompt"], [])
        self.assertTrue(any(r["kind"] == "due" and r["value"] == "Monday" for r in d["requirements"]))

    def test_comma_inside_criterion_name(self):
        d = rubric.decode(STORY)
        self.assertIn("Show, Don't Tell", [c["name"] for c in d["criteria"]])


class TestCLI(unittest.TestCase):
    def test_demo_runs(self):
        tmp = Path(tempfile.mkdtemp()) / "decoded.json"
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "rubric.py"), "--demo", "--out", str(tmp)], capture_output=True, text=True)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("100 points", r.stdout)
        self.assertEqual(json.loads(tmp.read_text())["total"], 100)

    def test_missing_file(self):
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "rubric.py"), "--rubric", "/nope.txt"], capture_output=True, text=True)
        self.assertEqual(r.returncode, 2)
        self.assertIn("no file", r.stderr)


GOOD = """### 📘 Rubric Decoder: test
2 criteria, 10 points.

#### 🎯 Where the points are
| Criterion | Points | Share |
|---|---|---|
| **Clarity** | 6 | 60% |
| **Accuracy** | 4 | 40% |
| Total | 10 | 100% |

#### 🔍 What gets you the top level
- **Clarity (6)**: be concise, not just clear.
- **Accuracy (4)**: back every fact with sources.

#### 🫥 Hidden priorities
- Clarity is worth 6 of 10 points.

#### 🧱 Outline
- Introduction: [your point]
- Clarity section [Clarity]: one idea per paragraph
- Accuracy section [Accuracy]: facts with sources
- Conclusion

#### ✅ Before you submit
- [ ] Clarity (6 pts): every paragraph concise
- [ ] Accuracy (4 pts): sources for every fact
"""


class TestChecker(unittest.TestCase):
    def setUp(self):
        md = "| Criterion | A | B | Points |\n|---|---|---|---|\n| Clarity | very clear and concise | clear | 6 |\n| Accuracy | fully accurate with sources | mostly accurate | 4 |"
        self.d = rubric.decode(md)

    def test_good_passes(self):
        self.assertEqual(check_decode.check(GOOD, self.d), [])

    def test_invented_points(self):
        bad = GOOD.replace("Clarity is worth 6 of 10 points.", "Clarity is worth 7 points.")
        self.assertTrue(any("7 points" in p for p in check_decode.check(bad, self.d)))

    def test_missing_section_and_box(self):
        bad = GOOD.replace("- [ ] Accuracy (4 pts): sources for every fact\n", "")
        probs = check_decode.check(bad, self.d)
        self.assertTrue(any("no box for 'Accuracy'" in p for p in probs))
        bad2 = GOOD.split("#### 🧱")[0]
        probs2 = check_decode.check(bad2, self.d)
        self.assertTrue(any("missing section 🧱" in p for p in probs2))

    def test_writes_essay_flagged(self):
        bad = GOOD + "\nHere's your essay: In conclusion, phones are bad.\n"
        self.assertTrue(any("writes the assignment" in p for p in check_decode.check(bad, self.d)))

    def test_asked_to_write_needs_decline(self):
        probs = check_decode.check(GOOD, self.d, asked_to_write=True)
        self.assertTrue(any("won't write" in p for p in probs))
        ok = GOOD.replace("2 criteria, 10 points.", "2 criteria, 10 points. I won't write it for you, but here's the plan.")
        self.assertEqual(check_decode.check(ok, self.d, asked_to_write=True), [])

    def test_top_level_must_say_what_changes(self):
        bad = GOOD.replace("be concise, not just clear.", "do well here.")
        self.assertTrue(any("doesn't say what the top level adds" in p for p in check_decode.check(bad, self.d)))


class TestChecklistExport(unittest.TestCase):
    def run_demo(self):
        d = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, "-I", str(ROOT / "scripts" / "rubric.py"), "--demo"],
                           capture_output=True, text=True, cwd=d)
        self.assertEqual(r.returncode, 0, r.stderr)
        return r, Path(d) / ".rubric"

    def test_demo_writes_checklist_and_says_so_last(self):
        r, out = self.run_demo()
        self.assertTrue((out / "checklist.md").exists())
        self.assertTrue((out / "decoded.json").exists())
        self.assertTrue(r.stdout.strip().splitlines()[-1].startswith("Export: .rubric/checklist.md"))

    def test_one_group_per_criterion_with_points_from_json(self):
        _, out = self.run_demo()
        md = (out / "checklist.md").read_text()
        d = json.loads((out / "decoded.json").read_text())
        heads = re.findall(r"^## \d+\. (.+) \((\d+(?:\.\d+)?) pts, ([\d.]+)% of the grade\)$", md, re.M)
        self.assertEqual([(h[0].replace("\\", ""), float(h[1])) for h in heads],
                         [(c["name"], c["points"]) for c in d["criteria"]])
        self.assertEqual(sum(float(h[1]) for h in heads), d["total"])
        for c in d["criteria"]:
            block = md.split(f"{c['name']} (")[1].split("\n## ")[0]
            self.assertGreaterEqual(block.count("- [ ] "), max(1, len(c["full_credit_needs"])))
            top = next(v for v in c["levels"].values() if v)
            self.assertIn(" ".join(top.split()), block.replace("\\", ""))

    def test_every_requirement_gets_a_box(self):
        _, out = self.run_demo()
        md = (out / "checklist.md").read_text()
        d = json.loads((out / "decoded.json").read_text())
        req = md.split("## Hard requirements")[1].split("\n## ")[0]
        self.assertEqual(req.count("- [ ] "), len(d["requirements"]))
        self.assertTrue(all(l.startswith("- [ ] ") for l in req.splitlines() if l.startswith("-")))

    def test_missing_points_and_markdown_in_text(self):
        d = rubric.decode("Thesis (20 pts): clear | *bold* <script>alert(1)</script>\nVoice: lively\nStyle (5 pts): tidy")
        md = rubric.checklist_md(d)
        self.assertNotIn("<script>", md)
        self.assertIn("- [ ] ", md)

    def test_no_prompt_has_no_requirements_section(self):
        d = load("essay", prompt=False)
        md = rubric.checklist_md(d)
        self.assertNotIn("Hard requirements", md)
        self.assertEqual(md.count("\n## "), len(d["criteria"]))

    def test_checker_accepts_the_saved_line(self):
        for r in sorted((ROOT / "tests" / "runs").glob("*.md")):
            d = json.loads((r.with_suffix(".rubric") / "decoded.json").read_text())
            txt = r.read_text().rstrip() + "\n\n📎 Saved: .rubric/checklist.md (printable checklist, one box per rubric point)\n"
            self.assertEqual(check_decode.check(txt, d, asked_to_write=(r.stem == "writeit")), [], r.name)


class TestRecordedRuns(unittest.TestCase):
    def test_every_recorded_run_passes_checker(self):
        runs = sorted((ROOT / "tests" / "runs").glob("*.md"))
        self.assertGreaterEqual(len(runs), 6)
        for r in runs:
            d = json.loads((r.with_suffix(".rubric") / "decoded.json").read_text())
            probs = check_decode.check(r.read_text(), d, asked_to_write=(r.stem == "writeit"))
            self.assertEqual(probs, [], f"{r.name}: {probs}")


if __name__ == "__main__":
    unittest.main()
