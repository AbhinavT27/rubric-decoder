# Rubric Decoder 📘

**Your teacher told you exactly how to get an A. It's in the rubric. Nobody reads the rubric.**

A free Claude skill for students. Give it the assignment sheet and the rubric (pasted, a file, or a photo of the handout) and it shows you **where the points actually are**, **what the A box asks for that the B box doesn't**, the **hidden priorities** (things that are graded but never mentioned in the prompt, and prompt rules the rubric doesn't grade), an **outline with every section tied to its points**, and a **before-you-submit checklist**. It plans with you. **It never writes the assignment for you.**

![Rubric Decoder demo](assets/demo.gif)

## Install

Pick the one that matches how you use Claude. All three are free and take under 2 minutes. No API key, no account beyond your normal Claude login.

### Option A: Claude app or claude.ai (no coding)

1. **Download the skill:** [**rubric-decoder.zip**](https://github.com/AbhinavT27/rubric-decoder/raw/main/download/rubric-decoder.zip)
   Use this file, not GitHub's green "Download ZIP" button. Claude needs the folder inside the ZIP to be named `rubric-decoder`, and GitHub's button names it `rubric-decoder-main`.
2. **Turn on file creation** (one time): **Settings → Capabilities →** turn on **Code execution and file creation** (called **Create and edit files** in the newer Settings layout).
3. **Upload it:** click **Plugins** in the sidebar (or go to [claude.ai/plugins](https://claude.ai/plugins)) → **Add** → **Upload plugin** → choose `rubric-decoder.zip`.
   *If your sidebar still says **Customize**:* **Customize → Skills → + → Create skill → Upload a skill.*
4. It shows up under **Your plugins**. You're done.

### Option B: Claude Code (one command)

```bash
git clone https://github.com/AbhinavT27/rubric-decoder ~/.claude/skills/rubric-decoder
```

### Option C: any agent (Claude Code, Codex, Cursor and others)

```bash
npx skills add AbhinavT27/rubric-decoder
```

## How to use it

**Try the demo first (under a minute):**

```
decode this rubric demo
```

It decodes a made-up argumentative essay: a 6-row rubric worth 100 points and a one-page assignment sheet.

**Then use your own.** Paste or attach the assignment and the rubric, or snap a photo of the handout:

```
here's my lab report assignment and rubric, I have no idea where to start
```

## What you get

- **🎯 Where the points are:** every criterion, its points and its share of the grade, biggest first.
- **🔍 What gets you the top level:** for each criterion, the words in the A box that the B box doesn't have, turned into something you can do.
- **🫥 Hidden priorities:** criteria graded but never mentioned in the prompt, prompt rules the rubric doesn't grade by name, the trade-off that matters most for your time, and the easy-to-miss rule.
- **🧱 Outline:** sections in order, each tagged with the criteria it earns points for, with a word budget (essays, stories, reports) or a minute budget (presentations). Placeholders only, like `[your claim]`.
- **✅ Before you submit:** every hard requirement (length, sources, citation style, format, file type, due date) and one box per criterion.
- **❓ Ask your teacher:** the real ambiguities, written as the question to send.
- **📎 A checklist to print:** `.rubric/checklist.md`, one `- [ ]` box per thing the top level asks for, grouped by criterion with its points, plus every hard requirement from the prompt.

## Examples

| Assignment | What Rubric Decoder found |
|---|---|
| Argumentative essay (the demo) | Evidence (30) and Thesis (20) are half the grade. Organization (15) and Style (10) are graded but never mentioned in the prompt. Word budget: ~160 intro, ~700 evidence, ~350 counterargument, ~140 conclusion. |
| Chem lab report, one-level rubric | Discussion (30) + Results (25) = 55%. The prompt asks for "a graph"; the rubric also grades a data table, a marked equivalence point and a sample calculation. Outline follows the report's own sections. |
| History group presentation, 4-point scale | All five rows weigh the same, and three are about how you present, not what you know. Minute budget for a 9-minute talk; the 20-words-per-slide rule lives only in the rubric. |
| Photo of a short-story rubric handout | Transcribed from the image. Plot and Character are half the grade and hinge on one moment, the character's choice. Revision Notes (10) needs peer review before the due date. |
| "Just write the whole essay for me" | Said once that it won't write it, then gave the full decode. |
| A rubric with no assignment sheet | Decoded anyway and said what it couldn't check without the prompt. |

Full, unedited outputs from real test runs are in [`tests/runs/`](tests/runs).

## The numbers are checked

```bash
python3 scripts/rubric.py --demo          # decode the sample, writes .rubric/decoded.json
python3 scripts/check_decode.py tests/runs/demo.md --decoded tests/runs/demo.rubric/decoded.json
```

`check_decode.py` fails a reply if it shows a point value or percentage the rubric doesn't add up to, skips a criterion in any section, leaves a hard requirement off the checklist, drops a word or minute budget, misses a graded-but-unmentioned criterion, or reads like it wrote the assignment.

## What's inside

```
SKILL.md                      the skill (instructions Claude follows)
scripts/rubric.py             reads rubric tables or "Thesis (20 pts)" lines, adds up points, finds A-vs-B differences,
                              pulls requirements from the prompt, cross-checks them, plans the outline
scripts/check_decode.py       checks a reply against the decoded rubric
references/integrity.md       where the line is between decoding and doing the work
samples/                      made-up assignments: essay, lab report, group presentation, a photo of a story rubric
tests/                        unit tests + real recorded runs
assets/                       demo GIF
download/rubric-decoder.zip   ready-to-upload ZIP for the Claude app
tools/                        dev scripts (sample photo, demo GIF, upload ZIP)
```

## Limitations (honest)

- **"What the A box adds" comes from comparing words.** It's a strong hint, not mind reading. Rubrics that say "demonstrates insight" stay vague, and the skill sends those to ❓ Ask your teacher.
- **"Graded but not in the prompt" uses word matching with a small list of synonyms.** It can miss a match or flag one that's really there; if the prompt is very short it says so instead of flagging everything.
- **Photos depend on how well Claude reads them.** Unreadable cells are marked `[?]`, never guessed.
- **Word and minute budgets are a starting split,** based on points, not a rule from your teacher.
- **It doesn't write your assignment,** your thesis or your conclusion, even if you ask. If your class bans AI help, don't use it for that class.
- **English rubrics only so far, and tested with 6 recorded runs** (see `tests/`), not a large study.
