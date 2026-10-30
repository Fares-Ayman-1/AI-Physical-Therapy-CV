-- =====================================================================================================
-- AI Physical Therapy — one query per screen (run after schema.sql and seed.sql)
-- In the app, the user id comes from the login token and "today" is current_date. Here they are fixed
-- in a params CTE so the results can be compared with the screens of Part 4 (today = 28 Oct 2026,
-- patient 2 = Ahmed Mahmoud, therapist 1 = Dr. Salma Adel). Every query starts with "-- [screen]".
-- =====================================================================================================

set time zone 'Africa/Cairo';

-- [P2 Today] The patient's exercises for today, from the current week of the active plan.
with params as (select date '2026-10-28' as today, 2::bigint as patient_id)
select t.name                         as exercise,
       pe.sets || ' x ' || pe.reps    as sets_reps,
       pe.target_angle                as target,
       e.camera_view                  as camera,
       coalesce(round(done.score) || '%', 'not started') as today
from params
join users u                  on u.id = params.patient_id
join plans p                  on p.patient_id = params.patient_id and p.status = 'active'
join plan_exercises pe        on pe.plan_id = p.id and pe.week_no = (params.today - p.start_date) / 7 + 1
join exercises e              on e.id = pe.exercise_id
join exercise_translations t  on t.exercise_id = e.id and t.lang = u.preferred_language
left join lateral (select s.score from sessions s
                   where s.plan_exercise_id = pe.id and s.started_at::date = params.today
                   order by s.started_at desc limit 1) done on true
order by pe.sort_order;

-- [P7 / T5 Session report] Summary of one session (the proposal's example report).
select t.name as exercise, s.started_at, round(extract(epoch from s.ended_at - s.started_at) / 60) as minutes,
       s.reps_total, s.reps_correct, s.reps_total - s.reps_correct as reps_wrong,
       s.best_angle, pe.target_angle, round(s.score) || '%' as accuracy, pl.pain
from sessions s
join plan_exercises pe       on pe.id = s.plan_exercise_id
join exercise_translations t on t.exercise_id = pe.exercise_id and t.lang = 'en'
left join pain_logs pl       on pl.session_id = s.id
where s.id = 7;

-- [T5 Repetitions] Every repetition of the session, numbered 1-20 across the sets, with its mistakes.
select row_number() over (order by r.set_no, r.rep_no) as rep,
       r.peak_angle, round(r.duration_ms / 1000.0, 1) as seconds,
       case when r.is_correct then 'Good' else string_agg(tr.label, ', ') end as result
from rep_results r
left join rep_errors re                   on re.rep_result_id = r.id
left join exercise_error_translations tr  on tr.exercise_error_id = re.exercise_error_id and tr.lang = 'en'
where r.session_id = 7
group by r.id
order by r.set_no, r.rep_no;

-- [P7 / T5 Mistakes] Count of each mistake in the session.
select tr.label as mistake, ee.dimension, count(*) as reps
from rep_results r
join rep_errors re                   on re.rep_result_id = r.id
join exercise_errors ee              on ee.id = re.exercise_error_id
join exercise_error_translations tr  on tr.exercise_error_id = ee.id and tr.lang = 'en'
where r.session_id = 7
group by tr.label, ee.dimension
order by reps desc;

-- [P8 / T4 Progress] Best angle, accuracy and pain per plan week, for one exercise of the patient.
select v.week_no, max(v.best_angle) as best_angle, max(v.target_angle) as target,
       round(avg(v.score)) as avg_accuracy, round(avg(v.pain), 1) as avg_pain, count(*) as sessions
from v_sessions v
where v.patient_id = 2 and v.exercise_code = 'knee_extension'
group by v.week_no
order by v.week_no;

-- [T1 Dashboard KPIs] For one physiotherapist.
with params as (select date '2026-10-28' as today, 1::bigint as therapist_id)
select (select count(*) from patient_profiles pp join plans p on p.patient_id = pp.user_id and p.status = 'active'
        where pp.therapist_id = params.therapist_id)                                  as active_patients,
       (select count(*) from v_sessions v
        where v.therapist_id = params.therapist_id and v.started_at::date = params.today) as sessions_today,
       (select count(*) from v_open_alerts a where a.therapist_id = params.therapist_id) as open_alerts
from params;

-- [T1 Most mistakes] Share of reps with a mistake per exercise (last 30 days) and the most common one.
with params as (select date '2026-10-28' as today, 1::bigint as therapist_id),
reps as (
    select v.exercise_code, r.id as rep_id, r.is_correct
    from v_sessions v join rep_results r on r.session_id = v.session_id, params
    where v.therapist_id = params.therapist_id and v.started_at >= params.today - 30
),
top_error as (
    select distinct on (reps.exercise_code) reps.exercise_code, tr.label, count(*) as n
    from reps
    join rep_errors re on re.rep_result_id = reps.rep_id
    join exercise_error_translations tr on tr.exercise_error_id = re.exercise_error_id and tr.lang = 'en'
    group by reps.exercise_code, tr.label
    order by reps.exercise_code, count(*) desc, tr.label
)
select reps.exercise_code as exercise,
       round(100.0 * count(*) filter (where not reps.is_correct) / count(*)) || '%' as reps_with_mistakes,
       top_error.label as most_common
from reps left join top_error using (exercise_code)
group by reps.exercise_code, top_error.label
order by count(*) filter (where not reps.is_correct)::numeric / count(*) desc;

-- [T2 Patients] The therapist's patients: plan week, last session, recent accuracy, pain, open alerts.
with params as (select date '2026-10-28' as today, 1::bigint as therapist_id)
select u.full_name                                             as patient,
       pp.condition,
       ((params.today - p.start_date) / 7 + 1) || '/' || p.weeks as week,
       (select max(v.started_at)::date from v_sessions v where v.patient_id = u.id) as last_session,
       (select round(avg(x.score)) from (select v.score from v_sessions v where v.patient_id = u.id
                                          order by v.started_at desc limit 3) x)    as recent_accuracy,
       (select round(avg(x.pain), 1) from (select v.pain from v_sessions v where v.patient_id = u.id
                                           order by v.started_at desc limit 2) x)   as recent_pain,
       (select count(*) from v_open_alerts a where a.patient_id = u.id)              as open_alerts
from params
join patient_profiles pp on pp.therapist_id = params.therapist_id
join users u             on u.id = pp.user_id
join plans p             on p.patient_id = u.id and p.status = 'active'
order by open_alerts desc, patient;

-- [T4 Current plan] The plan rows of the current week for one patient.
with params as (select date '2026-10-28' as today, 2::bigint as patient_id)
select t.name as exercise, pe.sets || ' x ' || pe.reps as sets_reps, pe.target_angle as target,
       pe.days_per_week || ' days/week' as frequency, pe.rest_seconds as rest_s, pe.progression_rule
from params
join plans p                 on p.patient_id = params.patient_id and p.status = 'active'
join plan_exercises pe       on pe.plan_id = p.id and pe.week_no = (params.today - p.start_date) / 7 + 1
join exercise_translations t on t.exercise_id = pe.exercise_id and t.lang = 'en'
order by pe.sort_order;

-- [T7 Alerts] Open alerts of one physiotherapist, most severe first.
select patient_name, rule_name, severity, message, created_at
from v_open_alerts
where therapist_id = 1
order by severity = 'high' desc, created_at desc;

-- [Access] A physiotherapist sees only their own patients: Dr. Karim Nabil (id 8) gets one patient.
select u.full_name as patient
from patient_profiles pp join users u on u.id = pp.user_id
where pp.therapist_id = 8;
