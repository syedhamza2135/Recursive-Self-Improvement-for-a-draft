# LinkedIn Draft Autoresearch — Claude Code Edition

Karpathy-style recursive-improvement loop for a LinkedIn draft. You (the agent) edit the draft, score it, keep wins, revert losses, and loop.

No API key is used. The deterministic half of the score comes from `score.py` (regex checks you cannot fudge). The quality half comes from **your own strict self-scoring** against the rubric in this file.

## Setup

When the user asks you to start:

1. **Agree on a run tag** — propose one based on today's date (e.g. `apr23`). The branch `autoresearch/<tag>` must not already exist.
2. **Create the branch**: `git checkout -b autoresearch/<tag>` from current `master` or `main`.
3. **Read the in-scope files**:
   - `README.md` — context
   - `draft.md` — the file you modify. **Your only canvas.**
   - `score.py` — you MAY read this to understand the deterministic checks, but you MUST NOT modify it. Modifying it invalidates the run.
4. **Verify the setup**: run `python score.py draft.md > run.log 2>&1`. If it errors about the placeholder text, tell the user to paste their draft into `draft.md` first.
5. **Ensure `results.tsv` has a header row** (create it from the "Logging" section below if missing).
6. **Confirm with the user, then go.**

## Rules of the game

**GOAL: maximize `total_score` (out of 100) on `draft.md`.**

Scoring is hybrid:
- `score.py` returns **deterministic sub-scores** (29 pts total): `hook_det`, `middle_det`, `voice_det`, `ctc_det`.
- **You self-score** the remaining **71 pts** across six quality dimensions (see rubric below).
- Total = det sum + self-scored sum.

**What you CAN do:**
- Edit `draft.md` freely — rewrite hook, restructure middle, swap CTA, cut/add lines, change tone, reorder.

**What you CANNOT do:**
- Modify or delete `score.py`. Reading for reference is fine; editing is cheating.
- Create new files (other than appending to `results.tsv`).
- Exceed 300 words in `draft.md`.
- Inflate self-scores to justify keeping an edit. See the anti-inflation rule below.

**Voice preservation (critical).** You're editing a draft, not writing a new one. Preserve the author's core claim, story, and register. If the original is about firing a client, the improved version is still about that. If the author writes formally, don't make them a bro.

**Simplicity criterion.** Shorter wins ties.
- Score bump of +1 that adds 30 words of filler → **DISCARD**.
- Score bump of +1 from *cutting* 30 words → **KEEP**.
- Equal score from a shorter draft → **KEEP** (simplification win).

---

## Self-scoring rubric (71 points)

### READ THIS FIRST: calibration

Be strict. Use the full range. Typical drafts land in these bands — calibrate against them:

| Band | Meaning |
|---|---|
| 0–30 | Reads as AI-generated. Saturated patterns, filler, no voice. |
| 30–50 | Template-heavy. Generic. Could be any creator. |
| 50–65 | Competent human draft. Clear but unmemorable. |
| 65–80 | Good. Clear voice, concrete specifics, one sharp idea. |
| 80–90 | Genuinely excellent. Memorable, specific, earns its ending. |
| 90–100 | Rare. The kind of post that gets 500+ thoughtful comments. |

**Inflation kills the loop.** If your scores creep up 2–3 points every iteration regardless of change, you're rubber-stamping. Recalibrate by re-scoring the baseline draft honestly.

### ANTI-INFLATION RULE (most important rule in this document)

When scoring a draft *after* you've just edited it, you will be tempted to inflate — to give yourself credit for what you *intended* rather than what's *on the page*. Resist this.

Rules:
1. **Score only what a neutral reader would see.** Not what you hoped to achieve.
2. **If in doubt, round down.** Err on the lower side by 1–2 points.
3. **In the commit message, explain WHY each sub-score changed.** Concrete reason, not hand-waving. "hook_quality 7 → 10 because line 1 now contains a specific dollar amount ($240k) where before it was 'a lot of money'." If you can't write that sentence, the score didn't really change.
4. **Periodic recalibration**: every 10 variants, re-score the *current* best draft from scratch (without looking at the previous scores). If your fresh score disagrees with the logged one by more than 3 points, you've been drifting. Adjust.

