"""
LinkedIn Draft Scorer — Claude Code edition.

Deterministic checks only. No API calls. No external dependencies.

The agent calls this script after each edit, reads the output, and then
SELF-SCORES the five quality dimensions (hook quality, rehook, focus,
middle revelation, voice uniqueness, CTC specificity) using its own
inference against the rubric in program.md.

Deterministic score = 29 points:
  hook_det    (0-8)   — length OK, positive opener, no saturated pattern
  middle_det  (0-6)   — not staircase-formatted, sentence-length variance
  voice_det   (0-10)  — permission word + legacy buzzword penalties
  ctc_det     (0-5)   — no LinkedIn-penalized CTA phrases

Self-scored quality (agent adds these) = 71 points:
  hook_quality       (0-12)
  rehook             (0-15)
  focus              (0-15)
  middle_revelation  (0-9)
  voice_uniqueness   (0-10)
  ctc_specificity    (0-10)

Total = 100.
"""

import sys
import re
import statistics
from pathlib import Path


# ---------------- Lexicons (from social-copy-enhancer skill) ----------------

# Appear in AI-generated posts at 10-40x natural frequency.
PERMISSION_WORDS = [
    r"\bhere'?s the thing\b",
    r"\blet that sink in\b",
    r"\bread that again\b",
    r"\bgame[- ]?changer\b",
    r"\btransformative\b",
    r"\brevolutionary\b",
    r"\bit'?s not about .{1,40}? it'?s about\b",
    r"\band honestly[?,]",
    r"\bfull stop\.",
    r"\bthe truth is\b",
    r"\bin a world where\b",
]

LEGACY_BUZZWORDS = [
    r"\bleverage\b",
    r"\bsynergy\b",
    r"\bmove the needle\b",
    r"\bcircle back\b",
    r"\bin today'?s (landscape|fast-paced|ai-driven|uncertain) world\b",
    r"\bunpack\b",
    r"\bdeep dive\b",
    r"\bat the end of the day\b",
]

# Saturated opener patterns readers pattern-match as AI within ~1 second.
SATURATED_HOOK_PATTERNS = [
    (r"^most people think\b",                        "Contrarian Flip"),
    (r"^unpopular opinion[:\-]",                     "'Unpopular opinion:' opener"),
    (r"^here'?s the thing",                          "'Here's the thing' opener"),
    (r"^in today'?s (fast-paced|ai-driven|uncertain)", "Throat-clearing opener"),
    (r"^i'?ll say what others won'?t",               "Fake-bravery opener"),
    (r"^i used to think",                            "Manufactured-vulnerability opener"),
    (r"^\d+ (lessons|things|ways|truths|rules|mistakes|signs) .{0,40}?:", "Colon-tease listicle"),
]

NEGATIVE_OPENERS = [r"^don'?t\b", r"^never\b", r"^stop\b"]

# LinkedIn 2026 NLP-flagged phrases (actively reach-penalized).
PENALIZED_CTA = [
    r"\bcomment\s+(yes|below|if)\b",
    r"\brepost (if|this)\b",
    r"\btag someone\b",
    r"\bdrop a (comment|emoji|🔥|💬)\b",
    r"\bagree\?\s*disagree\?",
]


# ---------------- Helpers ----------------

def split_nonempty_lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def first_nonempty_line(text: str) -> str:
    for ln in text.splitlines():
        if ln.strip():
            return ln.strip()
    return ""


def find_all(text: str, patterns: list[str]) -> list[str]:
    """Return every matched substring across all patterns (flattened)."""
    t = text.lower()
    hits = []
    for p in patterns:
        for m in re.findall(p, t, flags=re.IGNORECASE):
            # re.findall returns tuples when there are groups; normalize
            if isinstance(m, tuple):
                m = " ".join(part for part in m if part)
            hits.append(m.strip() if isinstance(m, str) else str(m))
    return hits


# ---------------- Deterministic checks ----------------

