"""
LinkedIn Draft Scorer — Claude Code edition (v2).

Deterministic checks only. No API calls. No external dependencies.

The agent calls this script after each edit, reads the output, and then
SELF-SCORES the six quality dimensions using its own inference against
the rubric in program.md.

Deterministic score = 29 points (max unchanged from v1):
  hook_det    (0-8)   — length OK, positive opener, no saturated pattern
  middle_det  (0-6)   — not staircase-formatted, sentence-length variance
  voice_det   (0-10)  — permission word / buzzword penalties; specificity bonus
  ctc_det     (0-5)   — LinkedIn-penalized CTA check; partial credit for question quality

Self-scored quality (agent adds these) = 71 points:
  hook_quality       (0-12)
  rehook             (0-15)
  focus              (0-15)
  middle_revelation  (0-9)
  voice_uniqueness   (0-10)
  ctc_specificity    (0-10)

Total = 100.

v2 changes vs v1:
  - 300-word hard limit enforced (exit 1 if exceeded).
  - voice_det: base lowered to 8; specificity signals (numbers, dates,
    dollar amounts, version refs) restore up to +2. A post with zero
    concrete anchors and zero penalties now scores 8, not 10.
  - ctc_det: partial credit instead of all-or-nothing.
      0 = penalized CTA phrase found
      2 = no question detected
      4 = generic/short question detected
      5 = specific question (uses which/how-many/how-far/etc. or length ≥ 15 words)
  - Expanded lexicons: new 2026 AI patterns added to all four lists.
  - HINTS section added to output for better self-scoring guidance.
  - first_sentence extracted and reported separately from first line.
  - Sentence repetition detection for middle_revelation guidance.
"""

import sys
import re
import statistics
from pathlib import Path


# --------------- Lexicons ---------------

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
    # 2026 additions
    r"\bthis is your sign\b",
    r"\bwe need to talk about\b",
    r"\bpsa:\b",
    r"\btake notes\b",
    r"\bsit with that\b",
    r"\bif this resonates\b",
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
    # 2026 additions
    r"\bdouble[- ]?click on\b",
    r"\bnorth star\b",
    r"\bparadigm shift\b",
    r"\bpeel back the\b",
    r"\bboil the ocean\b",
]

SATURATED_HOOK_PATTERNS = [
    (r"^most people think\b",                          "Contrarian Flip"),
    (r"^unpopular opinion[:\-]",                       "'Unpopular opinion:' opener"),
    (r"^here'?s the thing",                            "'Here's the thing' opener"),
    (r"^in today'?s (fast-paced|ai-driven|uncertain)", "Throat-clearing opener"),
    (r"^i'?ll say what others won'?t",                 "Fake-bravery opener"),
    (r"^i used to think",                              "Manufactured-vulnerability opener"),
    (r"^\d+ (lessons|things|ways|truths|rules|mistakes|signs) .{0,40}?:", "Colon-tease listicle"),
    # 2026 additions
    (r"^hot take[:\-]",                                "Hot-take opener"),
    (r"^nobody (talks|tells) (about|you)\b",           "False-scarcity opener"),
    (r"^controversial[:\-]",                           "'Controversial:' opener"),
    (r"^let'?s (be honest|be real|talk about)\b",      "Permission-asking opener"),
    (r"^story time[:\-]",                              "'Story time:' opener"),
]

NEGATIVE_OPENERS = [r"^don'?t\b", r"^never\b", r"^stop\b"]

# LinkedIn NLP-flagged phrases (actively reach-penalized).
PENALIZED_CTA = [
    r"\bcomment\s+(yes|below|if)\b",
    r"\brepost (if|this)\b",
    r"\btag someone\b",
    r"\bdrop a (comment|emoji|🔥|💬)\b",
    r"\bagree\?\s*disagree\?",
    # 2026 additions
    r"\bfollow me for more\b",
    r"\bsave (this|for later)\b",
    r"\bshare (this|if you)\b",
]

# Concrete anchors that distinguish human writing from generic AI output.
# Each tuple: (pattern, label). Presence of 2+ distinct types = +2 bonus to voice_det.
SPECIFICITY_PATTERNS = [
    (r"\$\d[\d,.]*[kKmMbB]?",                                               "dollar_amount"),
    (r"\b\d+\.?\d*\s*%",                                                     "percentage"),
    (r"\b20[012]\d\b",                                                       "year_reference"),
    (r"\bv\d+[\d.]*\b",                                                      "version_number"),
    (
        r"\b(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|Jun(?:e)?"
        r"|Jul(?:y)?|Aug(?:ust)?|Sep(?:tember)?|Oct(?:ober)?|Nov(?:ember)?"
        r"|Dec(?:ember)?)\s+\d{1,2}\b",
        "date_reference",
    ),
    (
        r"\b\d+\s*(?:team|person|engineer|run|day|hour|month|year|client"
        r"|product|user|customer|startup|compan)s?\b",
        "number_with_unit",
    ),
]

