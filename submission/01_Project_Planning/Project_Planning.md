# Project Planning

This part covers how the AI Physical Therapy project is planned and managed:

- what it must deliver and what it will not do;
- how the work is broken down;
- the timeline and milestones;
- who does what;
- the risks;
- how success is measured.

It builds on the approved proposal, which is copied in this folder as an annex.

| File in this folder | What it is |
|-----------------------|------------------------------------------------------------|
| `Project_Planning.pdf` / `.docx` / `.md` | this document |
| `gantt.png` | the timeline (Gantt chart) |
| `risk_matrix.png` | the risks on a likelihood × impact grid |
| `AI_Physical_Therapy_Proposal.pdf` | the project proposal (September 2026), as approved |

> **How to read the dates.** The project counts in **weeks**. Week 1 is the week the work started
> (6 October 2026). "Week 0" is the proposal (September). Finished work shows its real finish date.
> Everything after week 4 is a **plan for the team to confirm**.

## 1. Project overview

**The problem.** After an injury or an operation, a physiotherapist gives the patient exercises to do at
home. Between two clinic visits nobody watches:

- **Low adherence.** Patients skip sessions or stop early, and the therapist cannot know.
- **Wrong technique.** Patients move too fast, do not reach the target angle, or "cheat" with another
  joint. This slows recovery and can cause re-injury.
- **No measurement between visits.** Range of motion is measured only at the clinic, with a goniometer.
- **Limited therapist time.** One therapist cannot watch every repetition of every patient.

**The answer.** The camera the patient already owns (a phone or laptop) becomes a coach. It does four
things:

- **watches:** finds the body's joints;
- **counts:** counts every repetition;
- **corrects:** speaks up on screen and out loud, in Arabic or English;
- **reports:** sends the numbers, never the video, to the physiotherapist.

It is an **assistant, not a replacement**: the physiotherapist makes every clinical decision.

**Main objective** (proposal §3.1): an end-to-end AI rehabilitation assistant that analyses exercises in
real time through a camera. It gives the patient and the physiotherapist accurate, actionable feedback and
progress data.

**Specific objectives** (proposal §3.2):

1. Real-time pose estimation at 20+ frames per second on a laptop or mid-range phone.
2. Joint angles and range of motion within 10° of a goniometer.
3. Automatic repetition counting, with each repetition judged correct or incorrect.
4. Exercise recognition from pose sequences.
5. Detection of common technique errors, with real-time voice and on-screen feedback.
6. Patient and physiotherapist portals for plans, session reports and progress charts.
7. A safety layer: pain logging and automatic alerts for abnormal sessions.

## 2. Scope

| In scope (graduation project) | Out of scope |
|------------------------------------------------|------------------------------------------------|
| A web app that runs in the browser on phones and laptops | A native mobile app (possible later, level 3) |
| Live coaching for about five exercises (the final list is open question Q4 of Part 4) | A complete exercise catalogue |
| Rules plus machine-learning models for quality and mistake type | Diagnosis, or any change to the plan without the therapist |
| Patient portal: today's plan, guide, camera check, live session, pain check, summary, progress | Storing or sending video; video calls with the therapist |
| Physiotherapist portal: dashboard, patients, plan builder, reports, alerts | Billing, insurance, clinic management |
| Arabic and English, right-to-left layout | Other languages |
| Evaluation: angle accuracy, rep counting, model scores, speed, usability survey | A clinical trial; medical-device certification |

The proposal and the technical guide (ch. 32) build the system in three levels, so a working demo
exists at every stage:

| Level | What it includes | Status |
|----------------|--------------------------------------------------|-----------------------------|
| **1. MVP** | browser app with MediaPipe, ~5 exercises, angles, rep counter, rule-based mistakes, voice feedback, saved session report | prototype works for 3 exercises (Python, webcam); not yet tested on a real person |
| **2. Full project** | ML quality and mistake models, form score, both portals, plans, pain log, alerts, written summaries in Arabic and English, full evaluation | data pipeline and UI/UX design done; the rest is planned in weeks 5–12 |
| **3. Future** | automatic clinical tests, offline mobile app, video calls, 3D pose, a product for clinics | not planned for graduation |