def hook_score(text: str) -> tuple[int, dict]:
    """Max 8 points."""
    hook = first_nonempty_line(text).lower()
    info: dict = {"hook_length_chars": len(hook)}
    score = 0

    if 0 < len(hook) <= 220:
        score += 3
        info["length_ok"] = True
    else:
        info["length_ok"] = False

    if not any(re.match(p, hook) for p in NEGATIVE_OPENERS):
        score += 1
        info["positive_opener"] = True
    else:
        info["positive_opener"] = False

    matched_saturated = [name for (p, name) in SATURATED_HOOK_PATTERNS if re.match(p, hook)]
    if not matched_saturated:
        score += 4
        info["saturated_patterns_hit"] = []
    else:
        info["saturated_patterns_hit"] = matched_saturated

    return score, info


def middle_score(text: str) -> tuple[int, dict]:
    """Max 6 points."""
    lines = split_nonempty_lines(text)
    info: dict = {}
    score = 0

    if len(lines) < 4:
        info["note"] = "draft too short for structural analysis"
        return 3, info

    single_sentence = sum(
        1 for ln in lines
        if (ln.count(".") + ln.count("!") + ln.count("?")) <= 1 and len(ln) < 120
    )
    staircase_ratio = single_sentence / len(lines)
    info["staircase_ratio"] = round(staircase_ratio, 2)
    if staircase_ratio < 0.8:
        score += 3
        info["not_staircase"] = True
    else:
        info["not_staircase"] = False

    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    word_counts = [len(s.split()) for s in sentences]
    if len(word_counts) >= 3:
        stdev = statistics.stdev(word_counts)
        info["sentence_stdev"] = round(stdev, 1)
        if stdev >= 4:
            score += 3
            info["sentence_variance_ok"] = True
        else:
            info["sentence_variance_ok"] = False
    else:
        info["sentence_stdev"] = None
        info["sentence_variance_ok"] = False

    return score, info


def voice_score(text: str) -> tuple[int, dict]:
    """Max 10 points. Start at 10, subtract penalties."""
    perm_found = find_all(text, PERMISSION_WORDS)
    buzz_found = find_all(text, LEGACY_BUZZWORDS)

    perm_penalty = min(10, len(perm_found) * 2)    # -2 per permission word, cap 10
    buzz_penalty = min(5, len(buzz_found) * 1)     # -1 per buzzword, cap 5

    score = max(0, 10 - perm_penalty - buzz_penalty)
    info = {
        "permission_words_found": perm_found,
        "buzzwords_found": buzz_found,
        "perm_penalty": perm_penalty,
        "buzz_penalty": buzz_penalty,
    }
    return score, info


def ctc_score(text: str) -> tuple[int, dict]:
    """Max 5 points. Penalized phrases zero this out (LinkedIn reach penalty)."""
    hits = find_all(text, PENALIZED_CTA)
    info = {"penalized_cta_phrases": hits}
    if not hits:
        return 5, info
    return 0, info


# ---------------- Main ----------------

def main():
    draft_path = sys.argv[1] if len(sys.argv) > 1 else "draft.md"
    try:
        draft = Path(draft_path).read_text(encoding="utf-8").strip()
    except FileNotFoundError:
        sys.stderr.write(f"ERROR: {draft_path} not found\n")
        sys.exit(1)

    if not draft or draft.startswith("[Paste your LinkedIn draft"):
        sys.stderr.write("ERROR: draft.md is empty or still contains the placeholder text\n")
        sys.exit(1)

    h, h_info = hook_score(draft)
    m, m_info = middle_score(draft)
    v, v_info = voice_score(draft)
    c, c_info = ctc_score(draft)
    det_total = h + m + v + c
    words = len(draft.split())

    # Grep-friendly lines for the agent to parse
    print(f"hook_det: {h}")
    print(f"middle_det: {m}")
    print(f"voice_det: {v}")
    print(f"ctc_det: {c}")
    print(f"det_total: {det_total}")
    print(f"word_count: {words}")
    print("---")
    print(f"hook_length_chars: {h_info.get('hook_length_chars')}")
    print(f"saturated_patterns_hit: {h_info.get('saturated_patterns_hit') or '(none)'}")
    print(f"permission_words_found: {v_info['permission_words_found'] or '(none)'}")
    print(f"buzzwords_found: {v_info['buzzwords_found'] or '(none)'}")
    print(f"penalized_cta_phrases: {c_info['penalized_cta_phrases'] or '(none)'}")
    print(f"staircase_ratio: {m_info.get('staircase_ratio')}")
    print(f"sentence_stdev: {m_info.get('sentence_stdev')}")


if __name__ == "__main__":
    main()
