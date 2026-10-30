-- =====================================================================================================
-- AI Physical Therapy — sample data (run after schema.sql)
-- Every person, e-mail and number here is FICTIONAL. They are the sample data of the UI/UX designs
-- (Part 4), so the queries in queries.sql can be checked against the screens. "Today" in this data is
-- Wednesday 28 October 2026. Exercise thresholds are examples from the prototype's exercise files.
-- The password hashes are placeholders, not real hashes.
-- =====================================================================================================

begin;
set local time zone 'Africa/Cairo';

-- 1. People ------------------------------------------------------------------------------------------
insert into users (id, email, password_hash, role, full_name, preferred_language, created_at, last_login_at)
overriding system value values
 (1, 'salma.adel@example.com',     '$argon2id$placeholder', 'therapist', 'Dr. Salma Adel',   'en', '2026-09-01 09:00', '2026-10-28 08:00'),
 (2, 'ahmed.mahmoud@example.com',  '$argon2id$placeholder', 'patient',   'Ahmed Mahmoud',    'en', '2026-10-06 17:00', '2026-10-28 08:40'),
 (3, 'mariam.fathy@example.com',   '$argon2id$placeholder', 'patient',   'Mariam Fathy',     'ar', '2026-10-19 12:00', '2026-10-27 16:55'),
 (4, 'omar.said@example.com',      '$argon2id$placeholder', 'patient',   'Omar Said',        'ar', '2026-09-08 10:00', '2026-10-27 10:00'),
 (5, 'youssef.kamal@example.com',  '$argon2id$placeholder', 'patient',   'Youssef Kamal',    'en', '2026-09-22 11:00', '2026-10-26 19:00'),
 (6, 'laila.mostafa@example.com',  '$argon2id$placeholder', 'patient',   'Laila Mostafa',    'ar', '2026-10-13 14:00', '2026-10-24 18:00'),
 (7, 'hana.ibrahim@example.com',   '$argon2id$placeholder', 'patient',   'Hana Ibrahim',     'en', '2026-09-29 09:30', '2026-10-28 08:05'),
 -- a second physiotherapist with one patient, to show that each therapist sees only their own patients
 (8, 'karim.nabil@example.com',    '$argon2id$placeholder', 'therapist', 'Dr. Karim Nabil',  'ar', '2026-09-01 09:00', '2026-10-27 09:00'),
 (9, 'nour.hassan@example.com',    '$argon2id$placeholder', 'patient',   'Nour Hassan',      'ar', '2026-10-13 10:00', '2026-10-27 18:00');

insert into patient_profiles (user_id, therapist_id, date_of_birth, condition, affected_side, voice_speed, text_size, reminder_time) values
 (2, 1, '1992-03-14', 'ACL reconstruction',      'right', 'normal', 'large',  '18:00'),
 (3, 1, '1971-06-02', 'Frozen shoulder',         'left',  'slow',   'large',  '17:00'),
 (4, 1, '1958-11-20', 'Knee replacement',        'right', 'slow',   'extra_large', null),
 (5, 1, '1999-01-09', 'Elbow, after a fracture', 'right', 'normal', 'normal', '20:00'),
 (6, 1, '1985-08-30', 'Rotator cuff repair',     'right', 'normal', 'normal', null),
 (7, 1, '2001-04-17', 'Ankle sprain',            'right', 'normal', 'normal', '08:00'),
 (9, 8, '1990-12-05', 'Shoulder impingement',    'left',  'normal', 'normal', null);

insert into auth_tokens (user_id, purpose, token_hash, created_by, created_at, expires_at, used_at)
select u.id, 'invitation', md5('sample-invitation-' || u.id) || md5('salt-' || u.id),
       p.therapist_id, u.created_at, u.created_at + interval '7 days', u.created_at + interval '2 hours'
from users u join patient_profiles p on p.user_id = u.id;

insert into consents (user_id, consent_type, notice_version, accepted_at)
select u.id, t.consent_type, '2026-10', u.created_at + interval '2 hours'
from users u join patient_profiles p on p.user_id = u.id
cross join (values ('data_sharing'), ('privacy_notice')) t(consent_type);

