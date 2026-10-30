# Database Design

This part describes the database of the AI Physical Therapy web platform: what it stores, how the tables
connect, the rules that keep the data correct, and how the design was tested. The backend is not built yet
(it is the next phase). This design is what the FastAPI backend will be built on.

| File in this folder | What it is |
|------------------|------------------------------------------------------------------|
| `Database_Design.pdf` / `.docx` / `.md` | this document |
| `schema.sql` | the PostgreSQL schema: 18 tables, 2 views, keys, constraints, indexes, comments |
| `seed.sql` | fictional sample data (the people and numbers of the UI/UX designs) |
| `queries.sql` | one query per screen (Today, session report, progress, dashboard, patients, alerts) |
| `checks.sql` | 13 tests that try to write bad data and pass only if the database refuses it |
| `erd_conceptual.png` | conceptual ERD (entities and relationships) |
| `erd_people_plans.png`, `erd_sessions_monitoring.png`, `erd_library.png` | logical ERD in three readable parts |
| `erd.svg` / `erd.png` | the whole logical ERD on one sheet (zoom in) |
| `ERD.md` | the same ERD as a Mermaid diagram, which GitHub draws |

## 1. Purpose and scope

The database keeps everything the patient and physiotherapist portals need:

- **accounts** of patients and physiotherapists;
- the **exercise library** (the knowledge base of exercises, mistakes and feedback messages);
- **rehabilitation plans**, week by week;
- the **results of every session**: repetitions, angles, mistakes, score and pain;
- **alerts** and the therapist's **notes**.

What it does **not** store:

> **No video, image or raw body points of a patient are ever stored.** The camera picture is processed in
> the patient's browser (MediaPipe). Only numbers and short texts reach the server: angles, repetitions,
> mistakes, scores and the pain score. This is the project's main privacy promise, and the schema has no
> column that could hold a picture.

The training datasets of the machine-learning part (UI-PRMD, KIMORE and the others) are **not** in this
database. They live in the data pipeline's files.

| Choice | Value | Why |
|------------|-----------------------------|--------------------------------------------------|
| Database | **PostgreSQL** (16 or newer) | the proposal (§6) and the technical guide (ch. 26); strong constraints, `jsonb`, partial indexes |
| Access from the backend | SQLAlchemy models + Alembic migrations, inside FastAPI | the same language as the ML team; safe schema changes |
| Keys | `bigint generated always as identity` | simple, fast joins; natural keys (e-mail, exercise code, rule code) are `UNIQUE` |
| Fixed lists | `text` + `CHECK (… in (…))` | adding a value is a one-line migration (PostgreSQL enum types are harder to change) |
| Time | `timestamptz` for moments, `date` for calendar days | stored in UTC, shown in the user's time zone (Cairo) |
| Bilingual text | one row per language (`lang` = `ar` / `en`) | Arabic and English are both required; no `name_ar` / `name_en` column pairs |

**Tested on:** PostgreSQL 18.6, running as PGlite (PostgreSQL compiled to WebAssembly) through
`_build/db_check.js`. Section 11 shows the results.

## 2. From requirements to tables

The proposal (§6.2) lists the core data model. The technical guide (ch. 26) turns it into 9 tables. The
screens of the UI/UX design (Part 4) add the fields each screen needs. The table below shows where every
table comes from.

