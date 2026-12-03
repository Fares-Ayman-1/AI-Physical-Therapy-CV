# Addendum: AI fields per repetition

*Added on 28 November 2026 (project week 8). The design above is unchanged; this page records what the
built app added to it.*

Since this design, the web app was built, put online and given the AI models of Part 5, which run in the
patient's browser once per finished repetition. The `rep_results` table (section 6.10) now has four AI
columns: `quality` was in the design already, and three were added by the migration `0007_ai_rep_fields`.

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| quality | numeric(5,2) | no | 0–100 | model A's form score (100 = looks like a correct rep); filled since 13 November 2026 |
| ai_exercise | text, at most 32 characters | no | one of the 7 classes of model B | the exercise the rep looks like: squat, sit_to_stand, shoulder_abduction, shoulder_flexion, elbow_flexion, knee_extension or other |
| ai_exercise_p | numeric(4,3) | no | 0–1; set together with ai_exercise | model B's probability for that exercise |
| confidence | numeric(4,3) | no | 0–1 | model E: how normal the movement looks for the planned exercise (low = unusual) |

New CHECK constraints: `ai_exercise IN (...)` with the 7 classes; `ai_exercise_p BETWEEN 0 AND 1`;
`confidence BETWEEN 0 AND 1`; and `(ai_exercise IS NULL) = (ai_exercise_p IS NULL)`, so a recognised
exercise always comes with its probability.

**How the backend uses them.** The columns are filled only for sessions recorded with the AI models (their
`model_version` names the model bundle, for example `models-2026-11-28`); older sessions keep them empty.
The session report returns `quality` to the patient and the physiotherapist, but `ai_exercise`,
`ai_exercise_p` and `confidence` **only to the physiotherapist**: on phone videos these two models are not
yet reliable enough to show to patients (Part 5, section 8). The `abnormal_movement` alert rule, which will
read `confidence`, stays switched off.
