"""Check the language-model summaries against 32 fixed sessions (docs/models/07_parts_not_trained.md, section 7).

    ANTHROPIC_API_KEY=... python -m scripts.summary_eval            # from backend/; 32 requests, a few cents

Every case goes through the same checks the app uses (numbers only from the facts, each text in its language, the
length). Run it after every change to the prompt or the model and keep the pass rate at 100 %. Read a few texts too:
the checks cannot see tone, a diagnosis, or advice that is not in the facts.
"""
import itertools
import sys

from app.core.config import settings
from app.services import llm_summary

EXERCISES = [
    ({"en": "Mini squat", "ar": "قرفصاء خفيفة"}, 100, [("Not deep enough", "نزول غير كافٍ", "Go a little deeper.",
                                                       "انزل أعمق قليلًا.")]),
    ({"en": "Shoulder abduction", "ar": "رفع الذراع جانبًا"}, 150,
     [("Shrugging", "رفع الكتف", "Keep your shoulder down.", "أبقِ كتفك منخفضًا.")]),
    ({"en": "Knee extension", "ar": "مدّ الركبة"}, 170, [("Incomplete extension", "مدّ غير كامل",
                                                         "Straighten your knee fully.", "مدّ ركبتك بالكامل.")]),
    ({"en": "Elbow flexion", "ar": "ثني المرفق"}, 40, [("Too fast", "سريع جدًا", "Move slowly, about 2 seconds up.",
                                                       "تحرّك ببطء، نحو ثانيتين للأعلى.")]),
]
# (status, reps, correct, best angle as a share of the target, mistake reps)
SHAPES = [("completed", 10, 10, 1.0, 0), ("completed", 20, 14, 0.9, 6), ("stopped", 6, 3, 0.8, 3),
          ("completed", 12, 0, 0.6, 12)]


def cases():
    for (names, target, mistakes), (status, total, correct, share, wrong) in itertools.product(EXERCISES, SHAPES):
        label_en, label_ar, advice_en, advice_ar = mistakes[0]
        ms = [{"en": f"{label_en}: {advice_en}", "ar": f"{label_ar}: {advice_ar}", "reps": wrong}] if wrong else []
        for with_angle in (True, False):
            best = round(target * share) if with_angle else None
            yield llm_summary.facts(names, status, total, correct, best, target if with_angle else None, ms)


def main() -> int:
    if not llm_summary.enabled():
        print("Set ANTHROPIC_API_KEY first.")
        return 2
    failed = 0
    all_cases = list(cases())
    for i, f in enumerate(all_cases, 1):
        texts = llm_summary.call_model(f)
        problem = "no answer" if texts is None else llm_summary.check(f, texts)
        failed += problem is not None
        print(f"{i:2d}. {f['exercise']['en']}, {f['status']}, {f['reps_correct']}/{f['reps_done']}: "
              f"{problem or 'ok'}")
        if texts and (problem or i % 8 == 1):
            print("    en:", texts.get("en"), "\n    ar:", texts.get("ar"))
    print(f"\n{len(all_cases) - failed} of {len(all_cases)} pass ({settings.summary_model}, "
          f"{llm_summary.PROMPT_VERSION})")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