| Proposal entity / need | Table(s) | Source |
|----------------------|----------------------------|------------------------------------------|
| User (patient / physiotherapist) | `users` | proposal §6.2, guide ch. 26, sign-in screen S2 |
| Patient profile | `patient_profiles` | proposal §6.2; fields from "Add patient" T3 and Settings P9 |
| Exercise (rules, target angles, demo video) | `exercises`, `exercise_translations` | proposal §6.2; exercise guide P3; the prototype's exercise files |
| Mistakes and feedback messages | `exercise_errors`, `exercise_error_translations` | prototype exercise files; session report T5; "most mistakes" on T1 |
| Rehabilitation plan | `plans` | proposal §6.2; plan builder T6 |
| Plan exercise (sets, reps, target ROM, frequency) | `plan_exercises` | proposal §4.2 ("week-by-week plans"); T6 week tabs |
| Session | `sessions` | proposal §6.2; live session P5, summary P7 |
| Repetition result (angles, ROM, correct flag, errors) | `rep_results`, `rep_errors` | proposal §6.2; T5 repetition table |
| Pain log | `pain_logs` | proposal §4.1; pain check P6 |
| Alert | `alerts`, `alert_rules` | proposal §4.2; guide ch. 27 (five example rules); alerts T7 |
| **added:** invitation and password-reset links | `auth_tokens` | T3 ("the patient receives an invitation link"); open questions Q1, Q11 |
| **added:** consent record | `consents` | welcome screen P1; Egypt's Law 151/2020 on personal data |
| **added:** written session summary | `session_summaries` | P7 "Your summary" and "Read in Arabic" |
| **added:** therapist notes | `therapist_notes` | patient profile "Notes" tab (T4), "Add note" on T5 |

## 3. Conceptual ERD

![Conceptual ERD: the 18 tables and how they relate. Colours: blue = people and access, amber = plans, green = sessions and results, red = monitoring, grey = exercise library.](erd_conceptual.png "w=165")