# Presence of these in the last question = "specific" quality rating.
SPECIFIC_QUESTION_MARKERS = [
    r"\bwhich\b",
    r"\bhow (many|long|far|much|often|soon)\b",
    r"\bwhat (specific|one|single)\b",
    r"\bname (the|one|your)\b",
    r"\bwhen (did|was|were|have)\b",
    r"\bwhat.{0,30}first\b",
    r"\bwhat.{0,30}last\b",
    r"\bhow far\b",
]


# --------------- Helpers ---------------

def split_nonempty_lines(text: str) -> list[str]:
    return [ln.strip() for ln in text.splitlines() if ln.strip()]


def first_nonempty_line(text: str) -> str:
    for ln in text.splitlines():
        if ln.strip():
            return ln.strip()
    return ""


def first_sentence(text: str) -> str:
    """Return the first sentence of the first non-empty line."""
    line = first_nonempty_line(text)
    m = re.match(r"^([^.!?]+[.!?])", line)
    return m.group(1).strip() if m else line


def find_all(text: str, patterns: list[str]) -> list[str]:
    """Return every matched substring across all patterns (flattened)."""
    t = text.lower()
    hits = []
    for p in patterns:
        for m in re.findall(p, t, flags=re.IGNORECASE):
            if isinstance(m, tuple):
                m = " ".join(part for part in m if part)
            hits.append(m.strip() if isinstance(m, str) else str(m))
    return hits


def detect_specificity(text: str) -> dict[str, list[str]]:
    """Return a dict of {label: [matches]} for concrete anchors found in text."""
    found: dict[str, list[str]] = {}
    for pattern, label in SPECIFICITY_PATTERNS:
        matches = re.findall(pattern, text, flags=re.IGNORECASE)
        if matches:
            found[label] = [m if isinstance(m, str) else " ".join(x for x in m if x) for m in matches[:3]]
    return found


def detect_question(text: str) -> tuple[str, str]:
    """
    Find the last question in text.
    Returns (question_text, quality_level) where level is 'specific', 'medium', 'generic', or 'none'.
    """
    questions = re.findall(r"[^.!?]*\?", text)
    if not questions:
        return ("", "none")
    last_q = questions[-1].strip()
    q_lower = last_q.lower()
    if any(re.search(p, q_lower) for p in SPECIFIC_QUESTION_MARKERS):
        level = "specific"
    elif len(last_q.split()) >= 15:
        level = "medium"
    else:
        level = "generic"
    return (last_q, level)


def detect_repetition(text: str) -> list[tuple[int, int, float]]:
    """
    Find consecutive sentence pairs with > 40% word overlap (stopwords excluded).
    Returns list of (sent_i_index, sent_j_index, overlap_ratio).
    High overlap = the second sentence may be restating the first.
    """
    stopwords = {
        "the", "a", "an", "and", "or", "but", "in", "of", "to", "is",
        "are", "was", "were", "it", "that", "this", "i", "my", "you",
        "your", "we", "our", "for", "with", "not", "be", "at", "by",
    }
    sentences = [s.strip() for s in re.split(r"[.!?]+", text) if s.strip()]
    flagged = []
    for i in range(len(sentences) - 1):
        a = set(sentences[i].lower().split()) - stopwords
        b = set(sentences[i + 1].lower().split()) - stopwords
        if len(a) < 3 or len(b) < 3:
            continue
        overlap = len(a & b) / max(len(a | b), 1)
        if overlap > 0.40:
            flagged.append((i, i + 1, round(overlap, 2)))
    return flagged


# --------------- Deterministic checks ---------------

def hook_score(text: str) -> tuple[int, dict]:
    """Max 8 points."""
    hook = first_nonempty_line(text).lower()
    fs = first_sentence(text)
    info: dict = {
        "hook_length_chars": len(hook),
        "hook_first_sentence": fs[:120],
        "hook_first_sentence_chars": len(fs),
    }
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

    info["repetitive_pairs"] = detect_repetition(text)

    return score, info