## 3. Work breakdown

The work is split into the six workstreams of the proposal (§8), plus the project management and
documentation that the whole team shares.

| # | Work package | Main deliverables | Workstream | Status |
|----|----------------------------|----------------------------------------------------|--------------|------------|
| 1 | Project management and documents | proposal, technical guide (EN + AR), this planning set, final report | whole team | proposal, guide and planning set done |
| 2 | Data | 9 datasets chosen and licences checked, download script, data pipeline (7 phases), training set split by person | machine learning | **done** (76 automated tests pass) |
| 3 | Models | baselines, rep-quality model, mistake-type model, ONNX export, evaluation report | machine learning | next (weeks 5–7) |
| 4 | Computer vision | pose estimation, smoothing, angles, rep counter (prototype); the same loop in the browser | computer vision | prototype done; browser version next |
| 5 | Clinical rules | exercise knowledge base (angles, thresholds, messages in EN + AR), checked by a physiotherapist | clinical rules | 3 exercises drafted; review not started |
| 6 | Backend and database | PostgreSQL schema, FastAPI service, login, sessions, plans, alerts, reports | backend | **database designed** (Part 3); API next |
| 7 | Frontend | UI/UX design (Part 4), patient and physiotherapist portals | frontend | **design done**; build next |
| 8 | QA, deployment, presentation | tests, Docker, CI/CD, hosting, demo video, presentation | QA, docs and deployment | presentation done; the rest planned |

## 4. Timeline

![Timeline. Solid bars = done, light bars = planned. Diamonds = milestones M1–M5 (section 5). The dashed line is today, 31 October 2026.](gantt.png)

**Finished work, with the real dates:**

| Work | Finished | Evidence in the repository |
|----------------------------------------|--------------|----------------------------------------------|
| Project proposal | September 2026 (week 0) | `AI_Physical_Therapy_Proposal.pdf` |
| Technical guide, English (42 pages) and Arabic (48 pages) | early October (week 1) | the two guide PDFs |
| 9 datasets chosen, licences checked; the core ones downloaded (~35 GB, not in Git) | 8–9 October (week 1) | `data/`, `data/download_data.py` |
| Prototype: live coach for squat, shoulder abduction and elbow flexion | 6 October (week 1) | `prototype/` |
| Presentation deck (17 slides) and website | 9 October (week 1); updated 27 October (week 4) | `presentation/` |
| Data pipeline, phases 1–7 (read, map, clean, cut reps, labels, features, split by person) | 10–17 October (weeks 1–2) | `data_pipeline/`, 76 automated tests |
| Every line of code explained, in English and Arabic | 17 October (week 2) | `docs/code_explained/` |
| UI/UX design: 18 screens, 29 PNG + HTML files | 30 October (week 4) | `design/` |
| This submission: planning, stakeholders, database, UI/UX | 31 October (week 4) | `submission/` |

**Order of the remaining work.** Backend before frontend: the portals are built against the real API,
never against made-up data. The models and the database are built in parallel (weeks 5–7), because they
do not depend on each other. Integration starts in week 9, after both are ready.

## 5. Milestones and deliverables

| Milestone | Due | Deliverable | Done when | Status |
|-----------|-----------|------------------------------|--------------------------------------|---------|
| **M1** Plan and design | end of week 4 | this submission: planning, stakeholders, database design, UI/UX design | submitted to the instructor | on track |
| **M2** Models and API ready | end of week 7 | trained models (ONNX) with an evaluation report on unseen people; FastAPI service with login, plans and sessions | the models run in the browser; the API's `/docs` page works; tests pass | planned |
| **M3** MVP end to end | end of week 9 | a patient does a session in the browser and the therapist sees it on the dashboard | the full loop works on staging with the sample patients | planned |
| **M4** Evaluation done | end of week 11 | angle error against a goniometer, rep-counting accuracy, model scores, FPS, SUS survey | numbers measured and written down, met or not | planned |
| **M5** Final delivery | end of week 12 | deployed system, final report, demo video, presentation | presented to the instructor | planned |