**How to read the lines (crow's foot notation).** The symbol next to a table says how many rows of *that*
table take part in the relationship.

| Symbol next to a table | Meaning |
|------------|------------------------------------------|
| two short bars | exactly one |
| one bar and a circle | zero or one |
| a crow's foot (three prongs) and a circle | zero, one or many |
| solid line / dashed line | required foreign key / optional foreign key |

**The main chain, in words:**

- A **physiotherapist** treats many **patients**. Each patient has exactly one treating physiotherapist.
- A patient has **plans** (at most one *active*). A plan has many **plan exercises**: one row per exercise
  per week.
- Each plan exercise is done in many **sessions**. A session has many **repetition results** and at most
  one **pain log**.
- A repetition can have several **mistakes**, and a mistake type appears in many repetitions. This
  many-to-many link is the `rep_errors` table.
- The **exercise library** (exercises, their mistakes, and the texts in Arabic and English) is shared by
  all plans.
- **Alerts** belong to a patient, are raised by an **alert rule**, and may point to the session that
  triggered them.

## 4. Logical ERD

The logical ERD shows every column with its type. **PK** = primary key, **FK** = foreign key, **UQ** =
unique. **Bold** columns are required (`NOT NULL`). The word on each line is the foreign-key column. Grey
boxes are tables drawn in another part. The whole model on one sheet is `erd.svg` (vector, zoom in) and
`erd.png`.

![Logical ERD, part 1: people, access and plans.](erd_people_plans.png "w=150")

![Logical ERD, part 2: sessions, results and monitoring.](erd_sessions_monitoring.png "w=160")

![Logical ERD, part 3: the exercise library.](erd_library.png "w=165")

## 5. Relationships and cardinality

| Parent | Child | Cardinality | Foreign key | When the parent is deleted |
|------------|---------------|---------|---------------------|-------------------------------|
| users | patient_profiles | 1 : 0..1 | `user_id` (also the PK) | profile deleted (cascade) |
| users (therapist) | patient_profiles | 1 : 0..n | `therapist_id` | refused while the therapist has patients (restrict) |
| users | auth_tokens | 1 : 0..n | `user_id` | tokens deleted |
| users | consents | 1 : 0..n | `user_id` | consents deleted |
| patient_profiles | plans | 1 : 0..n | `patient_id` | plans deleted |
| users (therapist) | plans | 1 : 0..n | `created_by` | refused (restrict) |
| plans | plan_exercises | 1 : 0..n | `plan_id` | rows deleted |
| exercises | plan_exercises | 1 : 0..n | `exercise_id` | refused while any plan uses the exercise |
| plan_exercises | sessions | 1 : 0..n | `plan_exercise_id` | refused while sessions exist (history is kept) |
| sessions | rep_results | 1 : 0..n | `session_id` | repetitions deleted |
| rep_results ↔ exercise_errors | rep_errors | n : m | `rep_result_id`, `exercise_error_id` | link deleted / refused |
| sessions | pain_logs | 1 : 0..1 | `session_id` (also the PK) | deleted |
| sessions | session_summaries | 1 : 0..2 | `session_id` (+ `lang`) | deleted |
| exercises | exercise_translations | 1 : 0..2 | `exercise_id` (+ `lang`) | deleted |
| exercises | exercise_errors | 1 : 0..n | `exercise_id` | deleted |
| exercise_errors | exercise_error_translations | 1 : 0..2 | `exercise_error_id` (+ `lang`) | deleted |
| patient_profiles | alerts | 1 : 0..n | `patient_id` | deleted |
| alert_rules | alerts | 1 : 0..n | `rule_id` | refused (restrict) |
| sessions | alerts | 0..1 : 0..n | `session_id` (optional) | link cleared (set null) |
| users | alerts | 0..1 : 0..n | `resolved_by` (optional) | link cleared |
| patient_profiles | therapist_notes | 1 : 0..n | `patient_id` | deleted |
| users | therapist_notes | 1 : 0..n | `author_id` | refused (restrict) |

## 6. Data dictionary

"Req." = required (`NOT NULL`). Every `id` is `bigint generated always as identity`. Every `created_at` /
`updated_at` defaults to `now()`.

### 6.1 users: everyone who signs in

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| id | bigint | yes | PK | |
| email | text | yes | unique, case-insensitive (`lower(email)`) | login name |
| password_hash | text | no | | argon2 / bcrypt hash; empty until an invited user sets a password |
| role | text | yes | `patient` or `therapist`; `UNIQUE (id, role)` | one login page, two roles |
| full_name | text | yes | not blank | shown in greetings and lists |
| preferred_language | text | yes | `ar` or `en` | interface, voice and summaries |
| is_active | boolean | yes | default true | an account can be switched off without deleting data |
| created_at, last_login_at | timestamptz | yes / no | | |

### 6.2 patient_profiles: one row per patient

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| user_id | bigint | yes | PK; FK → users | the patient's account |
| user_role | text | yes | always `patient`; FK (user_id, user_role) → users (id, role) | lets the database itself check the role |
| therapist_id | bigint | yes | FK → users | the treating physiotherapist |
| therapist_role | text | yes | always `therapist`; FK (therapist_id, therapist_role) → users (id, role) | the same check for the therapist |
| date_of_birth | date | no | after 1900 | age on the profile (T4) |
| phone | text | no | | optional (T3) |
| condition | text | yes | | e.g. "ACL reconstruction" |
| affected_side | text | yes | `left`, `right`, `both` | default side of new plan rows |
| voice_enabled, voice_speed | boolean, text | yes | speed: `slow`, `normal`, `fast` | Settings (P9) |
| text_size | text | yes | `normal`, `large`, `extra_large` | Settings (P9) |
| reminder_time | time | no | | empty = no reminder; how reminders are sent is open (Q9) |

### 6.3 auth_tokens: one-time e-mail links

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| id | bigint | yes | PK | |
| user_id | bigint | yes | FK → users | whose link it is |
| purpose | text | yes | `invitation` or `password_reset` | |
| token_hash | text | yes | unique | SHA-256 of the token; the token itself is never stored |
| created_by | bigint | no | FK → users | the therapist who sent the invitation |
| created_at, expires_at, used_at | timestamptz | yes, yes, no | expires after it is created; used once | |

### 6.4 consents: what each user agreed to

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| id | bigint | yes | PK | |
| user_id | bigint | yes | FK → users | |
| consent_type | text | yes | `data_sharing` or `privacy_notice` | the two boxes of the welcome screen (P1) |
| notice_version | text | yes | unique per user and type | which version of the text was accepted |
| accepted_at, withdrawn_at | timestamptz | yes, no | withdrawn after accepted | |

### 6.5 exercises: the exercise library

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| id | bigint | yes | PK | |
| code | text | yes | unique, lower-case (`squat`) | same name as the knowledge-base file `prototype/exercises/<code>.json` |
| camera_view | text | yes | `front` or `side` | where the patient puts the phone (P4) |
| measured_joint | text | yes | `elbow`, `shoulder`, `hip`, `knee`, `trunk` | the main angle |
| default_target_angle | numeric(5,1) | no | 0–180° | proposed target for new plans |
| demo_video_url | text | no | | demo video of the guide (P3) |
| rules | jsonb | yes | | angles, thresholds and states used by the live session; **examples until a physiotherapist confirms them** |
| rules_version | integer | yes | > 0 | stored with every session, so old results stay explainable |
| is_active | boolean | yes | | hides an exercise from the plan builder without deleting it |

### 6.6 exercise_translations: guide texts per language

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| exercise_id, lang | bigint, text | yes | PK (exercise_id, lang); lang `ar` / `en` | |
| name | text | yes | | "Mini squat" / "قرفصاء خفيفة" |
| purpose | text | no | | "Why this exercise" |
| muscles | text[] | yes | default empty | chips "Muscles worked" |
| steps | text[] | yes | default empty | numbered steps "How to do it" |
| setup_hint | text | no | | camera placement sentence (P4) |

### 6.7 exercise_errors and exercise_error_translations: the mistakes each exercise can detect

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| exercise_errors.id | bigint | yes | PK | |
| exercise_id | bigint | yes | FK → exercises; unique with code | |
| code | text | yes | | `incomplete_rom`, `trunk_lean`, `too_fast`, … |
| dimension | text | yes | `completeness`, `alignment`, `stability`, `tempo` | quality group shown on T5 |
| weight | numeric(4,1) | yes | > 0 | points lost in the score |
| *translations:* exercise_error_id, lang | bigint, text | yes | PK (exercise_error_id, lang) | |
| *translations:* label | text | yes | | short name for reports: "Not deep enough" |
| *translations:* message | text | yes | | live feedback: "Go a little deeper." / "انزل أعمق قليلًا." |

### 6.8 plans and plan_exercises: the week-by-week plan

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| plans.id | bigint | yes | PK | |
| patient_id | bigint | yes | FK → patient_profiles | |
| created_by | bigint | yes | FK → users | the physiotherapist who wrote it |
| start_date | date | yes | | week 1 starts on this day |
| weeks | smallint | yes | 1–52 | "Length 8 weeks" |
| status | text | yes | `draft`, `active`, `completed`, `archived`; **one active plan per patient** (partial unique index) | |
| published_at | timestamptz | no | required when active or completed | "Publish to patient" |
| plan_exercises.id | bigint | yes | PK | |
| plan_id | bigint | yes | FK → plans | |
| week_no | smallint | yes | ≥ 1; unique with plan, exercise and side | the week tab of the plan builder |
| exercise_id | bigint | yes | FK → exercises | |
| side | text | yes | `left`, `right`, `both` | |
| sets, reps | smallint | yes | 1–10, 1–50 | |
| target_angle | numeric(5,1) | no | 0–180° | empty for exercises without an angle target (sit-to-stand) |
| days_per_week | smallint | yes | 1–7 | |
| rest_seconds | smallint | yes | 0–600, default 60 | rest between sets |
| progression_rule | text | no | | one sentence for now; its final format is open (Q5) |
| sort_order | smallint | yes | | order on the Today screen |

### 6.9 sessions: one exercise done by a patient

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| id | bigint | yes | PK | |
| plan_exercise_id | bigint | yes | FK → plan_exercises | gives the patient, the week and the exercise |
| started_at, ended_at | timestamptz | yes | end ≥ start | duration "10 min" |
| status | text | yes | `completed` or `stopped_early` | |
| reps_total, reps_correct | smallint | yes | ≥ 0, correct ≤ total | "20 · 17 correct" (stored on purpose, see §7) |
| best_angle | numeric(5,1) | no | 0–180° | "Best angle 105°" |
| score | numeric(5,2) | yes | 0–100 | weighted score, shown as "accuracy 89%" |
| avg_fps | numeric(5,1) | no | > 0 | frames per second on the patient's device (to check the 20 FPS target) |
| rules_version, model_version | integer, text | yes, no | | which rules / model judged the session |
| received_at | timestamptz | yes | | when the server got it |

### 6.10 rep_results and rep_errors: every repetition

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| rep_results.id | bigint | yes | PK | |
| session_id | bigint | yes | FK → sessions; unique with set and rep number | |
| set_no, rep_no | smallint | yes | ≥ 1 | rep 15 of the report = set 2, rep 5 |
| start_angle, peak_angle | numeric(5,1) | yes | 0–180° | |
| rom | numeric(5,1) | — | **computed by the database**: `abs(peak_angle − start_angle)` | range of motion (proposal §5.1) |
| duration_ms | integer | yes | > 0 | used for "too fast" |
| is_correct | boolean | yes | | green or red square on P7 |
| quality | numeric(5,2) | no | 0–100 | ML quality score, empty until the model exists |
| rep_errors (rep_result_id, exercise_error_id) | bigint, bigint | yes | PK of both; FKs | which mistakes happened in which repetition |

### 6.11 pain_logs and session_summaries

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| pain_logs.session_id | bigint | yes | PK and FK → sessions (one per session) | |
| pain | smallint | yes | 0–10 | the pain check (P6); 7 or more shows the stop message |
| note | text | no | | "Anything to tell your physiotherapist?" |
| logged_at | timestamptz | yes | | |
| session_summaries (session_id, lang) | bigint, text | yes | PK; FK → sessions | |
| body | text | yes | | the plain-language summary (P7) |
| generated_by, generated_at | text, timestamptz | yes | | template or language-model version that wrote it |

### 6.12 alert_rules, alerts and therapist_notes

| Column | Type | Req. | Rule | Meaning |
|---------|-------------|----|----------------------|---------------------------------|
| alert_rules.id | bigint | yes | PK | |
| code | text | yes | unique | `high_pain`, `performance_drop`, `missed_sessions`, `getting_worse`, `abnormal_movement` |
| name, description | text | yes | | "High pain", "Pain 7/10 or more in two sessions in a row" |
| severity | text | yes | `high` or `medium` | red or amber on T1 / T7 |
| params | jsonb | yes | | thresholds, e.g. `{"min_pain": 7, "sessions_in_a_row": 2}` (**examples**) |
| is_active | boolean | yes | | |
| alerts.id | bigint | yes | PK | |
| patient_id, rule_id | bigint | yes | FKs; **one open alert per patient and rule** | |
| session_id | bigint | no | FK → sessions | the session that triggered it (none for missed sessions) |
| message | text | yes | | "Pain 7/10 and 8/10 in two sessions in a row (sit-to-stand)" |
| created_at, resolved_at | timestamptz | yes, no | open = `resolved_at` is empty | |
| resolved_by, resolution_note | bigint, text | no | an open alert has no resolver | "Mark resolved" on T7 |
| therapist_notes.id | bigint | yes | PK | |
| patient_id, author_id | bigint | yes | FKs | |
| session_id | bigint | no | FK → sessions | a note about one session (T5 "Add note") |
| body | text | yes | not blank | |

### 6.13 Views

| View | What it returns | Used by |
|------------|-------------------------------------------|----------------------|
| `v_sessions` | every session with its patient, therapist, plan week, exercise code, minutes, target and pain | progress charts, dashboard, patient list |
| `v_open_alerts` | unresolved alerts with the rule, severity, patient name and treating therapist | dashboard "Needs your attention", alerts page |

## 7. Normalization

The schema is in **third normal form (3NF)**:

- **1NF.** Every column holds one value. Repeating facts are their own rows:
  - a repetition's mistakes are rows of `rep_errors`, not a list in one column (the guide's first sketch
    had a free-text `errors` column);
  - every Arabic or English text is a row in a `…_translations` or `session_summaries` table, so there
    are no `name_ar` / `name_en` column pairs.
