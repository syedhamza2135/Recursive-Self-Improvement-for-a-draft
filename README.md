# LinkedIn Autoresearch — Claude Code Edition

A Karpathy-style recursive-improvement loop for LinkedIn drafts. Claude Code edits your draft, scores it, keeps wins, reverts losses, and loops until it plateaus.

Based on [karpathy/autoresearch](https://github.com/karpathy/autoresearch). Adapted for copywriting, and reworked to run entirely through Claude Code — **no Anthropic API key required**.

## How scoring works

Hybrid, total 100:

- **Deterministic layer (29 pts)** — `score.py` runs regex checks: permission words, legacy buzzwords, saturated AI opener patterns, staircase formatting, sentence-length variance, LinkedIn-penalized CTAs, hook length, negative-word opener. Pure Python stdlib. Can't be gamed.
- **Quality layer (71 pts)** — Claude Code self-scores the six quality dimensions (hook quality, rehook, focus, middle revelation, voice uniqueness, CTC specificity) against the strict rubric in `program.md`. Anti-inflation rules in the rubric keep scoring honest.

## What's in here

| File | Role | Edited by |
|---|---|---|
| `draft.md` | Your LinkedIn draft | Claude Code (only file it edits) |
| `score.py` | Deterministic scorer | Nobody (Claude Code may read, must not modify) |
| `program.md` | Loop instructions + self-scoring rubric | You, to tune behavior |
| `results.tsv` | Log of every variant tried | Claude Code appends rows; gitignored |

## Setup (one-time)

**1. Install Claude Code** (if you don't have it already):

```bash
npm install -g @anthropic-ai/claude-code
```

Needs Node.js — grab it from [nodejs.org](https://nodejs.org) if needed.

**2. Authenticate Claude Code with your Team plan**:

```bash
claude login
```

Follow the browser prompts. This signs Claude Code into your Team subscription. No API key involved — the loop runs on your plan's usage allowance.

**3. Initialize this folder as a git repo** (the loop uses commits as the ratchet):

```bash
cd path/to/autoresearch-linkedin
git init
git add .
git commit -m "initial"
```

That's it. No `pip install`, no API keys, no env vars.

## Per-run workflow

**1. Paste your draft into `draft.md`** — replace the placeholder completely, then save.

**2. Sanity-check the scorer** (no API, instant):

```bash
python score.py draft.md
```

You should see deterministic sub-scores and flagged phrases. If you see `ERROR: placeholder text`, you didn't paste your draft yet.

**3. Launch Claude Code in this folder**:

```bash
claude
```

**4. Paste this exact prompt**:

> Follow `program.md`. Start a new run. Score strictly and follow the anti-inflation rule. Do not pause to check in with me.

Claude Code will propose a branch tag, ask you to confirm setup, then start looping. Budget 1–3 hours for a typical draft, 20–40 variants. It stops on its own at plateau, 40 variants, or score > 92.

**5. Come back when it's done** (or Ctrl+C anytime — your best draft is already committed to the branch).

## Reviewing results

```bash
cat results.tsv | column -t -s $'\t'    # every variant, scored
git log --oneline                        # just the kept ones
git show <commit>                        # what a specific edit changed
cat draft.md                             # final best version
```

**The commit sequence is the real learning.** Scan through the descriptions — the patterns in what moved your score teach you more about your own voice than the final draft does.

To jump back to an earlier variant: `git checkout <commit> -- draft.md`.

## Tuning

- **Stricter or looser scoring** — edit the calibration bands in `program.md` → "Self-scoring rubric" → "calibration" section.
- **Shorter or longer posts** — change the `300 words` cap in the `program.md` rules.
- **Different banned phrases** — add to the lexicon lists at the top of `score.py`. (This does modify `score.py`, which the agent can't do — but you can, between runs.)
- **Different stopping criteria** — edit the "Stopping criteria" section in `program.md`.

## Cost

Zero API cost. Each iteration consumes some of your Claude Team plan usage budget (reading files, editing, scoring in-context). A full 40-variant run is comparable to having an hour-long back-and-forth conversation with Claude.

## After the loop finishes

**Always do a human pass before posting.** The rubric can get you to an 85/100 draft. The last 15 points is taste:

- Read the final draft aloud. Cut anything that sounds optimized rather than written.
- Make sure at least one line contains a detail only *you* could have written — a named tool, a real number, a specific place, a weird observation.
- Check that the closing question asks about a memory you actually want to hear about.

Then post.

## Why this pattern works — and where it breaks

Works when: fast eval, clear metric, cheap iteration. LinkedIn drafts fit well — iteration takes seconds, rubric is well-understood, the search space (word choice, structure, tone) is huge.

Breaks when: the metric is wrong. If the rubric is miscalibrated, the loop optimizes for a flawed target. **Sanity-check before a long run**: feed Claude Code a post by a writer you admire, have it score against the rubric. If your draft scores higher than theirs, your self-scoring is drifting — recalibrate before trusting the loop.