-- 2. Exercise library ---------------------------------------------------------------------------------
insert into exercises (id, code, camera_view, measured_joint, default_target_angle, rules, is_active)
overriding system value values
 (1, 'knee_extension',     'side',  'knee',     110, '{"direction": "increase", "rest_angle": 0,   "enter_angle": 30,  "exit_angle": 15,  "target_angle": 110, "rom_tolerance": 10, "min_rep_seconds": 0.8, "required": ["hip", "knee", "ankle"]}', true),
 (2, 'squat',              'side',  'knee',     100, '{"direction": "decrease", "rest_angle": 170, "enter_angle": 140, "exit_angle": 160, "target_angle": 100, "rom_tolerance": 10, "min_rep_seconds": 0.8, "required": ["shoulder", "hip", "knee", "ankle"]}', true),
 (3, 'sit_to_stand',       'front', 'hip',      null, '{"direction": "increase", "rest_angle": 95,  "enter_angle": 120, "exit_angle": 105, "target_angle": null, "min_rep_seconds": 0.8, "required": ["shoulder", "hip", "knee", "ankle"]}', true),
 (4, 'shoulder_abduction', 'front', 'shoulder', 150, '{"direction": "increase", "rest_angle": 20,  "enter_angle": 60,  "exit_angle": 35,  "target_angle": 150, "rom_tolerance": 10, "min_rep_seconds": 0.8, "required": ["shoulder", "elbow", "hip"]}', true),
 (5, 'forward_arm_raise',  'side',  'shoulder', null, '{"status": "planned: thresholds not written yet"}', false),
 (6, 'elbow_flexion',      'side',  'elbow',    50,  '{"direction": "decrease", "rest_angle": 160, "enter_angle": 120, "exit_angle": 145, "target_angle": 50,  "rom_tolerance": 10, "min_rep_seconds": 0.8, "required": ["shoulder", "elbow", "wrist", "hip"]}', true);