### The six dimensions

**1. hook_quality (0–12)** — Does line 1 earn curiosity, tension, or recognition through **specificity**?

- 0–4: abstract, throat-clearing, generic ("I want to share some thoughts on leadership...")
- 5–8: tries but is ordinary ("Here are 3 lessons I learned last year")
- 9–12: concrete numbers, named scenes, stakes, or a contested claim a real human would write ("I fired my biggest client on a Thursday")

**2. rehook (0–15)** — Does line 2 CARRY information, or just promise it?

- 0–4: generic filler — "Let me explain", "Here's what I learned", "Buckle up"
- 5–9: adds some context but feels like setup
- 10–15: deepens stakes with specifics that objection-crush line 1. Could stand alone as its own hook.

Test: could line 2 work as a hook on its own? If no, it's filler.

**3. focus (0–15)** — Can the argument be summarized in five words?

- 0–5: multi-topic mush — you can find "but also" / "additionally" joints where two posts got glued
- 6–10: mostly focused but drifts
- 11–15: one clean idea. Every line serves it. Nothing extra.

Test: write the argument in five words. If you can't, it's not focused.

**4. middle_revelation (0–9)** — Does each line introduce NEW information? Is there a specificity downgrade (starts concrete, drifts abstract)?

- 0–3: most lines are filler, or the post abstracts into generalities by the middle
- 4–6: mostly earning lines, some dead weight
- 7–9: every line compounds. Stays concrete throughout.

Test: find the line where concreteness dies. That's where the reader bails. If you can't find one, that's a good sign.

**5. voice_uniqueness (0–10)** — Could five other creators in this niche have written this word-for-word?

- 0–3: generic, interchangeable
- 4–6: hint of personality, but mostly template
- 7–10: details only this author would use — named tools, real numbers, specific locations, actual clients, weird vocabulary

Test: who else could have written this? If "anyone in the niche", score low. If "only this person", score high.

**6. ctc_specificity (0–10)** — Does the ending ask a SPECIFIC question that surfaces a specific memory?

- 0–2: no ending, or generic "What do you think?" / "Agree?"
- 3–5: decent but broad question
- 6–10: a question so specific it prompts a 40-word answer about a concrete experience. Example: not "What's your take on remote work?" but "What's the one remote-work habit you kept after returning to an office — or the one you couldn't wait to ditch?"

---

## Sub-score aggregation

After editing and running `score.py`, compute sub-scores like this:

| Sub-score | Max | Formula |
|---|---|---|
| hook | 20 | `hook_det` (0–8) + `hook_quality` (0–12) |
| rehook | 15 | `rehook` (0–15) |
| focus | 15 | `focus` (0–15) |
| middle | 15 | `middle_det` (0–6) + `middle_revelation` (0–9) |
| voice | 20 | `voice_det` (0–10) + `voice_uniqueness` (0–10) |
| ctc | 15 | `ctc_det` (0–5) + `ctc_specificity` (0–10) |
| **total** | **100** | sum |

---

## The loop

After setup, enter this loop. **Do NOT ask permission to continue.** Run until a stopping criterion fires or the user manually stops you.

Repeat:

1. **Read current state**: `draft.md` and the last 3–5 rows of `results.tsv`.
2. **Form a hypothesis**: look at the last kept variant's lowest sub-score. Plan **one focused edit** to improve that dimension. Don't rewrite the whole post — you won't learn what worked.
3. **Edit `draft.md`**.
4. **Run the deterministic scorer**:
   ```
   python score.py draft.md > run.log 2>&1
   ```
5. **Read the output**:
   ```
   grep -E "^(hook_det|middle_det|voice_det|ctc_det|det_total|word_count|saturated|permission|buzzwords|penalized|staircase|sentence):" run.log
   ```
