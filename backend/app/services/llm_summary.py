"""Session summaries written by a language model (Claude), in English and Arabic, after the session is saved.

Never in the live loop: the browser has already judged every rep. Only the session's numbers and the exercise's own
texts go to the model, never a name, an id or a date. Every answer is checked before it is used (every number must
come from the facts, each text in its own language, a sensible length); if the model is off, slow, refuses, or fails
a check, the template text is used instead (docs/models/07_parts_not_trained.md, section 7).
"""
import json
import logging
import re

import anthropic

from app.core.config import settings

log = logging.getLogger(__name__)

PROMPT_VERSION = "summary-prompt-v1"

SYSTEM = """You write the short note a patient reads after one home physiotherapy exercise.
You get the facts of the session as JSON and write the note twice: in English ("en") and in Modern Standard Arabic \
that an Egyptian patient reads easily ("ar"). Both say the same thing.

Rules:
- Use only the facts given. Do not guess anything else about the patient or the session.
- 2 to 4 short sentences per language, plain everyday words, warm and encouraging, speaking to the patient as "you".
- Say how many reps were done and how many were correct.
- If best_angle and target_angle are given, compare them (reached, close to, or below the target).
- If mistakes are given, name the most frequent one as the thing to work on next time, using the given wording.
- If status is "stopped", say kindly that the session ended early.
- No diagnosis, no medical advice, no new exercises, no promises about recovery.
- Write every number with Western digits (0-9), exactly as in the facts. Do not write any other number.
- End both texts with: tell your physiotherapist if the pain goes up."""

SCHEMA = {
    "type": "object",
    "properties": {"en": {"type": "string"}, "ar": {"type": "string"}},
    "required": ["en", "ar"],
    "additionalProperties": False,
}

ARABIC = re.compile(r"[؀-ۿ]")
ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
NUMBER = re.compile(r"\d+(?:\.\d+)?")
MIN_CHARS, MAX_CHARS = 40, 700

_client: anthropic.Anthropic | None = None


def enabled() -> bool:
    return bool(settings.anthropic_api_key)


def version() -> str:
    return f"{settings.summary_model} · {PROMPT_VERSION}"


def facts(names: dict, status: str, total: int, correct: int, best, target, mistakes: list[dict]) -> dict:
    """What the model may see: numbers and the exercise's texts only. mistakes: [{"en", "ar", "reps"}], most first."""
    out = {"exercise": {"en": names["en"], "ar": names["ar"]}, "status": status,
           "reps_done": total, "reps_correct": correct, "reps_with_a_mistake": total - correct}
    if best is not None:
        out["best_angle"] = round(float(best))
    if best is not None and target is not None:
        out["target_angle"] = round(float(target))
    out["mistakes"] = [{"en": m["en"], "ar": m["ar"], "reps": m["reps"]} for m in mistakes[:3]]
    return out


def _allowed_numbers(f: dict) -> set[str]:
    nums = {str(f["reps_done"]), str(f["reps_correct"]), str(f["reps_with_a_mistake"])}
    for key in ("best_angle", "target_angle"):
        if key in f:
            nums.add(str(f[key]))
    nums |= {str(m["reps"]) for m in f["mistakes"]}
    # numbers inside the exercise's own texts (for example "90 degrees" in a mistake's wording)
    texts = [f["exercise"]["en"], f["exercise"]["ar"]] + [m[lang] for m in f["mistakes"] for lang in ("en", "ar")]
    for t in texts:
        nums |= set(NUMBER.findall(t.translate(ARABIC_DIGITS)))
    return nums


def check(f: dict, texts: dict) -> str | None:
    """Why the model's texts cannot be used, or None when they pass every check."""
    allowed = _allowed_numbers(f)
    for lang in ("en", "ar"):
        text = texts.get(lang)
        if not isinstance(text, str):
            return f"{lang}: missing"
        if not MIN_CHARS <= len(text) <= MAX_CHARS:
            return f"{lang}: length {len(text)}"
        has_arabic = bool(ARABIC.search(text))
        if has_arabic != (lang == "ar"):
            return f"{lang}: wrong language"
        extra = set(NUMBER.findall(text.translate(ARABIC_DIGITS))) - allowed
        if extra:
            return f"{lang}: numbers not in the facts {sorted(extra)}"
    return None


def call_model(f: dict) -> dict | None:
    """One request to Claude; the parsed {"en", "ar"} or None. Tests replace this function."""
    global _client
    if _client is None:
        _client = anthropic.Anthropic(api_key=settings.anthropic_api_key, timeout=settings.summary_timeout_seconds,
                                      max_retries=1)
    try:
        response = _client.messages.create(
            model=settings.summary_model,
            max_tokens=2000,
            system=SYSTEM,
            messages=[{"role": "user", "content": json.dumps(f, ensure_ascii=False, sort_keys=True)}],
            output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        )
    except anthropic.APIConnectionError as e:          # includes timeouts
        log.warning("summary model unreachable: %s", e)
        return None
    except anthropic.RateLimitError:
        log.warning("summary model rate-limited")
        return None
    except anthropic.APIStatusError as e:
        log.warning("summary model error %s: %s", e.status_code, getattr(e, "type", ""))
        return None
    if response.stop_reason != "end_turn":
        log.warning("summary model stopped: %s", response.stop_reason)
        return None
    text = next((b.text for b in response.content if b.type == "text"), None)
    try:
        return json.loads(text) if text else None
    except json.JSONDecodeError:
        return None


def write(f: dict, template: dict, template_version: str) -> tuple[dict, str]:
    """(texts by language, generated_by): the model's texts when on and they pass the checks, else the template."""
    if not enabled():
        return template, template_version
    texts = call_model(f)
    if texts is None:
        return template, template_version
    problem = check(f, texts)
    if problem:
        log.warning("summary model text rejected: %s", problem)
        return template, template_version
    return {"en": texts["en"].strip(), "ar": texts["ar"].strip()}, version()