## 6. Team and roles

**Team** (DEPI, Microsoft Machine Learning track; instructor Eng. Abdelrahman Elmashtoly):

- Fares Ayman Gaber
- Sama El Moataz Bellah Mohammed
- Malak Abdelaziz Shoaib
- Sarah Abdullrahman Kamal El-Din
- Mohamed Elsayed Ahmed Afify

> The proposal lists six members; the team is now five. Each workstream has a lead and supporting
> members, and everyone rotates on integration and testing (proposal §8). **The team fills in the lead
> and support columns below.**

| Workstream | Responsibilities | Final deliverable | Lead | Support |
|----------------|--------------------------------------------|------------------------------|----------|----------|
| Computer vision | pose estimation, landmark processing, joint angles, range of motion, rep counting | angle / rep / phase module (Python + JavaScript) | | |
| Machine learning | datasets, features, model training, evaluation, model export | trained models (ONNX) and evaluation report | | |
| Clinical rules | exercise rules, target angles, feedback messages (EN + AR) | knowledge base checked by a physiotherapist | | |
| Backend | FastAPI services, PostgreSQL schema, login, reports, alerts | FastAPI service with API docs | | |
| Frontend | patient session screen, dashboards, charts, responsive and RTL layout | patient and physiotherapist portals | | |
| QA, docs and deployment | testing, documentation, Docker, CI/CD, final presentation | deployed system, docs, test results, presentation | | |

## 7. Risk management

![Risk matrix: each risk placed by its likelihood and impact. Top-right = act first.](risk_matrix.png "w=120")

Likelihood and impact: 1 = low, 2 = medium, 3 = high. Score = likelihood × impact. **The owner column is
for the team to fill in.**