insert into exercise_translations (exercise_id, lang, name, purpose, muscles, steps, setup_hint) values
 (1, 'en', 'Knee extension', 'Restores full straightening of the knee after surgery.', '{Quadriceps}',
  '{"Sit on a chair, side to the camera.","Slowly straighten your knee as far as you can.","Hold for one second, then lower it slowly."}',
  'Sit sideways to the camera. Your hip, knee and ankle must be visible.'),
 (1, 'ar', 'مدّ الركبة', 'يستعيد فرد الركبة بالكامل بعد الجراحة.', '{"العضلة الرباعية"}',
  '{"اجلس على كرسي وجانبك للكاميرا.","افرد ركبتك ببطء قدر ما تستطيع.","اثبت ثانية واحدة ثم أنزلها ببطء."}',
  'اجلس وجانبك للكاميرا. يجب أن تظهر الورك والركبة والكاحل.'),
 (2, 'en', 'Mini squat', 'Builds strength in the thigh and hip muscles to support your new knee ligament.',
  '{Quadriceps,Glutes,Hamstrings}',
  '{"Stand sideways to the camera, feet hip-width apart.","Slowly bend your knees as if sitting back into a chair.","Stop when your knee reaches about 100°, keep your chest up.","Push through your heels to stand up straight."}',
  'Stand sideways to the camera. Your whole body must be visible.'),
 (2, 'ar', 'قرفصاء خفيفة', 'تقوّي عضلات الفخذ والورك لتدعم الرباط الجديد في ركبتك.',
  '{"العضلة الرباعية","عضلات الأرداف","العضلات الخلفية للفخذ"}',
  '{"قف وجانبك للكاميرا والقدمان بعرض الورك.","اثنِ ركبتيك ببطء كأنك تجلس على كرسي.","توقّف عندما تصل ركبتك إلى نحو 100°، وارفع صدرك.","ادفع بكعبيك لتقف مستقيمًا."}',
  'قف وجانبك للكاميرا. يجب أن يظهر جسمك كله.'),
 (3, 'en', 'Sit-to-stand', 'Practises standing up from a chair safely and with control.', '{Quadriceps,Glutes}',
  '{"Sit on a firm chair facing the camera.","Lean forward slightly and stand up without using your hands.","Sit down again slowly."}',
  'Face the camera. Your whole body and the chair must be visible.'),
 (3, 'ar', 'الوقوف من الجلوس', 'تدريب على القيام من الكرسي بأمان وتحكّم.', '{"العضلة الرباعية","عضلات الأرداف"}',
  '{"اجلس على كرسي ثابت ووجهك للكاميرا.","مِل للأمام قليلًا وقف دون استخدام يديك.","اجلس مرة أخرى ببطء."}',
  'واجه الكاميرا. يجب أن يظهر جسمك كله والكرسي.'),
 (4, 'en', 'Shoulder abduction', 'Brings back the sideways lift of the arm.', '{Deltoid,Supraspinatus}',
  '{"Face the camera with your arms at your sides.","Raise the arm out to the side, thumb up.","Lower it slowly."}',
  'Face the camera. Show your upper body and hips. Raise the arm to the side.'),
 (4, 'ar', 'رفع الذراع جانبًا', 'يستعيد رفع الذراع إلى الجانب.', '{"العضلة الدالية","فوق الشوكة"}',
  '{"واجه الكاميرا وذراعاك بجانبك.","ارفع الذراع إلى الجانب والإبهام لأعلى.","أنزلها ببطء."}',
  'واجه الكاميرا. أظهر الجزء العلوي من جسمك والوركين. ارفع الذراع إلى الجانب.'),
 (5, 'en', 'Forward arm raise', 'Planned exercise: lifting the arm forward.', '{Deltoid}', '{}', null),
 (5, 'ar', 'رفع الذراع للأمام', 'تمرين مخطط: رفع الذراع إلى الأمام.', '{"العضلة الدالية"}', '{}', null),
 (6, 'en', 'Elbow flexion', 'Restores bending of the elbow after a fracture.', '{Biceps,Brachialis}',
  '{"Stand sideways with the working arm toward the camera.","Bend the elbow, keeping the upper arm still.","Straighten it slowly."}',
  'Stand sideways with the working arm toward the camera.'),
 (6, 'ar', 'ثني الكوع', 'يستعيد ثني الكوع بعد الكسر.', '{"العضلة ذات الرأسين","العضلة العضدية"}',
  '{"قف وجانبك للكاميرا والذراع المتمرّنة نحوها.","اثنِ الكوع مع تثبيت الذراع العلوي.","افرده ببطء."}',
  'قف وجانبك للكاميرا والذراع المتمرّنة نحوها.');

insert into exercise_errors (id, exercise_id, code, dimension, weight) overriding system value values
 (1, 1, 'incomplete_rom', 'completeness', 10), (2, 1, 'too_fast', 'tempo', 4),
 (3, 2, 'incomplete_rom', 'completeness', 10), (4, 2, 'trunk_lean', 'alignment', 8), (5, 2, 'too_fast', 'tempo', 4),
 (6, 3, 'incomplete_rom', 'completeness', 10), (7, 3, 'too_fast', 'tempo', 4),
 (8, 4, 'incomplete_rom', 'completeness', 10), (9, 4, 'trunk_lean', 'alignment', 8),
 (10, 4, 'shoulder_shrug', 'stability', 6), (11, 4, 'too_fast', 'tempo', 4),
 (12, 6, 'incomplete_rom', 'completeness', 10), (13, 6, 'upper_arm_drift', 'alignment', 8),
 (14, 6, 'body_swing', 'stability', 6), (15, 6, 'too_fast', 'tempo', 4);

