"""The exercise library and the alert rules: reference data the app needs in every environment.

Squat, shoulder abduction and elbow flexion come from the prototype's knowledge base
(prototype/exercises/*.json); tests/test_seed.py checks that their thresholds, weights and messages stay equal.
Every threshold and weight is an EXAMPLE until a physiotherapist confirms it.
`rules` holds what the live session needs to count and judge reps; each mistake's detection settings sit in
rules["errors"], while its weight, quality group and texts are columns of exercise_errors.
"""

# (code, dimension, weight, detection settings, {lang: (label, live message)})
def _err(code, dimension, weight, detect, en, ar):
    return {"code": code, "dimension": dimension, "weight": weight, "detect": {"id": code, **detect},
            "texts": {"en": en, "ar": ar}}


TOO_FAST_TEXTS = (("Moving too fast", "Move more slowly."), ("حركة سريعة جدًا", "تحرّك ببطء أكثر."))

EXERCISES = [
    {
        # The angle is the inner hip-knee-ankle angle the camera measures: about 90° with the lower leg hanging,
        # 180° with the knee straight. Version 2: version 1 used 0° -> 110°, which a camera can never produce.
        "code": "knee_extension", "camera_view": "side", "measured_joint": "knee", "default_target_angle": 170,
        "is_active": True, "rules_version": 2,
        "rules": {"angle": {"points": ["hip", "knee", "ankle"], "label": "Knee"}, "direction": "increase",
                  "rest_angle": 90, "enter_angle": 115, "exit_angle": 100, "target_angle": 170, "rom_tolerance": 10,
                  "min_rep_seconds": 0.8, "required": ["hip", "knee", "ankle"]},
        "errors": [
            _err("incomplete_rom", "completeness", 10, {"type": "rom"},
                 ("Incomplete extension", "Straighten your knee fully."), ("مدّ غير كامل", "افرد ركبتك بالكامل.")),
            _err("too_fast", "tempo", 4, {"type": "too_fast", "min_seconds": 1.5}, *TOO_FAST_TEXTS),
        ],
        "texts": {
            "en": {"name": "Knee extension", "purpose": "Restores full straightening of the knee after surgery.",
                   "muscles": ["Quadriceps"],
                   "steps": ["Sit on a chair, side to the camera.", "Slowly straighten your knee as far as you can.",
                             "Hold for one second, then lower it slowly."],
                   "setup_hint": "Sit sideways to the camera. Your hip, knee and ankle must be visible."},
            "ar": {"name": "مدّ الركبة", "purpose": "يستعيد فرد الركبة بالكامل بعد الجراحة.",
                   "muscles": ["العضلة الرباعية"],
                   "steps": ["اجلس على كرسي وجانبك للكاميرا.", "افرد ركبتك ببطء قدر ما تستطيع.",
                             "اثبت ثانية واحدة ثم أنزلها ببطء."],
                   "setup_hint": "اجلس وجانبك للكاميرا. يجب أن تظهر الورك والركبة والكاحل."},
        },
    },
    {
        "code": "squat", "camera_view": "side", "measured_joint": "knee", "default_target_angle": 100,
        "is_active": True,
        "rules": {"angle": {"points": ["hip", "knee", "ankle"], "label": "Knee"}, "direction": "decrease",
                  "rest_angle": 170, "enter_angle": 140, "exit_angle": 160, "target_angle": 100, "rom_tolerance": 10,
                  "min_rep_seconds": 0.8, "required": ["shoulder", "hip", "knee", "ankle"]},
        "errors": [
            _err("incomplete_rom", "completeness", 10, {"type": "rom"},
                 ("Not deep enough", "Go a little deeper."), ("نزول غير كافٍ", "انزل أعمق قليلًا.")),
            _err("trunk_lean", "alignment", 8, {"type": "metric_max", "metric": "trunk_tilt", "threshold": 50},
                 ("Chest dropping forward", "Keep your chest up."),
                 ("ميل الصدر للأمام", "ارفع صدرك وحافظ على استقامة ظهرك.")),
            _err("too_fast", "tempo", 4, {"type": "too_fast", "min_seconds": 1.5}, *TOO_FAST_TEXTS),
        ],
        "texts": {
            "en": {"name": "Mini squat",
                   "purpose": "Builds strength in the thigh and hip muscles to support your new knee ligament.",
                   "muscles": ["Quadriceps", "Glutes", "Hamstrings"],
                   "steps": ["Stand sideways to the camera, feet hip-width apart.",
                             "Slowly bend your knees as if sitting back into a chair.",
                             "Stop when your knee reaches about 100°, keep your chest up.",
                             "Push through your heels to stand up straight."],
                   "setup_hint": "Stand sideways to the camera. Your whole body must be visible."},
            "ar": {"name": "قرفصاء خفيفة", "purpose": "تقوّي عضلات الفخذ والورك لتدعم الرباط الجديد في ركبتك.",
                   "muscles": ["العضلة الرباعية", "عضلات الأرداف", "العضلات الخلفية للفخذ"],
                   "steps": ["قف وجانبك للكاميرا والقدمان بعرض الورك.", "اثنِ ركبتيك ببطء كأنك تجلس على كرسي.",
                             "توقّف عندما تصل ركبتك إلى نحو 100°، وارفع صدرك.", "ادفع بكعبيك لتقف مستقيمًا."],
                   "setup_hint": "قف وجانبك للكاميرا. يجب أن يظهر جسمك كله."},
        },
    },
    {
        "code": "sit_to_stand", "camera_view": "front", "measured_joint": "hip", "default_target_angle": None,
        "is_active": True,
        "rules": {"angle": {"points": ["shoulder", "hip", "knee"], "label": "Hip"}, "direction": "increase",
                  "rest_angle": 95, "enter_angle": 120, "exit_angle": 105, "target_angle": None,
                  "min_rep_seconds": 0.8, "required": ["shoulder", "hip", "knee", "ankle"]},
        "errors": [
            _err("incomplete_rom", "completeness", 10, {"type": "rom"},
                 ("Not standing up fully", "Stand up fully."), ("وقوف غير كامل", "قف باستقامة كاملة.")),
            _err("too_fast", "tempo", 4, {"type": "too_fast", "min_seconds": 1.5}, *TOO_FAST_TEXTS),
        ],
        "texts": {
            "en": {"name": "Sit-to-stand", "purpose": "Practises standing up from a chair safely and with control.",
                   "muscles": ["Quadriceps", "Glutes"],
                   "steps": ["Sit on a firm chair facing the camera.",
                             "Lean forward slightly and stand up without using your hands.", "Sit down again slowly."],
                   "setup_hint": "Face the camera. Your whole body and the chair must be visible."},
            "ar": {"name": "الوقوف من الجلوس", "purpose": "تدريب على القيام من الكرسي بأمان وتحكّم.",
                   "muscles": ["العضلة الرباعية", "عضلات الأرداف"],
                   "steps": ["اجلس على كرسي ثابت ووجهك للكاميرا.", "مِل للأمام قليلًا وقف دون استخدام يديك.",
                             "اجلس مرة أخرى ببطء."],
                   "setup_hint": "واجه الكاميرا. يجب أن يظهر جسمك كله والكرسي."},
        },
    },
    {
        "code": "shoulder_abduction", "camera_view": "front", "measured_joint": "shoulder", "default_target_angle": 150,
        "is_active": True,
        "rules": {"angle": {"points": ["hip", "shoulder", "elbow"], "label": "Shoulder"}, "direction": "increase",
                  "rest_angle": 20, "enter_angle": 60, "exit_angle": 35, "target_angle": 150, "rom_tolerance": 10,
                  "min_rep_seconds": 0.8, "required": ["shoulder", "elbow", "hip"]},
        "errors": [
            _err("incomplete_rom", "completeness", 10, {"type": "rom"},
                 ("Arm not high enough", "Raise your arm a little higher."),
                 ("رفع غير كافٍ", "ارفع ذراعك أعلى قليلًا.")),
            _err("trunk_lean", "alignment", 8,
                 {"type": "metric_max", "metric": "trunk_tilt_change", "threshold": 10},
                 ("Leaning sideways", "Keep your body straight."),
                 ("ميل للجانب", "حافظ على استقامة جسمك ولا تمِل للجانب.")),
            _err("shoulder_shrug", "stability", 6,
                 {"type": "metric_max", "metric": "shoulder_elevation", "threshold": 0.35},
                 ("Shoulder shrug", "Relax your shoulder down."), ("رفع الكتف", "أرخِ كتفك إلى الأسفل.")),
            _err("too_fast", "tempo", 4, {"type": "too_fast", "min_seconds": 1.5}, *TOO_FAST_TEXTS),
        ],
        "texts": {
            "en": {"name": "Shoulder abduction", "purpose": "Brings back the sideways lift of the arm.",
                   "muscles": ["Deltoid", "Supraspinatus"],
                   "steps": ["Face the camera with your arms at your sides.",
                             "Raise the arm out to the side, thumb up.",
                             "Lower it slowly."],
                   "setup_hint": "Face the camera. Show your upper body and hips. Raise the arm to the side."},
            "ar": {"name": "رفع الذراع جانبًا", "purpose": "يستعيد رفع الذراع إلى الجانب.",
                   "muscles": ["العضلة الدالية", "فوق الشوكة"],
                   "steps": ["واجه الكاميرا وذراعاك بجانبك.", "ارفع الذراع إلى الجانب والإبهام لأعلى.", "أنزلها ببطء."],
                   "setup_hint": "واجه الكاميرا. أظهر الجزء العلوي من جسمك والوركين. ارفع الذراع إلى الجانب."},
        },
    },
    {
        "code": "forward_arm_raise", "camera_view": "side", "measured_joint": "shoulder", "default_target_angle": None,
        "is_active": False,  # planned: thresholds not written yet
        "rules": {"status": "planned"},
        "errors": [],
        "texts": {
            "en": {"name": "Forward arm raise", "purpose": "Planned exercise: lifting the arm forward.",
                   "muscles": ["Deltoid"], "steps": [], "setup_hint": None},
            "ar": {"name": "رفع الذراع للأمام", "purpose": "تمرين مخطط: رفع الذراع إلى الأمام.",
                   "muscles": ["العضلة الدالية"], "steps": [], "setup_hint": None},
        },
    },
    {
        "code": "elbow_flexion", "camera_view": "side", "measured_joint": "elbow", "default_target_angle": 50,
        "is_active": True,
        "rules": {"angle": {"points": ["shoulder", "elbow", "wrist"], "label": "Elbow"}, "direction": "decrease",
                  "rest_angle": 160, "enter_angle": 120, "exit_angle": 145, "target_angle": 50, "rom_tolerance": 10,
                  "min_rep_seconds": 0.8, "required": ["shoulder", "elbow", "wrist", "hip"]},
        "errors": [
            _err("incomplete_rom", "completeness", 10, {"type": "rom"},
                 ("Not bent enough", "Bend your elbow a little more."), ("ثني غير كافٍ", "اثنِ كوعك أكثر قليلًا.")),
            _err("upper_arm_drift", "alignment", 8,
                 {"type": "metric_max", "metric": "upper_arm_drift", "threshold": 25},
                 ("Upper arm moves", "Keep your upper arm still at your side."),
                 ("تحرّك الذراع العلوي", "ثبّت ذراعك العلوي بجانب جسمك.")),
            _err("body_swing", "stability", 6, {"type": "metric_max", "metric": "trunk_tilt_change", "threshold": 10},
                 ("Body swing", "Don't swing your body."), ("تأرجح الجسم", "لا تهزّ جسمك.")),
            _err("too_fast", "tempo", 4, {"type": "too_fast", "min_seconds": 1.5}, *TOO_FAST_TEXTS),
        ],
        "texts": {
            "en": {"name": "Elbow flexion", "purpose": "Restores bending of the elbow after a fracture.",
                   "muscles": ["Biceps", "Brachialis"],
                   "steps": ["Stand sideways with the working arm toward the camera.",
                             "Bend the elbow, keeping the upper arm still.", "Straighten it slowly."],
                   "setup_hint": "Stand sideways with the working arm toward the camera."},
            "ar": {"name": "ثني الكوع", "purpose": "يستعيد ثني الكوع بعد الكسر.",
                   "muscles": ["العضلة ذات الرأسين", "العضلة العضدية"],
                   "steps": ["قف وجانبك للكاميرا والذراع المتمرّنة نحوها.", "اثنِ الكوع مع تثبيت الذراع العلوي.",
                             "افرده ببطء."],
                   "setup_hint": "قف وجانبك للكاميرا والذراع المتمرّنة نحوها."},
        },
    },
]

# The five example rules of the technical guide, chapter 27.
ALERT_RULES = [
    {"code": "high_pain", "name": "High pain", "description": "Pain 7/10 or more in two sessions in a row",
     "severity": "high", "params": {"min_pain": 7, "sessions_in_a_row": 2}, "is_active": True},
    {"code": "performance_drop", "name": "Performance drop",
     "description": "Score more than 20% below last week's average", "severity": "medium",
     "params": {"drop_percent": 20}, "is_active": True},
    {"code": "missed_sessions", "name": "Missed sessions", "description": "No session for 3 planned days",
     "severity": "medium", "params": {"planned_days_missed": 3}, "is_active": True},
    {"code": "getting_worse", "name": "Getting worse", "description": "Best angle worse in 3 sessions in a row",
     "severity": "medium", "params": {"sessions_in_a_row": 3}, "is_active": True},
    {"code": "abnormal_movement", "name": "Abnormal movement",
     "description": "Many reps far outside the expected pattern (very low model confidence)", "severity": "medium",
     "params": {"min_share_of_reps": 0.5, "max_model_confidence": 0.2},
     "is_active": False},  # needs the ML model, which does not exist yet
]