- **2NF.** Every non-key column depends on the whole key. The tables with a composite key
  (`exercise_translations`, `exercise_error_translations`, `session_summaries`, `rep_errors`) hold only
  facts about that exact pair, such as the name *in that language*.
- **3NF.** Non-key columns do not depend on other non-key columns:
  - a session does not repeat its patient or exercise: both come from `plan_exercise_id`;
  - an alert does not store its severity: it comes from the rule;
  - an alert has no `status` column: open means `resolved_at` is empty;
  - `rom` is not typed in: the database computes it from the two angles.

**Deliberate exceptions, and why they are safe:**

| Exception | Why | Why it cannot go wrong |
|-------------------|----------------------------|--------------------------------------|
| `sessions.reps_total`, `reps_correct`, `best_angle` repeat facts of `rep_results` | every dashboard, list and chart reads them; counting thousands of repetitions each time is wasteful | a session is written **once**, when the browser sends it, and never edited; `CHECK (reps_correct <= reps_total)` |
| `muscles` and `steps` are `text[]` lists | they are display text, always read and written as a whole, never searched or joined | they belong to one exercise in one language; nothing else depends on them |
| `exercises.rules` and `alert_rules.params` are `jsonb` | the live session and the alert job read the whole rule set at once; its shape differs per exercise | versioned by `rules_version`, which is saved with every session |
| `patient_profiles.user_role` / `therapist_role` are constant columns | they let a foreign key check the user's role | `CHECK` keeps them constant; they never need updating |