def voice_score(text: str) -> tuple[int, dict]:
    """
    Max 10 points.
    Base = 8. Penalties for permission words (-2 each, cap 8) and buzzwords (-1 each, cap 4).
    Specificity bonus: +1 per distinct anchor type found (numbers, dates, dollar amounts,
    version refs, etc.), max +2. Reaching 10 requires both clean language AND concrete anchors.
    """
    perm_found = find_all(text, PERMISSION_WORDS)
    buzz_found = find_all(text, LEGACY_BUZZWORDS)
    specificity = detect_specificity(text)

    perm_penalty = min(8, len(perm_found) * 2)
    buzz_penalty = min(4, len(buzz_found) * 1)
    specificity_bonus = min(2, len(specificity))

    score = max(0, min(10, 8 - perm_penalty - buzz_penalty + specificity_bonus))
    info = {
        "permission_words_found": perm_found,
        "buzzwords_found": buzz_found,
        "perm_penalty": perm_penalty,
        "buzz_penalty": buzz_penalty,
        "specificity_signals": list(specificity.keys()),
        "specificity_bonus": specificity_bonus,
    }
    return score, info


def ctc_score(text: str) -> tuple[int, dict]:
    """
    Max 5 points. Partial credit:
      5 = no penalized phrases AND specific question (which / how-many / etc., or ≥ 15 words)
      4 = no penalized phrases AND generic/medium question present
      2 = no penalized phrases AND no question detected
      0 = penalized CTA phrase found (LinkedIn reach penalty)
    """
    hits = find_all(text, PENALIZED_CTA)
    question, q_level = detect_question(text)
    info = {
        "penalized_cta_phrases": hits,
        "last_question": question[:100] if question else "(none)",
        "question_specificity": q_level,
    }
    if hits:
        return 0, info
    if q_level == "specific":
        return 5, info
    if q_level in ("medium", "generic"):
        return 4, info
    return 2, info


# --------------- Main ---------------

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

    words = len(draft.split())
    if words > 300:
        sys.stderr.write(
            f"ERROR: draft is {words} words — exceeds 300-word limit. "
            f"Trim {words - 300} words before scoring.\n"
        )
        sys.exit(1)

    h, h_info = hook_score(draft)
    m, m_info = middle_score(draft)
    v, v_info = voice_score(draft)
    c, c_info = ctc_score(draft)
    det_total = h + m + v + c

    # ---- primary grep-friendly output ----
    print(f"hook_det: {h}")
    print(f"middle_det: {m}")
    print(f"voice_det: {v}")
    print(f"ctc_det: {c}")
    print(f"det_total: {det_total}")
    print(f"word_count: {words}")
    print("---")
    print(f"hook_length_chars: {h_info.get('hook_length_chars')}")
    print(f"hook_first_sentence: {h_info.get('hook_first_sentence')}")
    print(f"hook_first_sentence_chars: {h_info.get('hook_first_sentence_chars')}")
    print(f"saturated_patterns_hit: {h_info.get('saturated_patterns_hit') or '(none)'}")
    print(f"permission_words_found: {v_info['permission_words_found'] or '(none)'}")
    print(f"buzzwords_found: {v_info['buzzwords_found'] or '(none)'}")
    print(f"specificity_signals: {v_info['specificity_signals'] or '(none)'}")
    print(f"specificity_bonus: {v_info['specificity_bonus']}")
    print(f"penalized_cta_phrases: {c_info['penalized_cta_phrases'] or '(none)'}")
    print(f"last_question: {c_info['last_question']}")
    print(f"question_specificity: {c_info['question_specificity']}")
    print(f"staircase_ratio: {m_info.get('staircase_ratio')}")
    print(f"sentence_stdev: {m_info.get('sentence_stdev')}")
    reps = m_info.get("repetitive_pairs", [])
    print(f"repetitive_pairs: {reps or '(none)'}")

    # ---- self-scoring hints ----
    print("---HINTS---")
    spec = v_info["specificity_signals"]
    if not spec:
        print("hint_voice: NO concrete anchors detected — voice_uniqueness likely ≤ 6; add a number, date, dollar amount, or named version")
    else:
        print(f"hint_voice: {len(spec)} anchor type(s) found ({', '.join(spec)}) — boosts voice_uniqueness; aim for 2+ types to reach 8+")
    fs_chars = h_info.get("hook_first_sentence_chars", 0)
    if fs_chars > 130:
        print("hint_hook: first sentence is long — check it earns curiosity rather than just establishing context")
    q_level = c_info["question_specificity"]
    if q_level == "none":
        print("hint_ctc: no question found — ctc_specificity should be 0–2")
    elif q_level == "generic":
        print("hint_ctc: short/generic question — ctc_specificity likely 3–5; a specific memory-surfacing question scores 6–10")
    elif q_level == "medium":
        print("hint_ctc: decent question length — ctc_specificity likely 5–7; check it forces a concrete recall, not just an opinion")
    else:
        print("hint_ctc: specific question markers detected — ctc_specificity likely 7–10")
    if reps:
        print(f"hint_middle: {len(reps)} consecutive sentence pair(s) with >40% word overlap — check for restating rather than advancing")


if __name__ == "__main__":
    main()