| ID | Risk | L | I | Score | Mitigation | Owner |
|----|------------------------------------|---|---|---|------------------------------------------------|-------|
| R1 | Most training data comes from depth sensors (Kinect, Vicon); the app uses a phone camera, so models may fail on real users | 3 | 3 | 9 | the pipeline maps all skeletons to 13 common joints, 2D camera views and the app's own formulas; MobiPhysio (phone videos) and our own videos are kept for testing only | |
| R2 | The prototype has not been tested on a real person yet | 3 | 2 | 6 | test on the team in week 5, then on volunteers in week 6, before building the browser version further | |
| R3 | No physiotherapist has reviewed the thresholds, messages and alert rules yet | 3 | 3 | 9 | find a physiotherapist adviser in weeks 5–6; review in weeks 6–8; every threshold is labelled "example" until then, in the code, the database and the screens | |
| R4 | The datasets are small and mostly healthy people, so the mistake-type target (F1 ≥ 80%) may not be reached | 2 | 2 | 4 | augmentation, rules first with ML on top, person-grouped validation, honest reporting of the real numbers | |
| R5 | Weak phones run below 20 frames per second | 2 | 2 | 4 | MediaPipe "lite" model, lower camera resolution, process every second frame; test on a cheap phone early | |
| R6 | Five people for a large plan (20 pipeline steps, two portals, models) | 2 | 3 | 6 | MVP first (level 1, then level 2); level 3 is out of scope; backend and models in parallel | |
| R7 | Some datasets are research-only (KERAAL, QEVD) | 1 | 2 | 2 | fine for a graduation project; a commercial product would retrain on the open datasets (UI-PRMD, IntelliRehabDS, ExeCheck) and our own data | |
| R8 | Health data privacy (Egypt's Law 151/2020 treats health data as sensitive) | 2 | 3 | 6 | video never leaves the device; consent saved with its version; minimal data; hashed passwords; HTTPS; each therapist sees only their own patients | |
| R9 | The camera position changes 2D angles, so the feedback can be wrong | 2 | 3 | 6 | a fixed camera view per exercise; the setup screen blocks "Start" until the needed joints are visible | |
| R10 | Open design questions (Q1–Q15 of Part 4) delay the frontend | 2 | 2 | 4 | answer them in week 5, together with the SPEC | |
| R11 | Language-model summaries are slow or wrong | 2 | 1 | 2 | live feedback uses pre-written messages; summaries come only after the session, labelled "written automatically", with a template fallback | |
| R12 | Browsers allow the camera only on HTTPS | 1 | 3 | 3 | hosting with a TLS certificate; test the camera on staging, not only on localhost | |
| R13 | Models, web app and API meet too late | 2 | 3 | 6 | agree the API (`/docs`) and the ONNX input early; integrate every week from week 7 | |

## 8. Key performance indicators

**Product KPIs.** These are the targets of the proposal (§7), measured on people the models have never
seen. **None has been measured yet**; they are measured in weeks 10–11.

| KPI | Measure | Target | Today |
|----------------------|----------------------------------------|------------|-----------------|
| Joint angle accuracy | mean absolute error against a goniometer | ≤ 10° | not measured |
| Repetition counting | correct counts on test videos | ≥ 95% | not measured on people (the cutter matches 93.5% of the dataset authors' exact counts) |
| Exercise recognition | accuracy / macro F1 | ≥ 90% | no model yet |
| Rep quality (correct / incorrect) | F1, precision, recall | ≥ 85% | no model yet |
| Mistake type | F1 per class | ≥ 80% | no model yet |
| Real-time speed | frames per second / feedback delay | ≥ 20 FPS / < 300 ms | not measured |
| Usability | SUS questionnaire with volunteers | ≥ 70 / 100 | not measured |

**Project KPIs.** These track how the project itself is going.

| KPI | Target | Today (week 4) |
|------------------------------------------|----------------------|----------------------|
| Milestones delivered on time | 5 of 5 | M1 on track |
| Automated tests passing | 100% | 76 of 76 |
| Open design questions answered (Part 4, Q1–Q15) | 15 of 15 by week 5 | 0 of 15 |
| Thresholds and messages reviewed by a physiotherapist | 100% before any patient use | 0% |
| Screens built against the real API | 18 of 18 by week 9 | 0 (designs done) |
| Volunteers in the usability test | at least 10 (to confirm) | 0 |

## 9. Tools and resources

| Area | Tools |
|------------------|--------------------------------------------------------------|
| Code and versions | Git and GitHub (`github.com/Fares-Ayman-1/AI-Physical-Therapy-CV`) |
| Data and models | Python, NumPy, pandas, SciPy, scikit-learn, XGBoost, PyTorch, ONNX |
| Computer vision | MediaPipe Pose (Google), OpenCV |
| Design | Google Stitch (UI/UX), design tokens in CSS / JSON |
| Platform (planned) | FastAPI, PostgreSQL, SQLAlchemy, Alembic, Redis, React, ONNX Runtime Web |
| Deployment (planned) | Docker, GitHub Actions; cloud hosting (Azure fits the Microsoft track; Railway or Render as simpler options) |
| Hardware | the team's laptops and phones; no special sensors |

## 10. Assumptions and constraints

- The plan assumes **12 working weeks** in total. If the DEPI deadline is earlier, weeks 10–12 are
  compressed first, and level 2 features are cut before evaluation.
- The training data is limited and mostly from depth sensors (R1). Results will be reported as measured,
  even if a target is not met.
- No physiotherapist is part of the team. Clinical content must be reviewed by one before any real
  patient uses the app (R3).
- The app is a **graduation project and an assistant**, not a medical device. It does not diagnose.
- Hosting uses free or student tiers. Video is never uploaded, so the server stays small.