insert into exercise_error_translations (exercise_error_id, lang, label, message) values
 (1, 'en', 'Incomplete extension', 'Straighten your knee fully.'),
 (1, 'ar', 'مدّ غير كامل', 'افرد ركبتك بالكامل.'),
 (2, 'en', 'Moving too fast', 'Move more slowly.'),            (2, 'ar', 'حركة سريعة جدًا', 'تحرّك ببطء أكثر.'),
 (3, 'en', 'Not deep enough', 'Go a little deeper.'),          (3, 'ar', 'نزول غير كافٍ', 'انزل أعمق قليلًا.'),
 (4, 'en', 'Chest dropping forward', 'Keep your chest up.'),   (4, 'ar', 'ميل الصدر للأمام', 'ارفع صدرك وحافظ على استقامة ظهرك.'),
 (5, 'en', 'Moving too fast', 'Move more slowly.'),            (5, 'ar', 'حركة سريعة جدًا', 'تحرّك ببطء أكثر.'),
 (6, 'en', 'Not standing up fully', 'Stand up fully.'),        (6, 'ar', 'وقوف غير كامل', 'قف باستقامة كاملة.'),
 (7, 'en', 'Moving too fast', 'Move more slowly.'),            (7, 'ar', 'حركة سريعة جدًا', 'تحرّك ببطء أكثر.'),
 (8, 'en', 'Arm not high enough', 'Raise your arm a little higher.'), (8, 'ar', 'رفع غير كافٍ', 'ارفع ذراعك أعلى قليلًا.'),
 (9, 'en', 'Leaning sideways', 'Keep your body straight.'),    (9, 'ar', 'ميل للجانب', 'حافظ على استقامة جسمك ولا تمِل للجانب.'),
 (10, 'en', 'Shoulder shrug', 'Relax your shoulder down.'),    (10, 'ar', 'رفع الكتف', 'أرخِ كتفك إلى الأسفل.'),
 (11, 'en', 'Moving too fast', 'Move more slowly.'),           (11, 'ar', 'حركة سريعة جدًا', 'تحرّك ببطء أكثر.'),
 (12, 'en', 'Not bent enough', 'Bend your elbow a little more.'), (12, 'ar', 'ثني غير كافٍ', 'اثنِ كوعك أكثر قليلًا.'),
 (13, 'en', 'Upper arm moves', 'Keep your upper arm still at your side.'), (13, 'ar', 'تحرّك الذراع العلوي', 'ثبّت ذراعك العلوي بجانب جسمك.'),
 (14, 'en', 'Body swing', 'Don''t swing your body.'),         (14, 'ar', 'تأرجح الجسم', 'لا تهزّ جسمك.'),
 (15, 'en', 'Moving too fast', 'Move more slowly.'),           (15, 'ar', 'حركة سريعة جدًا', 'تحرّك ببطء أكثر.');

-- 3. Alert rules (the five example rules of the technical guide, chapter 27) ------------------------
insert into alert_rules (id, code, name, description, severity, params) overriding system value values
 (1, 'high_pain',         'High pain',         'Pain 7/10 or more in two sessions in a row',            'high',   '{"min_pain": 7, "sessions_in_a_row": 2}'),
 (2, 'performance_drop',  'Performance drop',  'Score more than 20% below last week''s average',       'medium', '{"drop_percent": 20}'),
 (3, 'missed_sessions',   'Missed sessions',   'No session for 3 planned days',                         'medium', '{"planned_days_missed": 3}'),
 (4, 'getting_worse',     'Getting worse',     'Best angle worse in 3 sessions in a row',               'medium', '{"sessions_in_a_row": 3}'),
 (5, 'abnormal_movement', 'Abnormal movement', 'Many reps far outside the expected pattern (very low model confidence)', 'medium', '{"min_share_of_reps": 0.5, "max_model_confidence": 0.2}');

-- 4. Plans (week 1 starts on start_date) ---------------------------------------------------------------
insert into plans (id, patient_id, created_by, start_date, weeks, status, published_at, created_at) overriding system value values
 (1, 2, 1, '2026-10-07', 8,  'active', '2026-10-06 18:00', '2026-10-06 17:10'),
 (2, 3, 1, '2026-10-20', 6,  'active', '2026-10-19 12:30', '2026-10-19 12:05'),
 (3, 4, 1, '2026-09-09', 10, 'active', '2026-09-08 10:30', '2026-09-08 10:05'),
 (4, 5, 1, '2026-09-23', 8,  'active', '2026-09-22 11:30', '2026-09-22 11:05'),
 (5, 6, 1, '2026-10-14', 8,  'active', '2026-10-13 14:30', '2026-10-13 14:05'),
 (6, 7, 1, '2026-09-30', 6,  'active', '2026-09-29 10:00', '2026-09-29 09:35'),
 (7, 9, 8, '2026-10-14', 6,  'active', '2026-10-13 10:30', '2026-10-13 10:05');

