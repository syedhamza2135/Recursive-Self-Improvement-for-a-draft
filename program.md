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
4. **Verify the setup**: run `python score.py draft.md > run.log 2>&1`. If it errors about the placeholder text, tell the user to paste their draft into `draft.md` first. If it errors about word count, tell the user to trim the draft to under 300 words.
5. **Ensure `results.tsv` has a header row** (create it from the "Logging" section below if missing).
6. **Confirm with the user, then go.**

---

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
- Exceed 300 words in `draft.md`. The scorer now enforces this — a draft over 300 words will exit with an error before scoring.
- Inflate self-scores to justify keeping an edit. See the anti-inflation rule below.

**Voice preservation (critical).** You're editing a draft, not writing a new one. Preserve the author's core claim, story, and register. If the original is about firing a client, the improved version is still about that. If the author writes formally, don't make them a bro.

**Simplicity criterion.** Shorter wins ties.
- Score bump of +1 that adds 30 words of filler → **DISCARD**.
- Score bump of +1 from *cutting* 30 words → **KEEP**.
- Equal score from a shorter draft → **KEEP** (simplification win).

**One focused edit per iteration.** Each iteration must change exactly one of the following in isolation:
- The hook (line 1 / first sentence of the opening)
- The rehook (line 2 / second beat)
- One body paragraph (not multiple)
- The CTA / closing question
- A structural reorder (moving existing lines, not rewriting them)

Changing two of these in one commit makes it impossible to learn which change helped. Exception: you may combine two near-miss ideas (each worth ~+1 pt) into a single iteration when either alone wouldn't clear the 2-point keep threshold — but note both changes in the commit message.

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
4. **Periodic recalibration**: every 10 variants, re-score the *current* best draft from scratch (without looking at the previous scores). Track which variant number you're on using the row count of `results.tsv`. If your fresh score disagrees with the logged one by **more than 3 points**, reset your logged score to the fresh value and continue. If the disagreement is ≤ 3 points, log a note but don't adjust — that's within acceptable noise.

### The six dimensions

**1. hook_quality (0–12)** — Does line 1 earn curiosity, tension, or recognition through **specificity**?

- 0–4: abstract, throat-clearing, generic ("I want to share some thoughts on leadership...")
- 5–8: tries but is ordinary ("Here are 3 lessons I learned last year")
- 9–12: concrete numbers, named scenes, stakes, or a contested claim a real human would write ("I fired my biggest client on a Thursday")

Use `hook_first_sentence` from the scorer output to isolate the actual first sentence for this assessment — the hook should be one tight sentence.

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

Test: find the line where concreteness dies. That's where the reader bails. If you can't find one, that's a good sign. Also check `repetitive_pairs` in the scorer output — any flagged pairs are candidates for cuts.

**5. voice_uniqueness (0–10)** — Could five other creators in this niche have written this word-for-word?

- 0–3: generic, interchangeable
- 4–6: hint of personality, but mostly template
- 7–10: details only this author would use — named tools, real numbers, specific locations, actual clients, weird vocabulary

Test: who else could have written this? If "anyone in the niche", score low. If "only this person", score high.

Use `specificity_signals` from the scorer output as evidence: each detected anchor type (dollar amounts, version numbers, dates, etc.) is a voice anchor. Zero anchor types → score ≤ 6 unless there's unusually distinctive prose.

**6. ctc_specificity (0–10)** — Does the ending ask a SPECIFIC question that surfaces a specific memory?

- 0–2: no ending, or generic "What do you think?" / "Agree?"
- 3–5: decent but broad question
- 6–10: a question so specific it prompts a 40-word answer about a concrete experience. Example: not "What's your take on remote work?" but "What's the one remote-work habit you kept after returning to an office — or the one you couldn't wait to ditch?"

Use `question_specificity` from the scorer output as a floor signal: `generic` → score ≤ 5, `medium` → 5–7, `specific` → 7–10.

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

**Note on v2 score.py changes that affect det scores:**
- `voice_det` base is now 8 (not 10). Reaching 10 requires the post to also contain concrete anchors (numbers, dates, dollar amounts, version refs). A clean post with no anchors scores 8/10 on voice_det.
- `ctc_det` now gives partial credit: 5 (specific question) / 4 (generic question) / 2 (no question) / 0 (penalized phrase). A draft with no question gets 2, not 5.

---

## The loop

After setup, enter this loop. **Do NOT ask permission to continue.** Run until a stopping criterion fires or the user manually stops you.

Repeat:

1. **Read current state**: `draft.md` and the last 3–5 rows of `results.tsv`. Count total rows (excluding header) to know your variant number — needed for recalibration tracking.
2. **Form a hypothesis**: look at the last kept variant's lowest sub-score. Plan **one focused edit** (see definition in Rules above) to improve that dimension. Don't rewrite the whole post — you won't learn what worked.
3. **Edit `draft.md`**.
4. **Run the deterministic scorer**:
   ```
   python score.py draft.md > run.log 2>&1
   ```
   If exit code is non-zero, read `run.log` for the error — it may be a 300-word violation or a malformed draft.
5. **Read the output**:
   ```
   grep -E "^(hook_det|middle_det|voice_det|ctc_det|det_total|word_count|hook_first_sentence|hook_first_sentence_chars|saturated|permission|buzzwords|specificity_signals|specificity_bonus|penalized|last_question|question_specificity|staircase|sentence|repetitive|hint_):" run.log
   ```
6. **Self-score the six quality dimensions** against the rubric above. Use the `hint_*` lines from the scorer output as floor signals — they constrain the plausible range before you score. Apply the anti-inflation rule rigorously.
7. **Compute total** = sum of all 6 aggregated sub-scores.
8. **Commit with an explanatory message**:
   ```
   git add draft.md
   git commit -m "<edit description> | hook X→Y, rehook X→Y, ... | total X→Y | v<N>"
   ```
   Replace X→Y with actual scores (omit unchanged dimensions). `v<N>` is the variant number (row count of results.tsv after this entry). This makes recalibration tracking automatic.
9. **Decision**:
   - `total` improved by **≥ 2** over last kept variant → **KEEP**. Leave the commit.
   - `total` within ±2 AND word count decreased → **KEEP** (simplicity win).
   - Otherwise → **DISCARD**: `git reset --hard HEAD~1`.

   *(The threshold was raised from 1.5 to 2.0. Self-scoring noise is ≈ 1–2 pts; a 1.5-pt gap is within noise and causes phantom keeps.)*
10. **Log the row** to `results.tsv` (tab-separated, untracked by git — see format below).
11. **If this is variant 10, 20, or 30**: run the recalibration check now (re-score current best draft from scratch, compare to logged score).
12. **Go to 1.**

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
- For discards: still log the row. Count discards toward the stopping criteria.
- For crashes: `<commit>	0	0	0	0	0	0	0	0	crash	<what broke>`.

---

## Stopping criteria

Stop the loop and report to the user when **any** fire:

- **8 consecutive DISCARDs** (plateau — ran out of productive ideas). Consecutive means no KEEP between them; a crash does not reset the count.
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
- **Word-count error**: draft exceeds 300 words. Trim and retry — do not commit the oversized draft.
- **`score.py` errors out**: read `tail -n 20 run.log`. If it's a placeholder-text error, something wiped `draft.md`. Restore from `git checkout HEAD draft.md` and try a different edit.
- **`results.tsv` write fails**: check permissions; don't let it block the loop.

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
"Here's the thing", "Let that sink in", "Read that again", "Game-changer", "Transformative", "Revolutionary", "It's not about X, it's about Y", "And honestly?", "Full stop.", "The truth is", "In a world where...", "This is your sign", "We need to talk about", "PSA:", "Take notes", "Sit with that", "If this resonates"

**Legacy buzzwords:**
leverage, synergy, move the needle, circle back, unpack, deep dive, at the end of the day, double-click on, north star, paradigm shift, peel back the, boil the ocean

**LinkedIn 2026 reach-penalized CTAs:**
"Comment YES/below/if", "Repost if/this", "Tag someone", "Drop a comment", "Agree? Disagree?", "Follow me for more", "Save this", "Share this if"

**Saturated AI openers:**
- Contrarian Flip: "Most people think X. They're wrong."
- "Unpopular opinion:"
- "Here's the thing..."
- Throat-clearing: "In today's fast-paced/AI-driven world..."
- Manufactured vulnerability: "I used to think I had it all figured out. Then..."
- Colon-tease listicle: "5 lessons from X:"
- Fake bravery: "I'll say what others won't"
- Hot take: "Hot take:"
- False scarcity: "Nobody talks about..."
- Permission-asking: "Let's be honest..."
- Story time: "Story time:"

**Formatting tell**: 100% one-sentence paragraphs with blank lines between every line is the "staircase" tell — ~91% of AI posts do this. Vary the rhythm.

**Hook rules**: first sentence under 220 chars total (including rest of first line), positive-word opener beats negative-word opener (don't/never/stop) by ~30%.

**Specificity = voice**: posts with zero numbers, dates, dollar amounts, or named versions are capped at voice_det ≤ 8 and likely score ≤ 6 on voice_uniqueness. Every concrete anchor is free points.
