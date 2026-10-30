-- =====================================================================================================
-- AI Physical Therapy — integrity checks (run after schema.sql and seed.sql)
-- Each block tries to write bad data and passes only if PostgreSQL refuses it. Nothing is changed:
-- every refused statement is rolled back inside its own block. Output: one "ok:" notice per rule.
-- =====================================================================================================

do $$
begin
    begin
        update pain_logs set pain = 11 where session_id = 7;
        raise exception 'FAILED: pain 11 was accepted';
    exception when check_violation then
        raise notice 'ok: pain must be between 0 and 10';
    end;

    begin
        insert into pain_logs (session_id, pain) values (7, 2);
        raise exception 'FAILED: a second pain score for one session was accepted';
    exception when unique_violation then
        raise notice 'ok: one pain score per session';
    end;

    begin
        insert into users (email, role, full_name, preferred_language) values ('new.patient@example.com', 'patient', 'New', 'en');
        insert into patient_profiles (user_id, therapist_id, condition, affected_side)
        values (currval(pg_get_serial_sequence('users', 'id')), 2, 'test', 'left');  -- user 2 is a patient
        raise exception 'FAILED: a patient became the therapist of another patient';
    exception when foreign_key_violation then
        raise notice 'ok: only a physiotherapist can be a patient''s therapist';
    end;

    begin
        insert into users (email, role, full_name, preferred_language) values ('x@example.com', 'therapist', 'X', 'en');
        insert into patient_profiles (user_id, therapist_id, condition, affected_side)
        values (currval(pg_get_serial_sequence('users', 'id')), 1, 'test', 'left');
        raise exception 'FAILED: a physiotherapist got a patient profile';
    exception when foreign_key_violation then
        raise notice 'ok: a patient profile needs a user with the patient role';
    end;

    begin
        insert into users (email, role, full_name, preferred_language) values ('AHMED.MAHMOUD@example.com', 'patient', 'Copy', 'en');
        raise exception 'FAILED: the same e-mail was accepted twice';
    exception when unique_violation then
        raise notice 'ok: e-mails are unique, whatever the letter case';
    end;

    begin
        insert into plans (patient_id, created_by, start_date, weeks, status, published_at)
        values (2, 1, '2026-11-01', 4, 'active', now());
        raise exception 'FAILED: a second active plan was accepted';
    exception when unique_violation then
        raise notice 'ok: one active plan per patient';
    end;

    begin
        insert into plans (patient_id, created_by, start_date, weeks, status) values (2, 1, '2026-11-01', 4, 'completed');
        raise exception 'FAILED: a completed plan without a publish date was accepted';
    exception when check_violation then
        raise notice 'ok: an active or completed plan must have been published';
    end;

    begin
        insert into rep_results (session_id, set_no, rep_no, start_angle, peak_angle, duration_ms, is_correct)
        values (7, 1, 1, 2, 104, 2400, true);
        raise exception 'FAILED: the same repetition was stored twice';
    exception when unique_violation then
        raise notice 'ok: a repetition is stored once per session, set and number';
    end;

    begin
        insert into rep_results (session_id, set_no, rep_no, start_angle, peak_angle, duration_ms, is_correct)
        values (7, 3, 1, 2, 200, 2400, true);
        raise exception 'FAILED: an angle of 200 degrees was accepted';
    exception when check_violation then
        raise notice 'ok: angles stay between 0 and 180 degrees';
    end;

    begin
        update sessions set reps_correct = 21 where id = 7;
        raise exception 'FAILED: more correct reps than reps';
    exception when check_violation then
        raise notice 'ok: correct reps cannot exceed the total';
    end;

    begin
        insert into alerts (patient_id, rule_id, message) values (4, 1, 'duplicate');
        raise exception 'FAILED: a second open alert of the same rule was accepted';
    exception when unique_violation then
        raise notice 'ok: one open alert per patient and rule';
    end;

    begin
        update rep_results set rom = 10 where session_id = 7;
        raise exception 'FAILED: rom was written by hand';
    exception when generated_always then
        raise notice 'ok: rom is computed by the database (peak - start), never typed in';
    end;

    begin
        delete from exercises where code = 'knee_extension';
        raise exception 'FAILED: an exercise used in plans was deleted';
    exception when restrict_violation then
        raise notice 'ok: an exercise used by a plan cannot be deleted';
    end;
end;
$$;