-- one row per plan, exercise and week: (plan, exercise, side, sets, reps, target, days/week, rest, first week, last week, order)
insert into plan_exercises (plan_id, week_no, exercise_id, side, sets, reps, target_angle, days_per_week, rest_seconds, progression_rule, sort_order)
select v.plan_id, w.week_no, v.exercise_id, v.side, v.sets, v.reps, v.target, v.days, v.rest,
       case when v.target is not null then 'Raise target by 5° when accuracy ≥ 85% for 3 sessions' end, v.sort_order
from (values
 (1, 1, 'right', 2, 10, 110::numeric, 5, 60, 1, 8,  1),
 (1, 2, 'right', 2, 10, 100,          5, 60, 3, 8,  2),
 (1, 3, 'both',  2, 8,  null,         3, 60, 3, 8,  3),
 (2, 4, 'left',  2, 10, 150,          5, 60, 1, 6,  1),
 (3, 3, 'both',  2, 8,  null,         5, 90, 1, 10, 1),
 (3, 1, 'right', 2, 10, 100,          5, 60, 1, 10, 2),
 (4, 6, 'right', 2, 10, 50,           5, 60, 1, 8,  1),
 (5, 4, 'right', 2, 8,  120,          4, 60, 1, 8,  1),
 (6, 3, 'both',  2, 8,  null,         3, 60, 1, 6,  1),
 (7, 4, 'left',  2, 10, 150,          5, 60, 1, 6,  1)
) v(plan_id, exercise_id, side, sets, reps, target, days, rest, first_week, last_week, sort_order)
cross join lateral generate_series(v.first_week, v.last_week) w(week_no);

-- 5. Sessions --------------------------------------------------------------------------------------------
-- (id, plan, exercise, started, minutes, reps, correct, best angle, score, pain)
create temporary table sample_sessions (
    id int, plan_id int, exercise_id int, started timestamptz, minutes int,
    reps int, correct int, best numeric, score numeric, pain int) on commit drop;