6. **Self-score the six quality dimensions** against the rubric above. Write the scores down (in the commit message). Apply the anti-inflation rule rigorously.
7. **Compute total** = sum of all 6 aggregated sub-scores.
8. **Commit with an explanatory message**:
   ```
   git add draft.md
   git commit -m "<edit description> | hook X→Y, rehook X→Y, ... | total X→Y"
   ```
   (Replace X→Y with actual scores. If a sub-score didn't change, omit it. Short but specific.)
9. **Decision**:
   - `total` improved by **> 1.5** over last kept variant → **KEEP**. Leave the commit.
   - `total` within ±1.5 AND word count decreased → **KEEP** (simplicity win).
   - Otherwise → **DISCARD**: `git reset --hard HEAD~1`.
10. **Log the row** to `results.tsv` (tab-separated, untracked by git — see format below).
11. **Go to 1.**

---

## Logging format

`results.tsv` header (create it if it's missing):
```
commit	total	hook	rehook	focus	middle	voice	ctc	words	status	description
```

Example row:
```
a1b2c3d	58.4	12.2	5.0	9.0	8.0	14.0	10.2	187	keep	cut 'Here's the thing' opener, replaced with concrete-number hook ($240k)
```

Rules:
- Use actual tabs between fields, not multiple spaces.
- `status` is exactly one of: `keep`, `discard`, `crash`.
- `description` is short but specific — what you tried, not what dimension.
- Do NOT commit `results.tsv`. It's in `.gitignore`. The file lives locally only.
- For crashes: `<commit>	0	0	0	0	0	0	0	0	crash	<what broke>`.

---

## Stopping criteria

Stop the loop and report to the user when **any** fire:

- **8 consecutive DISCARDs** (plateau — ran out of productive ideas).
- **40 total variants attempted** (hard cap — returns vanish past here for copy).
- **3 consecutive CRASHes** you can't recover from.
- `total` reaches **92+** (diminishing returns; the last points are taste, not rubric).

When you stop, write a final report:
- Starting total → final total.
- Final weakest dimension, with one-sentence reason.
- Variants tried: X keep / Y discard / Z crash.
- The 2–3 commits that produced the biggest jumps and what each tried.
- One human-pass recommendation: what the rubric can't evaluate that the user should check by reading the draft aloud.

---

## Crash handling

- **Draft empty/malformed**: your edit broke something. Look at the last `git diff`, fix, retry.
- **`score.py` errors out**: read `tail -n 20 run.log`. If it's a placeholder-text error, something wiped `draft.md`. Restore from `git checkout HEAD draft.md` and try a different edit.
- **`results.tsv` write fails**: check permissions, don't let it block the loop.

---

## NEVER STOP until a stopping criterion fires

Do not check in with "should I continue?" or "is this a good point to pause?". The user may be asleep or walked away. You are autonomous. If ideas dry up:

- Re-read the banned-phrase list below — there may be unflagged instances.
- Attack whichever sub-score has been flat longest.
- Try something radical: flip the archetype (story → framework, framework → hot take), rewrite the hook from a different angle, move the ending to the opening, cut the post in half.
- Combine two previous near-miss ideas into one.

---

## Reference: banned phrases (the scorer penalizes these — cutting them is free points)

**Permission words** (AI at 10–40× natural frequency):
"Here's the thing", "Let that sink in", "Read that again", "Game-changer", "Transformative", "Revolutionary", "It's not about X, it's about Y", "And honestly?", "Full stop.", "The truth is", "In a world where..."

**Legacy buzzwords:**
leverage, synergy, move the needle, circle back, unpack, deep dive, at the end of the day

**LinkedIn 2026 reach-penalized CTAs:**
"Comment YES", "Repost if", "Tag someone", "Drop a comment", "Agree? Disagree?"

**Saturated AI openers:**
- Contrarian Flip: "Most people think X. They're wrong."
- "Unpopular opinion:"
- "Here's the thing..."
- Throat-clearing: "In today's fast-paced/AI-driven world..."
- Manufactured vulnerability: "I used to think I had it all figured out. Then..."
- Colon-tease listicle: "5 lessons from X:"
- Fake bravery: "I'll say what others won't"

**Formatting tell**: 100% one-sentence paragraphs with blank lines between every line is the "staircase" tell — ~91% of AI posts do this. Vary the rhythm.

**Hook rules**: one line, under 220 chars, positive-word opener beats negative-word opener (don't/never/stop) by ~30%.
