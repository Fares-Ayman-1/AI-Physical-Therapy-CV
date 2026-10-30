-- =====================================================================================================
-- AI Physical Therapy — database schema (PostgreSQL 16 or newer)
-- Part 3 of the DEPI submission. Load order: schema.sql, then seed.sql (fictional sample data), then
-- queries.sql (one query per screen).
--
-- Conventions
--   * keys: bigint identity columns; natural keys (email, exercise code, rule code) are UNIQUE;
--   * times: timestamptz (stored in UTC, shown in the user's time zone); calendar days: date;
--   * fixed lists: text + CHECK instead of enum types, so a new value is a one-line migration;
--   * jsonb only for rule parameters that the application reads as a whole;
--   * every bilingual text (Arabic + English) is a row per language, never a column per language;
--   * no video, image or raw pose data of a patient is ever stored: only numbers (angles, reps,
--     scores, pain) and short texts.
-- =====================================================================================================

begin;

-- -----------------------------------------------------------------------------------------------------
-- 1. People and access
-- -----------------------------------------------------------------------------------------------------

create table users (
    id                 bigint generated always as identity primary key,
    email              text        not null,
    password_hash      text,                    -- argon2/bcrypt hash; null until an invited user sets a password
    role               text        not null check (role in ('patient', 'therapist')),
    full_name          text        not null check (length(trim(full_name)) > 0),
    preferred_language text        not null check (preferred_language in ('ar', 'en')),
    is_active          boolean     not null default true,
    created_at         timestamptz not null default now(),
    last_login_at      timestamptz,
    unique (id, role)                            -- lets other tables require a given role (see patient_profiles)
);
create unique index users_email_key on users (lower(email));
comment on table users is 'Everyone who signs in: patients and physiotherapists (one login page, two roles).';

create table patient_profiles (
    user_id        bigint      primary key,
    user_role      text        not null default 'patient'   check (user_role = 'patient'),
    therapist_id   bigint      not null,
    therapist_role text        not null default 'therapist' check (therapist_role = 'therapist'),
    date_of_birth  date        check (date_of_birth > date '1900-01-01'),
    phone          text,
    condition      text        not null,        -- free text from the therapist, e.g. 'ACL reconstruction'
    affected_side  text        not null check (affected_side in ('left', 'right', 'both')),
    voice_enabled  boolean     not null default true,
    voice_speed    text        not null default 'normal' check (voice_speed in ('slow', 'normal', 'fast')),
    text_size      text        not null default 'normal' check (text_size in ('normal', 'large', 'extra_large')),
    reminder_time  time,                        -- null = no reminder; how reminders are sent is open (Q9)
    created_at     timestamptz not null default now(),
    foreign key (user_id, user_role)           references users (id, role) on delete cascade,
    foreign key (therapist_id, therapist_role) references users (id, role) on delete restrict
);
create index patient_profiles_therapist_idx on patient_profiles (therapist_id);
comment on table patient_profiles is 'One row per patient: clinical context, the treating physiotherapist and app settings. The two role columns make the database itself check that user_id is a patient and therapist_id a physiotherapist.';

create table auth_tokens (
    id         bigint generated always as identity primary key,
    user_id    bigint      not null references users (id) on delete cascade,
    purpose    text        not null check (purpose in ('invitation', 'password_reset')),
    token_hash text        not null unique,     -- SHA-256 of the link token; the token itself is never stored
    created_by bigint      references users (id) on delete set null,
    created_at timestamptz not null default now(),
    expires_at timestamptz not null,
    used_at    timestamptz,
    check (expires_at > created_at),
    check (used_at is null or used_at >= created_at)
);
create index auth_tokens_user_idx on auth_tokens (user_id, purpose);
comment on table auth_tokens is 'One-time e-mail links: the invitation a therapist sends to a new patient, and password resets.';

create table consents (
    id             bigint generated always as identity primary key,
    user_id        bigint      not null references users (id) on delete cascade,
    consent_type   text        not null check (consent_type in ('data_sharing', 'privacy_notice')),
    notice_version text        not null,        -- which text the user agreed to, e.g. '2026-10'
    accepted_at    timestamptz not null default now(),
    withdrawn_at   timestamptz,
    check (withdrawn_at is null or withdrawn_at >= accepted_at),
    unique (user_id, consent_type, notice_version)
);
comment on table consents is 'The two consent boxes of the welcome screen, with the version of the text (Egypt Law 151/2020 treats health data as sensitive).';

-- -----------------------------------------------------------------------------------------------------
-- 2. Exercise library (the knowledge base)
-- -----------------------------------------------------------------------------------------------------

create table exercises (
    id                   bigint generated always as identity primary key,
    code                 text         not null unique check (code ~ '^[a-z][a-z0-9_]*$'),
    camera_view          text         not null check (camera_view in ('front', 'side')),
    measured_joint       text         not null check (measured_joint in ('elbow', 'shoulder', 'hip', 'knee', 'trunk')),
    default_target_angle numeric(5,1) check (default_target_angle between 0 and 180),
    demo_video_url       text,
    rules                jsonb        not null,  -- angles, thresholds and states of the exercise file (prototype/exercises/<code>.json)
    rules_version        integer      not null default 1 check (rules_version > 0),
    is_active            boolean      not null default true,
    created_at           timestamptz  not null default now(),
    updated_at           timestamptz  not null default now()
);
comment on table exercises is 'The exercises a therapist can prescribe. rules holds the example thresholds, which a physiotherapist must confirm.';

create table exercise_translations (
    exercise_id bigint not null references exercises (id) on delete cascade,
    lang        text   not null check (lang in ('ar', 'en')),
    name        text   not null,
    purpose     text,
    muscles     text[] not null default '{}',   -- display chips, e.g. {Quadriceps,Glutes}
    steps       text[] not null default '{}',   -- numbered steps of the exercise guide
    setup_hint  text,                            -- camera placement shown on the setup screen
    primary key (exercise_id, lang)
);
comment on table exercise_translations is 'Exercise guide texts, one row per language.';

create table exercise_errors (
    id          bigint generated always as identity primary key,
    exercise_id bigint       not null references exercises (id) on delete cascade,
    code        text         not null,           -- 'incomplete_rom', 'trunk_lean', 'too_fast', ...
    dimension   text         not null check (dimension in ('completeness', 'alignment', 'stability', 'tempo')),
    weight      numeric(4,1) not null check (weight > 0),
    unique (exercise_id, code)
);
comment on table exercise_errors is 'The mistakes each exercise can detect, with their score weight.';

create table exercise_error_translations (
    exercise_error_id bigint not null references exercise_errors (id) on delete cascade,
    lang              text   not null check (lang in ('ar', 'en')),
    label             text   not null,           -- short name for reports: 'Not deep enough'
    message           text   not null,           -- live feedback: 'Go a little deeper.'
    primary key (exercise_error_id, lang)
);
comment on table exercise_error_translations is 'Names and live feedback messages of each mistake, one row per language.';

-- -----------------------------------------------------------------------------------------------------
-- 3. Rehabilitation plans
-- -----------------------------------------------------------------------------------------------------

create table plans (
    id           bigint generated always as identity primary key,
    patient_id   bigint      not null references patient_profiles (user_id) on delete cascade,
    created_by   bigint      not null references users (id) on delete restrict,
    start_date   date        not null,
    weeks        smallint    not null check (weeks between 1 and 52),
    status       text        not null default 'draft' check (status in ('draft', 'active', 'completed', 'archived')),
    published_at timestamptz,
    created_at   timestamptz not null default now(),
    updated_at   timestamptz not null default now(),
    check (status not in ('active', 'completed') or published_at is not null)
);
create index plans_patient_idx on plans (patient_id);
create unique index plans_one_active_per_patient on plans (patient_id) where status = 'active';
comment on table plans is 'A week-by-week rehabilitation plan. A patient has at most one active plan.';

create table plan_exercises (
    id               bigint generated always as identity primary key,
    plan_id          bigint       not null references plans (id) on delete cascade,
    week_no          smallint     not null check (week_no >= 1),
    exercise_id      bigint       not null references exercises (id) on delete restrict,
    side             text         not null check (side in ('left', 'right', 'both')),
    sets             smallint     not null check (sets between 1 and 10),
    reps             smallint     not null check (reps between 1 and 50),
    target_angle     numeric(5,1) check (target_angle between 0 and 180),  -- null when the exercise has no angle target
    days_per_week    smallint     not null check (days_per_week between 1 and 7),
    rest_seconds     smallint     not null default 60 check (rest_seconds between 0 and 600),
    progression_rule text,                        -- one editable sentence for now (open question Q5)
    sort_order       smallint     not null default 1,
    unique (plan_id, week_no, exercise_id, side)
);
create index plan_exercises_exercise_idx on plan_exercises (exercise_id);
comment on table plan_exercises is 'One exercise in one week of a plan: sets, reps, target angle, days per week, rest and progression.';

-- -----------------------------------------------------------------------------------------------------
-- 4. Sessions and results (sent by the browser after each exercise: numbers only)
-- -----------------------------------------------------------------------------------------------------

create table sessions (
    id               bigint generated always as identity primary key,
    plan_exercise_id bigint       not null references plan_exercises (id) on delete restrict,
    started_at       timestamptz  not null,
    ended_at         timestamptz  not null,
    status           text         not null default 'completed' check (status in ('completed', 'stopped_early')),
    reps_total       smallint     not null check (reps_total >= 0),
    reps_correct     smallint     not null check (reps_correct >= 0),
    best_angle       numeric(5,1) check (best_angle between 0 and 180),
    score            numeric(5,2) not null check (score between 0 and 100),  -- weighted session score, shown as "accuracy"
    avg_fps          numeric(5,1) check (avg_fps > 0),
    rules_version    integer      not null,
    model_version    text,                        -- null while only rules are used
    received_at      timestamptz  not null default now(),
    check (ended_at >= started_at),
    check (reps_correct <= reps_total)
);
create index sessions_plan_exercise_idx on sessions (plan_exercise_id, started_at);
create index sessions_started_idx on sessions (started_at);
comment on table sessions is 'One exercise done by a patient. reps_total, reps_correct and best_angle repeat facts of rep_results on purpose (written once, read by every dashboard).';

create table rep_results (
    id          bigint generated always as identity primary key,
    session_id  bigint       not null references sessions (id) on delete cascade,
    set_no      smallint     not null check (set_no >= 1),
    rep_no      smallint     not null check (rep_no >= 1),
    start_angle numeric(5,1) not null check (start_angle between 0 and 180),
    peak_angle  numeric(5,1) not null check (peak_angle between 0 and 180),
    rom         numeric(5,1) generated always as (abs(peak_angle - start_angle)) stored,
    duration_ms integer      not null check (duration_ms > 0),
    is_correct  boolean      not null,
    quality     numeric(5,2) check (quality between 0 and 100),  -- ML quality score; null until the model exists
    unique (session_id, set_no, rep_no)
);
comment on table rep_results is 'One repetition: angles, range of motion (computed by the database), duration and result.';

create table rep_errors (
    rep_result_id     bigint not null references rep_results (id) on delete cascade,
    exercise_error_id bigint not null references exercise_errors (id) on delete restrict,
    primary key (rep_result_id, exercise_error_id)
);
create index rep_errors_error_idx on rep_errors (exercise_error_id);
comment on table rep_errors is 'Which mistakes were found in which repetition (many-to-many).';

create table pain_logs (
    session_id bigint      primary key references sessions (id) on delete cascade,
    pain       smallint    not null check (pain between 0 and 10),
    note       text,
    logged_at  timestamptz not null default now()
);
comment on table pain_logs is 'The 0-10 pain score after each session (one per session).';

create table session_summaries (
    session_id   bigint      not null references sessions (id) on delete cascade,
    lang         text        not null check (lang in ('ar', 'en')),
    body         text        not null,
    generated_by text        not null,        -- template or language-model version that wrote it
    generated_at timestamptz not null default now(),
    primary key (session_id, lang)
);
comment on table session_summaries is 'The plain-language summary written from the numbers after a session, per language.';

-- -----------------------------------------------------------------------------------------------------
-- 5. Monitoring
-- -----------------------------------------------------------------------------------------------------

create table alert_rules (
    id          bigint generated always as identity primary key,
    code        text        not null unique,
    name        text        not null,
    description text        not null,
    severity    text        not null check (severity in ('high', 'medium')),
    params      jsonb       not null,          -- e.g. {"min_pain": 7, "sessions_in_a_row": 2}
    is_active   boolean     not null default true,
    updated_at  timestamptz not null default now()
);
comment on table alert_rules is 'The rules that raise alerts. The thresholds are examples to be agreed with a physiotherapist.';

create table alerts (
    id              bigint generated always as identity primary key,
    patient_id      bigint      not null references patient_profiles (user_id) on delete cascade,
    rule_id         bigint      not null references alert_rules (id) on delete restrict,
    session_id      bigint      references sessions (id) on delete set null,  -- none for "missed sessions"
    message         text        not null,
    created_at      timestamptz not null default now(),
    resolved_at     timestamptz,
    resolved_by     bigint      references users (id) on delete set null,
    resolution_note text,
    check (resolved_at is not null or resolved_by is null),  -- an open alert has no resolver
    check (resolved_at is null or resolved_at >= created_at)
);
create index alerts_open_idx on alerts (patient_id) where resolved_at is null;
create unique index alerts_one_open_per_rule on alerts (patient_id, rule_id) where resolved_at is null;
comment on table alerts is 'Alerts for the physiotherapist. Open = resolved_at is null; the severity comes from the rule.';

create table therapist_notes (
    id         bigint generated always as identity primary key,
    patient_id bigint      not null references patient_profiles (user_id) on delete cascade,
    author_id  bigint      not null references users (id) on delete restrict,
    session_id bigint      references sessions (id) on delete set null,
    body       text        not null check (length(trim(body)) > 0),
    created_at timestamptz not null default now()
);
create index therapist_notes_patient_idx on therapist_notes (patient_id, created_at);
comment on table therapist_notes is 'Private notes of the physiotherapist about a patient or one session.';

-- -----------------------------------------------------------------------------------------------------
-- 6. Views used by the screens
-- -----------------------------------------------------------------------------------------------------

create view v_sessions as
select s.id               as session_id,
       p.patient_id,
       pp.therapist_id,
       p.id               as plan_id,
       pe.week_no,
       e.code             as exercise_code,
       s.started_at,
       round(extract(epoch from s.ended_at - s.started_at) / 60) as minutes,
       s.reps_total,
       s.reps_correct,
       s.best_angle,
       pe.target_angle,
       s.score,
       pl.pain
from sessions s
join plan_exercises pe   on pe.id = s.plan_exercise_id
join plans p             on p.id = pe.plan_id
join patient_profiles pp on pp.user_id = p.patient_id
join exercises e         on e.id = pe.exercise_id
left join pain_logs pl   on pl.session_id = s.id;
comment on view v_sessions is 'Every session with its patient, therapist, week, exercise and pain score.';

create view v_open_alerts as
select a.id as alert_id, a.patient_id, pp.therapist_id, u.full_name as patient_name,
       r.code as rule_code, r.name as rule_name, r.severity, a.message, a.created_at
from alerts a
join alert_rules r       on r.id = a.rule_id
join patient_profiles pp on pp.user_id = a.patient_id
join users u             on u.id = a.patient_id
where a.resolved_at is null;
comment on view v_open_alerts is 'Alerts not resolved yet, with the rule and the treating therapist.';

commit;
