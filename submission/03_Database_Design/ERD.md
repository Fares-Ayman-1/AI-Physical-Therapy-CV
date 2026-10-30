# ERD (Mermaid)

The logical data model of `schema.sql`, drawn by GitHub from the code below. It is generated from the
database catalog by `_build/erd.js`, like `erd.svg` / `erd.png`. Solid line = required foreign key,
dashed line = optional one. The full explanation is in [Database_Design.md](Database_Design.md).

```mermaid
erDiagram
    users {
        bigint id PK
        text email
        text password_hash
        text role
        text full_name
        text preferred_language
        boolean is_active
        timestamptz created_at
        timestamptz last_login_at
    }
    patient_profiles {
        bigint user_id PK, FK
        text user_role FK
        bigint therapist_id FK
        text therapist_role FK
        date date_of_birth
        text phone
        text condition
        text affected_side
        boolean voice_enabled
        text voice_speed
        text text_size
        time reminder_time
        timestamptz created_at
    }
    auth_tokens {
        bigint id PK
        bigint user_id FK
        text purpose
        text token_hash
        bigint created_by FK
        timestamptz created_at
        timestamptz expires_at
        timestamptz used_at
    }
    consents {
        bigint id PK
        bigint user_id FK
        text consent_type
        text notice_version
        timestamptz accepted_at
        timestamptz withdrawn_at
    }
    therapist_notes {
        bigint id PK
        bigint patient_id FK
        bigint author_id FK
        bigint session_id FK
        text body
        timestamptz created_at
    }
    plans {
        bigint id PK
        bigint patient_id FK
        bigint created_by FK
        date start_date
        smallint weeks
        text status
        timestamptz published_at
        timestamptz created_at
        timestamptz updated_at
    }
    plan_exercises {
        bigint id PK
        bigint plan_id FK
        smallint week_no
        bigint exercise_id FK
        text side
        smallint sets
        smallint reps
        numeric target_angle
        smallint days_per_week
        smallint rest_seconds
        text progression_rule
        smallint sort_order
    }
    sessions {
        bigint id PK
        bigint plan_exercise_id FK
        timestamptz started_at
        timestamptz ended_at
        text status
        smallint reps_total
        smallint reps_correct
        numeric best_angle
        numeric score
        numeric avg_fps
        integer rules_version
        text model_version
        timestamptz received_at
    }
    rep_results {
        bigint id PK
        bigint session_id FK
        smallint set_no
        smallint rep_no
        numeric start_angle
        numeric peak_angle
        numeric rom
        integer duration_ms
        boolean is_correct
        numeric quality
    }
    rep_errors {
        bigint rep_result_id PK, FK
        bigint exercise_error_id PK, FK
    }
    pain_logs {
        bigint session_id PK, FK
        smallint pain
        text note
        timestamptz logged_at
    }
    session_summaries {
        bigint session_id PK, FK
        text lang PK
        text body
        text generated_by
        timestamptz generated_at
    }
    alert_rules {
        bigint id PK
        text code
        text name
        text description
        text severity
        jsonb params
        boolean is_active
        timestamptz updated_at
    }
    alerts {
        bigint id PK
        bigint patient_id FK
        bigint rule_id FK
        bigint session_id FK
        text message
        timestamptz created_at
        timestamptz resolved_at
        bigint resolved_by FK
        text resolution_note
    }
    exercises {
        bigint id PK
        text code
        text camera_view
        text measured_joint
        numeric default_target_angle
        text demo_video_url
        jsonb rules
        integer rules_version
        boolean is_active
        timestamptz created_at
        timestamptz updated_at
    }
    exercise_translations {
        bigint exercise_id PK, FK
        text lang PK
        text name
        text purpose
        text[] muscles
        text[] steps
        text setup_hint
    }
    exercise_errors {
        bigint id PK
        bigint exercise_id FK
        text code
        text dimension
        numeric weight
    }
    exercise_error_translations {
        bigint exercise_error_id PK, FK
        text lang PK
        text label
        text message
    }
    sessions |o..o{ alerts : "session_id"
    users |o..o{ alerts : "resolved_by"
    patient_profiles ||--o{ alerts : "patient_id"
    alert_rules ||--o{ alerts : "rule_id"
    users ||--o{ auth_tokens : "user_id"
    users |o..o{ auth_tokens : "created_by"
    users ||--o{ consents : "user_id"
    exercise_errors ||--o{ exercise_error_translations : "exercise_error_id"
    exercises ||--o{ exercise_errors : "exercise_id"
    exercises ||--o{ exercise_translations : "exercise_id"
    sessions ||--o| pain_logs : "session_id"
    users ||--o| patient_profiles : "user_id"
    users ||--o{ patient_profiles : "therapist_id"
    plans ||--o{ plan_exercises : "plan_id"
    exercises ||--o{ plan_exercises : "exercise_id"
    patient_profiles ||--o{ plans : "patient_id"
    users ||--o{ plans : "created_by"
    rep_results ||--o{ rep_errors : "rep_result_id"
    exercise_errors ||--o{ rep_errors : "exercise_error_id"
    sessions ||--o{ rep_results : "session_id"
    sessions ||--o{ session_summaries : "session_id"
    plan_exercises ||--o{ sessions : "plan_exercise_id"
    patient_profiles ||--o{ therapist_notes : "patient_id"
    users ||--o{ therapist_notes : "author_id"
    sessions |o..o{ therapist_notes : "session_id"
```
