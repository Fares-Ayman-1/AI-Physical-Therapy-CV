# Stakeholder Analysis

This part names everyone who affects the AI Physical Therapy project or is affected by it. For each
stakeholder it shows:

- what they need from the project;
- how much they can influence it;
- how the team will involve them.

It ends with three personas, and a table that links each need to the feature and the screen that answer
it.

| File in this folder | What it is |
|------------------------|----------------------------------------------------------|
| `Stakeholder_Analysis.pdf` / `.docx` / `.md` | this document |
| `power_interest_grid.png` | the stakeholders on a power / interest grid |

**Method.** Four steps:

1. **Identify** the stakeholders, from the proposal, the technical guide and the designs.
2. **Analyse** each one's interest, needs, concerns and influence.
3. **Prioritise** them on a power / interest grid.
4. **Plan** how and when to involve each one.

## 1. Stakeholder register

| ID | Stakeholder | Type | Role in the project |
|-------|----------------------------|----------------------|----------------------------------------------------|
| S1 | **Patients** doing home rehabilitation (after surgery or injury; often older or in pain) | primary user, external | use the patient portal every day: follow the plan, exercise in front of the camera, log pain |
| S2 | **Physiotherapists** | primary user, external | prescribe plans, watch progress, act on alerts; make every clinical decision; must confirm thresholds and messages |
| S3 | **DEPI instructor and evaluators** (Eng. Abdelrahman Elmashtoly) | sponsor / assessor | approve the proposal, follow the milestones, grade the project |
| S4 | **Project team** (5 members) | internal | build, test, document and present the system |
| S5 | **Clinic managers and owners** (future) | potential buyer, external | would decide whether a clinic adopts the tool; not part of the graduation scope |
| S6 | **Family members and caregivers** | secondary user, external | help some patients set up the phone and follow the plan |
| S7 | **Dataset authors and licensors** (UI-PRMD, IntelliRehabDS, KERAAL, ExeCheck, KIMORE, MobiPhysio, QEVD, FitAQA) | external | their licences decide how the data may be used |
| S8 | **Data protection authority** (Egypt's Personal Data Protection Law 151/2020) | regulator, external | sets the rules for health data, which is sensitive personal data |
| S9 | **Technology providers** (MediaPipe by Google, cloud hosting, a language-model API) | supplier, external | supply the pose model, the servers and the summary writer; their terms and prices apply |
| S10 | **Test volunteers** (team, friends, then volunteers for the usability test) | participant, external | try the app, give feedback, fill in the SUS survey |

## 2. Needs, concerns and influence

| ID | What they need | What worries them | Influence on the project | How the project answers |
|-------|--------------------------|------------------------|----------------------|------------------------------------------|
| S1 | to know what to do today; to know if they are doing it right; to see progress; an app in their language that is easy to read | doing it wrong and getting hurt; privacy of video at home; technology that is hard to use | medium: if they do not use it, it fails | three tabs only; live correction by voice and on screen; Arabic and English; large text; **video never leaves the phone** |
| S2 | objective numbers between visits (adherence, angles, mistakes, pain); quick plan editing; alerts only when it matters | wrong advice given in their name; extra workload; too many alerts | high: they decide whether the tool is prescribed | dashboard with "needs your attention"; plan builder; session reports; every threshold labelled "example" until they confirm it; the app never changes a plan by itself |
| S3 | a working, well-documented system delivered on time, with honest results | over-promising; a project that does not run at the demo | high: approval and grading | milestones M1–M5 (Part 1); targets kept separate from measured results; a working demo at every level |
| S4 | a clear plan, a fair share of work, and skills to show | scope too large for five people; late integration | high: they build it | MVP first; parallel workstreams; risk register (Part 1) |
| S5 | better outcomes and more patients served per therapist; low cost | data protection liability; staff time; price | high later, none now | out of scope for graduation; a product version would need open-licence data and a legal review |
| S6 | simple setup instructions; to know the patient is safe | the patient overdoing exercises | low | camera setup screen with pictures; high-pain stop message and alert to the therapist |
| S7 | correct use under the licence; citation | commercial use of research-only data | medium: they can withdraw permission | licence of every dataset checked; research-only data used only for the graduation project; papers cited in each dataset's README |
| S8 | lawful processing of health data: consent, minimal data, security | leaks of sensitive data | high: legal | numbers only; consent saved with its version; hashed passwords; HTTPS; each therapist sees only their own patients; the legal text is to be reviewed before any real patient uses the app |
| S9 | use within their terms | — | medium: price and terms can change | MediaPipe runs in the browser for free; language-model summaries are optional, with a template fallback |
| S10 | short sessions; their data protected | being filmed; wasted time | low | informed consent; nothing is recorded; results are anonymous; tests of about 20 minutes |

## 3. Power / interest grid

![Power / interest grid. Position = the team's judgement of each stakeholder's interest in the project and their power over it.](power_interest_grid.png "w=150")

| Quadrant | Stakeholders | Strategy |
|------------------|----------------------------|------------------------------------------------------------|
| **Manage closely** (high power, high interest) | S1 Patients, S2 Physiotherapists, S3 DEPI instructor and evaluators, S4 Project team | involve them in decisions; show work early and often; test with them; act on their feedback |
| **Keep satisfied** (high power, lower interest) | S5 Clinic managers (future), S7 Dataset licensors, S8 Data protection authority | meet their requirements without extra demands on their time: licences, privacy rules, a short value summary at the end |
| **Keep informed** (lower power, high interest) | S6 Family and caregivers, S10 Test volunteers | explain clearly what the app does and does not do; thank them and share results |
| **Monitor** (lower power, lower interest) | S9 Technology providers | watch licences, versions and prices; keep alternatives (MediaPipe lite, template summaries) |

## 4. Engagement plan

The weeks match the timeline of Part 1. The **owner column is for the team to fill in**.

| Stakeholder | What we ask or share | How | When | Owner |
|----------------------|------------------------------------|------------------------------|----------------|-------|
| S2 Physiotherapists | review of the exercise thresholds, feedback messages, pain rule and the five alert rules; feedback on the designs | a meeting with a physiotherapist adviser; the design PNGs and the knowledge-base files | weeks 5–8 | |
| S1 Patients / S10 Volunteers | usability of the session and the portal; whether the Arabic text reads naturally | usability test with informed consent and the SUS survey; Arabic copy checked by native speakers | week 6 (first test), weeks 10–11 (final test) | |
| S3 DEPI instructor | progress and decisions | milestone submissions M1–M5 and a demo at each one | weeks 4, 7, 9, 11, 12 | |
| S4 Project team | plan, risks, open questions | the plan and risk register of Part 1; the open questions of Part 4 | every week | |
| S8 Data protection | consent and privacy text that follows Law 151/2020 | written privacy notice (open question Q15), checked by someone with legal knowledge | week 5, before any real patient | |
| S7 Dataset licensors | respect for each licence | licence notes in each dataset's README; citation in the report | the whole project | |
| S6 Family and caregivers | how to place the phone, what the app does | setup screen and guide texts in the app | weeks 7–9 (frontend) | |
| S5 Clinic managers | what the tool could offer a clinic | a one-page summary in the final report | week 12 | |
| S9 Technology providers | — | pin library versions; check terms before deployment | week 11 | |

## 5. Personas

These personas are **fictional**. They are built from the sample people of the designs (Part 4) and the
sample data of the database (Part 3). They will be checked against real users in the usability tests.

### Persona 1: Ahmed Mahmoud, 34, patient

| | |
|------------------|------------------------------------------------------------------------|
| Situation | right knee, 4 weeks after ACL reconstruction surgery; 8-week home plan from his physiotherapist |
| Device and language | his phone in the living room; the interface in English |
| Goals | get his knee straight again (target 110°); not lose time; see that he is getting better |
| Frustrations | not sure if he is doing the exercises right; forgets sessions on busy days; cannot see progress between visits |
| What he needs from the app | today's exercises in one tap; a clear correction while he moves ("Straighten your knee fully."); his best angle going up week after week |
| Key screens | Today (P2), live session (P5), session summary (P7), progress (P8) |

### Persona 2: Omar Said, 67, patient

| | |
|------------------|------------------------------------------------------------------------|
| Situation | knee replacement, week 8 of a 10-week plan; pain rises when he stands up from a chair |
| Device and language | a phone that his daughter set up; the interface in Arabic, extra-large text, slow voice |
| Goals | walk and stand up without pain; do the exercises without needing help every time |
| Frustrations | small text and complicated apps; does not know when pain means he should stop |
| What he needs from the app | large, simple screens in Arabic; spoken instructions; a clear "stop and contact your physiotherapist" message when pain is 7 or more, and the therapist told automatically |
| Key screens | welcome and consent (P1), camera setup (P4), pain check (P6), settings (P9) |

### Persona 3: Dr. Salma Adel, physiotherapist

| | |
|------------------|------------------------------------------------------------------------|
| Situation | works at a clinic and follows about a dozen patients on home programmes |
| Device and language | the clinic's desktop computer between appointments, sometimes her phone; English |
| Goals | know who needs attention today; adjust plans quickly; objective numbers for each patient |
| Frustrations | no information between visits; patients say "I did the exercises" with no proof; phone calls to check on everyone |
| What she needs from the app | a dashboard with alerts and adherence; the full history of each patient; a plan builder; reports she can download |
| Key screens | dashboard (T1), patients (T2), patient profile (T4), session report (T5), plan builder (T6), alerts (T7) |

## 6. From needs to features and screens

Screen codes are those of the UI/UX design (Part 4). "MVP" = level 1; "Full" = level 2 (Part 1, section 2).

| Need | Stakeholder | Feature | Screens | Level |
|------------------------------------|---------|------------------------------------|-------------|------|
| Know what to do today | S1 | today's exercises from the active plan | P2 | MVP |
| Do the exercise correctly | S1 | exercise guide; camera setup check; skeleton, angle and rep counter; voice and on-screen correction | P3, P4, P5 | MVP |
| Report pain safely | S1, S2 | 0–10 pain check; stop message and alert at 7 or more | P6, T7 | Full |
| See progress | S1 | session summary; best angle, accuracy and pain over the weeks | P7, P8 | Full |
| Use it in Arabic, with large text | S1, S6 | full Arabic right-to-left interface; text size and voice settings | P2-ar, P5-ar, P9 | Full |
| Keep video private | S1, S8 | pose found in the browser; only numbers sent; consent with version | P1, P9 | MVP |
| Know who needs attention | S2 | dashboard KPIs, "needs your attention", recent sessions, most common mistakes | T1 | Full |
| Follow each patient | S2 | patient list and profile; session report with every repetition | T2, T4, T5 | Full |
| Prescribe and adjust plans | S2 | plan builder: sets, reps, target angle, days per week, rest, progression | T3, T6 | Full |
| Be warned of problems | S2 | five alert rules (high pain, drop, missed sessions, getting worse, abnormal movement) | T1, T7 | Full |
| Trust the numbers | S2, S3 | evaluation against a goniometer, test videos and unseen people; thresholds marked "example" until confirmed | (reports) | Full |
| A system that runs at the demo | S3 | working level at each milestone; deployed on HTTPS | all | MVP → Full |
| Lawful use of data and datasets | S7, S8 | licence checks; minimal data; hashed passwords; access only to own patients | — | MVP |

## 7. Conflicts between stakeholders

| Conflict | Between | How it is resolved |
|------------------------------------|----------------|------------------------------------------------------------|
| The therapist would like to *see* the patient move; the patient wants privacy at home | S2 / S1, S8 | numbers only: angles, reps, mistakes and the rep chart replace the video. Video calls stay out of scope (level 3) |
| The therapist wants more data; the patient wants a short, simple routine | S2 / S1 | everything is measured automatically; the patient only taps a pain score |
| Evaluators expect strong ML results; the datasets are small and mostly healthy people | S3 / S7 | rules first, ML on top; person-grouped testing; real numbers reported even below target |
| The research-only licences fit a graduation project but not a product | S7 / S5 | used only for graduation; a product would retrain on open-licence data and our own recordings |
| The app should give confident feedback; only a physiotherapist may set clinical targets | S1 / S2 | the app corrects movement against targets that the physiotherapist sets; it never diagnoses or changes the plan |

## 8. Next steps

1. **Find a physiotherapist adviser** (S2) in weeks 5–6 to review thresholds, messages and alert rules.
2. **Answer the open design questions** (Part 4, Q1–Q15) with the team, and with the adviser where they
   are clinical.
3. **Write the consent and privacy text** (S8) before any real patient or volunteer uses the app.
4. **Prepare the usability test** (S1, S10): consent form, test tasks, the SUS survey, and Arabic and
   English versions.