## 8. Integrity rules

### 8.1 Enforced by the database

| Rule | How |
|------------------------------------------|------------------------------------------|
| An e-mail is used once, whatever the letter case | unique index on `lower(email)` |
| A patient profile belongs to a user with the patient role; the treating therapist has the therapist role | composite foreign keys to `users (id, role)` |
| A patient has at most one active plan | partial unique index `plans (patient_id) where status = 'active'` |
| An active or completed plan has been published | `CHECK` |
| One plan row per plan, week, exercise and side | `UNIQUE` |
| A repetition is stored once per session, set and number | `UNIQUE (session_id, set_no, rep_no)` |
| Angles 0–180°, pain 0–10, scores 0–100, sets 1–10, reps 1–50, days 1–7 | `CHECK` |
| Correct reps ≤ total reps; a session ends after it starts | `CHECK` |
| One pain score per session | `pain_logs` primary key = `session_id` |
| One open alert per patient and rule | partial unique index `where resolved_at is null` |
| An exercise, alert rule or plan row that is in use cannot be deleted | `ON DELETE RESTRICT` |
| Range of motion is always `peak − start` | generated column |

`checks.sql` tries to break each of these rules. The database refused all 13 attempts (section 11).

### 8.2 Enforced by the backend (FastAPI)

These rules need data from other rows, or the logged-in user, so the API checks them:

| Rule | Where |
|------------------------------------------|------------------------------------------|
| A physiotherapist reads and writes only their own patients; a patient only their own data | every query is filtered by the user id in the login token (JWT). PostgreSQL row-level security can be added as a second wall |
| `week_no` is not larger than the plan's `weeks` | plan builder endpoint |
| A repetition's mistake belongs to the session's exercise | `POST /sessions` validation |
| A session is saved for the patient's own active plan | `POST /sessions` |
| Alerts are raised by the alert job, following `alert_rules` | background worker (Redis queue, guide ch. 26) |

## 9. Indexes

Primary keys and `UNIQUE` constraints create their own indexes. These are added for the screens' queries:

| Index | Columns | Used by |
|-------------------------|-------------------------------|------------------------------------|
| `users_email_key` | `lower(email)`, unique | sign in |
| `patient_profiles_therapist_idx` | `therapist_id` | therapist's patient list (T2), dashboard (T1) |
| `plans_patient_idx`, `plans_one_active_per_patient` | `patient_id` | Today (P2), plan builder (T6) |
| `plan_exercises_exercise_idx` | `exercise_id` | "exercises with the most mistakes" (T1) |
| `sessions_plan_exercise_idx` | `plan_exercise_id, started_at` | progress charts (P8, T4), last session |
| `sessions_started_idx` | `started_at` | "sessions today", recent sessions (T1) |
| `rep_errors_error_idx` | `exercise_error_id` | mistake statistics (T1) |
| `alerts_open_idx`, `alerts_one_open_per_rule` | `patient_id` where open | alert badge and lists (T1, T7) |
| `therapist_notes_patient_idx` | `patient_id, created_at` | Notes tab (T4) |
| `auth_tokens_user_idx` | `user_id, purpose` | invitation and reset links |