insert into sample_sessions values
 -- Ahmed Mahmoud, knee extension: best angle 87° in week 1 -> 105° in week 4 (target 110°)
 (1,  1, 1, '2026-10-08 18:05', 9,  20, 13, 87,  72, 4),
 (2,  1, 1, '2026-10-11 18:10', 9,  20, 14, 86,  74, 4),
 (3,  1, 1, '2026-10-15 08:30', 10, 20, 15, 93,  78, 3),
 (4,  1, 1, '2026-10-18 08:35', 10, 20, 15, 96,  80, 3),
 (5,  1, 1, '2026-10-22 08:40', 10, 20, 16, 99,  83, 3),
 (6,  1, 1, '2026-10-26 08:45', 10, 20, 16, 103, 86, 2),
 (7,  1, 1, '2026-10-28 08:42', 10, 20, 17, 105, 89, 3),   -- the session report of the proposal (§4.3)
 (8,  1, 2, '2026-10-27 08:50', 9,  20, 16, 104, 84, 3),   -- mini squat: lower is deeper
 (9,  1, 3, '2026-10-24 09:00', 6,  16, 15, null, 90, 2),
 -- Hana Ibrahim
 (10, 6, 3, '2026-10-28 08:10', 6,  16, 15, null, 93, 1),
 -- Mariam Fathy: about 82% last week, 62% yesterday (performance drop)
 (11, 2, 4, '2026-10-21 17:00', 8,  20, 16, 135, 80, 3),
 (12, 2, 4, '2026-10-23 17:05', 8,  20, 16, 137, 82, 3),
 (13, 2, 4, '2026-10-25 17:00', 8,  20, 17, 138, 83, 3),
 (14, 2, 4, '2026-10-27 16:50', 8,  20, 12, 128, 62, 4),
 -- Omar Said: pain 7 then 8 (high pain)
 (15, 3, 3, '2026-10-26 10:00', 7,  16, 13, null, 80, 7),
 (16, 3, 3, '2026-10-27 10:05', 7,  16, 13, null, 81, 8),
 -- Youssef Kamal: best elbow angle 58°, 61°, 64° (target 50°, lower is better: getting worse)
 (17, 4, 6, '2026-10-24 19:00', 8,  20, 16, 58,  80, 2),
 (18, 4, 6, '2026-10-25 19:10', 8,  20, 16, 61,  78, 2),
 (19, 4, 6, '2026-10-26 19:05', 8,  20, 15, 64,  77, 2),
 -- Laila Mostafa: last session 4 days ago (missed sessions)
 (20, 5, 4, '2026-10-24 18:00', 7,  16, 13, 112, 80, 2),
 -- Nour Hassan (Dr. Karim Nabil's patient)
 (21, 7, 4, '2026-10-27 18:00', 8,  20, 18, 145, 90, 1);

insert into sessions (id, plan_exercise_id, started_at, ended_at, reps_total, reps_correct, best_angle, score, avg_fps, rules_version, received_at)
overriding system value
select s.id, pe.id, s.started, s.started + make_interval(mins => s.minutes), s.reps, s.correct, s.best, s.score,
       24 + (s.id % 5), 1, s.started + make_interval(mins => s.minutes, secs => 5)
from sample_sessions s
join plans p           on p.id = s.plan_id
join plan_exercises pe on pe.plan_id = p.id and pe.exercise_id = s.exercise_id
                      and pe.week_no = (s.started::date - p.start_date) / 7 + 1;

insert into pain_logs (session_id, pain, note, logged_at)
select s.id, s.pain, case when s.pain >= 7 then 'Knee hurts when standing up.' end,
       s.started + make_interval(mins => s.minutes + 1)
from sample_sessions s;

-- 6. Repetitions -------------------------------------------------------------------------------------------
-- Session 7 in full (the report of the proposal): 2 sets x 10 reps; reps 7 and 12 do not reach the
-- target zone (incomplete extension), rep 15 is too fast; best 105°.
insert into rep_results (session_id, set_no, rep_no, start_angle, peak_angle, duration_ms, is_correct)
select 7, (i - 1) / 10 + 1, (i - 1) % 10 + 1, 2 + i % 3, peak,
       case when i = 15 then 900 else 2300 + (i % 5) * 100 end, i not in (7, 12, 15)
from unnest(array[101,102,103,104,103,104,96,105,103,104, 102,98,104,103,104,103,105,104,102,103]::numeric[])
     with ordinality as t(peak, i);

insert into rep_errors (rep_result_id, exercise_error_id)
select r.id, case when (r.set_no - 1) * 10 + r.rep_no = 15 then 2 else 1 end
from rep_results r
where r.session_id = 7 and not r.is_correct;

-- The other sessions: generated, so that the counts and the best angle match the session rows.
-- Wrong reps are spread over the set; every third wrong rep is "too fast", the others miss the target.
insert into rep_results (session_id, set_no, rep_no, start_angle, peak_angle, duration_ms, is_correct)
select s.id, (k - 1) / pe.reps + 1, (k - 1) % pe.reps + 1,
       (e.rules ->> 'rest_angle')::numeric,
       case when e.rules ->> 'direction' = 'increase'
            then coalesce(s.best_angle, 170) - (k % 4) - case when wrong and wrong_no % 3 <> 0 then 8 else 0 end
            else s.best_angle + (k % 4) + case when wrong and wrong_no % 3 <> 0 then 8 else 0 end end,
       case when wrong and wrong_no % 3 = 0 then 900 else 2300 + (k % 5) * 100 end,
       not wrong
from sessions s
join plan_exercises pe on pe.id = s.plan_exercise_id
join exercises e       on e.id = pe.exercise_id
cross join lateral generate_series(1, s.reps_total) k
cross join lateral (select (k * 7) % s.reps_total < s.reps_total - s.reps_correct as wrong) w
cross join lateral (select (k * 7) % s.reps_total + 1 as wrong_no) n
where s.id <> 7;

-- the best rep of each generated session reaches the best angle exactly
update rep_results r set peak_angle = s.best_angle
from sessions s
where r.session_id = s.id and s.id <> 7 and s.best_angle is not null and r.is_correct
  and r.set_no = 1 and r.rep_no = (select min(r2.rep_no) from rep_results r2
                                   where r2.session_id = s.id and r2.set_no = 1 and r2.is_correct);

insert into rep_errors (rep_result_id, exercise_error_id)
select r.id, ee.id
from rep_results r
join sessions s        on s.id = r.session_id
join plan_exercises pe on pe.id = s.plan_exercise_id
join exercise_errors ee on ee.exercise_id = pe.exercise_id
 and ee.code = case when r.duration_ms < 1000 then 'too_fast' else 'incomplete_rom' end
where s.id <> 7 and not r.is_correct;

-- Mariam's drop yesterday: most wrong reps were "leaning sideways"
insert into rep_errors (rep_result_id, exercise_error_id)
select r.id, 9 from rep_results r where r.session_id = 14 and not r.is_correct;

-- 7. Summaries, alerts, notes ------------------------------------------------------------------------
insert into session_summaries (session_id, lang, body, generated_by, generated_at) values
 (7, 'en', 'Great work today! You completed all 20 reps and 17 were correct. Your knee reached 105°, very close to your 110° target. Next time, straighten your knee fully at the top and move a bit more slowly. If your pain goes up, tell your physiotherapist.',
  'summary-template-v1', '2026-10-28 08:53'),
 (7, 'ar', 'عمل رائع اليوم! أكملت التكرارات العشرين وكان 17 منها صحيحًا. وصلت ركبتك إلى 105°، قريبًا جدًا من هدفك 110°. في المرة القادمة افرد ركبتك بالكامل في الأعلى وتحرّك أبطأ قليلًا. إذا زاد الألم فأخبر أخصائي العلاج الطبيعي.',
  'summary-template-v1', '2026-10-28 08:53');

insert into alerts (id, patient_id, rule_id, session_id, message, created_at, resolved_at, resolved_by, resolution_note)
overriding system value values
 (1, 4, 1, 16,   'Pain 7/10 and 8/10 in two sessions in a row (sit-to-stand)', '2026-10-27 10:13', null, null, null),
 (2, 6, 3, null, 'No session for 3 planned days', '2026-10-28 06:00', null, null, null),
 (3, 3, 2, 14,   'Score 62%, 24% below last week''s average (shoulder abduction)', '2026-10-27 16:59', null, null, null),
 (4, 5, 4, 19,   'Best elbow angle went down in 3 sessions in a row: 58°, 61°, 64° (target 50°)', '2026-10-26 19:14', null, null, null),
 (5, 7, 3, null, 'No session for 3 planned days', '2026-10-12 06:00', '2026-10-12 11:20', 1, 'Patient was travelling; plan continues.');

insert into therapist_notes (patient_id, author_id, session_id, body, created_at) values
 (2, 1, 7, 'Good progress. Watch for full extension at the top; keep the target at 110° this week.', '2026-10-28 11:00');

-- 8. Keep the identity counters ahead of the ids used above -------------------------------------------
select setval(pg_get_serial_sequence('users', 'id'),           (select max(id) from users));
select setval(pg_get_serial_sequence('exercises', 'id'),       (select max(id) from exercises));
select setval(pg_get_serial_sequence('exercise_errors', 'id'), (select max(id) from exercise_errors));
select setval(pg_get_serial_sequence('alert_rules', 'id'),     (select max(id) from alert_rules));
select setval(pg_get_serial_sequence('plans', 'id'),           (select max(id) from plans));
select setval(pg_get_serial_sequence('sessions', 'id'),        (select max(id) from sessions));
select setval(pg_get_serial_sequence('alerts', 'id'),          (select max(id) from alerts));

commit;