## 10. Security and privacy

- **No pictures.** Only numbers are stored (section 1).
- **Passwords and links.** Passwords are stored as argon2 or bcrypt hashes. E-mail links are stored as a
  SHA-256 hash, expire, and work once.
- **Who sees what.** Physiotherapists see only their own patients; patients see only their own data (8.2).
  `checks.sql` and the last query of `queries.sql` show the data split between two therapists.
- **Consent.** Each consent is saved with the version of the text and can be withdrawn (P1, P9). Egypt's
  Personal Data Protection Law (151/2020) treats health data as sensitive data. The consent and privacy
  text itself still has to be written (open question Q15 of Part 4).
- **Deleting a patient's data.** Deleting the user removes the profile, the consents and the links.
  Sessions are protected by `ON DELETE RESTRICT` on `plan_exercises`, so a careless plan edit cannot erase
  history. Deleting everything is therefore an explicit job: sessions first, then plans, then the user,
  in one transaction. "Download my data" (P9) is a read of the same tables.
- **Backups.** Daily database backups with point-in-time recovery from the hosting provider. Secrets are
  kept in environment variables, never in Git.

## 11. Sample data and test results

`seed.sql` loads **fictional** sample data: the people and numbers of the UI/UX designs, so every query can
be compared with a screen.

- Dr. Salma Adel and her six patients;
- a second physiotherapist with one patient;
- six exercises with their mistakes in Arabic and English;
- 21 sessions with 400 repetitions;
- the five example alert rules and five alerts (four open).

"Today" in the sample is Wednesday 28 October 2026.

**How it was tested:** `node _build/db_check.js` loads `schema.sql`, `seed.sql`, `checks.sql` and
`queries.sql` into a fresh PostgreSQL 18.6 (PGlite) and prints every result. It ran with no errors.

- 18 tables, 2 views;
- rows: users 9, plans 7, plan_exercises 74, sessions 21, rep_results 400, rep_errors 91, alerts 5.

**Integrity checks (`checks.sql`): 13 of 13 passed.**

- pain must be 0–10;
- one pain score per session;
- only a physiotherapist can be a patient's therapist;
- a patient profile needs a user with the patient role;
- e-mails are unique, whatever the letter case;
- one active plan per patient;
- an active or completed plan must have been published;
- a repetition is stored once;
- angles stay within 0–180°;
- correct reps cannot exceed the total;
- one open alert per patient and rule;
- `rom` cannot be typed in;
- an exercise used by a plan cannot be deleted.

**Selected query results**, which match the screens of Part 4:

Session report (P7 / T5): Ahmed Mahmoud, the proposal's example session (§4.3).

| exercise | started | minutes | reps | correct | wrong | best angle | target | accuracy | pain |
|---|---|---|---|---|---|---|---|---|---|
| Knee extension | 2026-10-28 08:42 | 10 | 20 | 17 | 3 | 105.0 | 110.0 | 89% | 3 |

Its repetitions (T5). The three wrong reps are rep 7 and rep 12 (incomplete extension, 96° and 98°) and
rep 15 (moving too fast, 0.9 s). The mistakes query returns "Incomplete extension 2, completeness" and
"Moving too fast 1, tempo", as on the screen.

Progress per plan week (P8 / T4): knee extension, best angle 87° → 105°, +18° since week 1.

| week | best angle | target | average accuracy | average pain | sessions |
|---|---|---|---|---|---|
| 1 | 87.0 | 110.0 | 73 | 4.0 | 2 |
| 2 | 96.0 | 110.0 | 79 | 3.0 | 2 |
| 3 | 103.0 | 110.0 | 85 | 2.5 | 2 |
| 4 | 105.0 | 110.0 | 89 | 3.0 | 1 |

Open alerts of Dr. Salma Adel (T7), most severe first:

| patient | rule | severity | message |
|---|---|---|---|
| Omar Said | High pain | high | Pain 7/10 and 8/10 in two sessions in a row (sit-to-stand) |
| Laila Mostafa | Missed sessions | medium | No session for 3 planned days |
| Mariam Fathy | Performance drop | medium | Score 62%, 24% below last week's average (shoulder abduction) |
| Youssef Kamal | Getting worse | medium | Best elbow angle went down in 3 sessions in a row: 58°, 61°, 64° (target 50°) |

Dashboard (T1): 6 active patients, 2 sessions today, 4 open alerts. Dr. Karim Nabil's patient list
returns only his own patient, Nour Hassan.

> **Not reproduced on purpose.** The dashboard mockup shows "12 active patients" and adherence percentages.
> The sample holds only the six patients who are named in the designs, and the adherence formula is still
> to be agreed. The query results above are what the database returns for that sample.

## 12. How the backend will use it

- **Migrations.** `schema.sql` becomes the first Alembic migration. From then on, every change is a new
  migration, never a manual edit of the live database.
- **Models.** One SQLAlchemy model per table, with the same names, so the code reads like this document.
- **Main endpoints** (technical guide ch. 26) and the tables they touch:

| Endpoint | Tables |
|----------------------|------------------------------------------------|
| `POST /auth/login` | users |
| `GET /me/today` | plans, plan_exercises, exercises, exercise_translations, sessions |
| `POST /sessions` | sessions, rep_results, rep_errors (one transaction; the browser sends numbers only) |
| `POST /sessions/{id}/pain` | pain_logs, and the alert job (alerts) |
| `GET /patients` | patient_profiles, users, v_sessions, v_open_alerts |
| `POST /plans` | plans, plan_exercises |
| `GET /patients/{id}/progress` | v_sessions |
| `GET /alerts` | v_open_alerts, alerts |

## 13. Open points

These depend on open questions of the UI/UX design (Part 4, section 8). The schema can grow without
breaking:

| Open question | Effect on the database |
|------------------------------|--------------------------------------------------|
| Q2: an **admin** role to manage therapists and edit the exercise library? | add `admin` to the role list; no new table |
| Q5: final format of **progression rules** | `progression_rule` text → structured columns (metric, threshold, step) |
| Q9: **reminders** by e-mail, push or WhatsApp | a `notifications` table (who, channel, when, sent_at) |
| Q10: **messages** between therapist and patient | a `messages` table; not planned now |
| A third language | add it to the `lang` lists (`CHECK`), or move to a `languages` table |
| Audit log (who read which patient's data) | an append-only `audit_log` table, if the clinic or the law requires it |
| Data retention period and hosting region | to decide with the team and a legal adviser |
