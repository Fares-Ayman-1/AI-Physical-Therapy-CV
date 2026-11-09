# AI Physical Therapy — UI/UX design

The design of the web app: the **patient portal**, the **physiotherapist portal**, and the public pages.
Made in **Stitch** (Google). Every screen is exported here twice:

- a **PNG**: the picture the frontend must match;
- an **HTML** file: Stitch's code export (Tailwind). A starting point for the frontend, not production code.

This is the design phase only. Nothing here is wired to a backend, and all names and numbers are sample data.

**Stitch project:** "AI Physical Therapy — Web App" (`projects/14838688067925323817`), design system
"AI Physical Therapy — Clinical Calm" (`assets/4238464335870878336`). The prompts for every screen are in
[stitch/prompts.md](stitch/prompts.md), so any screen can be regenerated or changed in Stitch.

---

## 1. What the app must do (from the project documents)

Sources: `AI_Physical_Therapy_Proposal.pdf` (sections 4 and 6), the technical guide (chapters 2, 21–29),
the prototype (`prototype/`), and the README.

| Who | Needs | Screens |
|---|---|---|
| **Patient** (at home, phone or laptop, often older or in pain) | today's exercises from the plan · exercise guide (purpose, muscles, steps, common mistakes, demo video) · camera setup check · live session (skeleton, angle, rep counter, voice + on-screen correction) · pain score 0–10 after each exercise · session summary in Arabic / English · personal dashboard (sessions, scores, range of motion, charts) | P1–P9 |
| **Physiotherapist** (clinic, desktop first) | plan builder (exercises, sets, reps, target angle, days per week, rest, progression) · monitoring dashboard (active patients, adherence, recent and missed sessions, exercises with the most mistakes) · patient profile (ROM progress, accuracy trend, every session report) · alerts (high pain, sudden drop, missed sessions, getting worse, abnormal movement) | T1–T7 |
| **Everyone** | sign in with a role (patient / physiotherapist) · Arabic and English · privacy: the video never leaves the device, only numbers are sent · "an assistant, not a replacement" | S1–S2 |

---

## 2. Folder structure

```
design/
├── DESIGN.md                  this file
├── stitch/
│   ├── prompts.md             the exact Stitch prompt of every screen
│   └── screens.json           Stitch screen IDs and file names (for re-exporting)
├── tokens/
│   ├── tokens.css             colours, fonts, spacing, radii as CSS variables (frontend source of truth)
│   └── tokens.json            the same values as JSON
└── screens/
    ├── shared/
    │   ├── 01-landing/        desktop.png/.html, mobile.png/.html
    │   ├── 02-sign-in/        mobile, desktop
    │   ├── 03-therapist-sign-up/  desktop
    │   ├── 04-accept-invitation/  mobile
    │   ├── 05-forgot-password/    mobile
    │   └── 06-reset-password/     mobile
    ├── patient/
    │   ├── 01-welcome-consent/   mobile
    │   ├── 02-today/             mobile, desktop, mobile-ar (Arabic, right-to-left)
    │   ├── 03-exercise-guide/    mobile
    │   ├── 04-camera-setup/      mobile
    │   ├── 05-live-session/      mobile, desktop, mobile-ar, mobile-rest (rest between sets)
    │   ├── 06-pain-check/        mobile
    │   ├── 07-session-summary/   mobile
    │   ├── 08-progress/          mobile, desktop
    │   └── 09-settings/          mobile
    └── therapist/
        ├── 01-dashboard/         desktop, tablet, mobile
        ├── 02-patients/          desktop
        ├── 03-add-patient/       desktop
        ├── 04-patient-profile/   desktop, tablet
        ├── 05-session-report/    desktop
        ├── 06-plan-builder/      desktop
        └── 07-alerts/            desktop, mobile
```

Each screen folder holds `<device>.png` and `<device>.html` (`mobile`, `tablet`, `desktop`; `-ar` = Arabic).

---

## 3. Design system — "Clinical Calm"

Calm, clinical, encouraging and honest. It continues the look of the team's presentation (navy, light blue,
amber angle arc, Plus Jakarta Sans), but in a **light theme**, because patients use it in daylight, on phones,
often while tired or in pain. No gamification, no confetti, no emojis.

The values below are the source of truth. They are in [tokens/tokens.css](tokens/tokens.css) and
[tokens/tokens.json](tokens/tokens.json) for the frontend, and in the Stitch design system.

### Colour

| Token | Hex | Use |
|---|---|---|
| `primary` | `#1B2B4A` | navy: primary buttons, therapist sidebar, selected tab, key headings |
| `primary-hover` / `primary-tint` | `#24395F` / `#E8EDF5` | hover; selected rows and soft highlights |
| `secondary` | `#2F5E9E` | links, secondary actions, ROM chart line, info, focus ring |
| `accent` | `#E9A25A` | amber: **only** target-angle markers, angle arcs, progress toward a target. Never body text |
| `accent-ink` | `#8A4808` | amber text when it is really needed (warnings) |
| `bg` / `surface` / `surface-2` | `#F6F7F4` / `#FFFFFF` / `#EEF1F5` | page / cards / table headers and quiet panels |
| `border` | `#DCE2EA` | card and input borders |
| `ink` / `muted` | `#16233D` / `#5A6577` | text / secondary text |
| `good` (+ bg) | `#1F7A4D` (`#E6F4EC`) | correct rep, "On track", done |
| `error` (+ bg) | `#B3261E` (`#FBEAE8`) | mistake, "Alert", high pain, destructive |
| `warn` (+ bg) | `#8A4808` (`#FDF1E3`) | "Needs attention", missed sessions, performance drop |
| `stage-*` | `#0B111E` bg, `#C9D4E3` bones, `#34C77B` / `#FF5A4E` joints | **live camera view only** (dark, so the skeleton reads well over video) |

Status is never shown by colour alone: every chip and alert has an icon **and** a word
("On track", "Needs attention", "Alert", "Not started").

### Type

- **Plus Jakarta Sans** (Latin) and **IBM Plex Sans Arabic** (Arabic), both from Google Fonts.
- Body 16 px (patient screens 17–18 px), line height 1.5; labels 14 px semibold; headings 24–32 px bold.
- Big numbers use tabular figures: metric tiles 48 px, the live rep counter 96 px (readable from 2–3 m away).
- Sentence case. Short, plain sentences. Patients never see jargon without a number next to it
  ("Best knee angle 105° · target 110°", not "ROM 105").

### Shape, space, elevation

- 8 px grid (4, 8, 12, 16, 24, 32, 48, 64). 16 px side gutter on phones.
- Radius 12 px (cards, inputs), 8 px (small controls), pill (chips, segmented controls).
- Cards: white, 1 px `border`, very soft shadow. No gradients, no glass effects.
- Touch targets at least 48 px tall on patient screens; primary patient buttons 56 px.

### Components (shared by every screen)

| Component | Notes |
|---|---|
| **Brand mark** | line stick figure with joint dots and a small amber angle arc + wordmark "AI Physical Therapy". A placeholder until the team has a real logo |
| **Language switch** | pill `EN \| ع` in every top bar; switching flips the whole layout to right-to-left |
| **Buttons** | primary (navy fill), secondary (navy outline), text, destructive (red). One primary per view |
| **Status chip** | On track (green) · Needs attention (amber) · Alert (red) · Not started / Done (grey / green) |
| **Metric tile** | small label, big number, a short delta line ("+18° since week 1") |
| **Exercise card** | line illustration, name, "sets × reps · target", camera-view chip, status or Start button |
| **Rep strip** | one small square per repetition: green correct, red mistake |
| **Progress-to-target bar** | from rest angle to target, amber target marker, live position |
| **Feedback banner** | one message at a time on the camera view (from the exercise files), red tint for a mistake, green for "Good rep" |
| **Charts** | line charts with a light grid: ROM in blue, target as a dashed amber line, pain in red only where needed |
| **Alert card** | colour bar + icon + type chip, patient, the rule that fired, time, "Open patient" / "Mark resolved" |
| **Privacy note** | lock icon + "Your video never leaves your device. Only the numbers are sent to your physiotherapist." |

### Navigation

| Portal | Phone | Tablet | Desktop |
|---|---|---|---|
| Patient | top bar (brand, language) + bottom tabs **Today · Progress · Settings** | same as phone, wider cards | top navigation bar with the same three items |
| Physiotherapist | top bar (menu, alert bell) + bottom tabs **Dashboard · Patients · Alerts** | collapsed icon rail | navy sidebar **Dashboard · Patients · Alerts (badge)**, therapist name at the bottom; top bar with patient search |

The live session hides all navigation (full-screen camera view, only Pause / Finish / close).

### Responsive rules

- Breakpoints: phone `< 768 px`, tablet `768–1199 px`, desktop `≥ 1200 px`; content max width 1200 px.
- Patient portal is designed **phone first**; the therapist portal **desktop first**.
- Phone: one column, cards stack, tables become lists. Tablet: two columns, icon-rail sidebar.

### Arabic and right-to-left

- `<html lang="ar" dir="rtl">` on Arabic pages; the whole layout mirrors (navigation, progress bars,
  chevrons, the day row of the adherence card). Numbers stay Western digits (as in the exercise files) —
  see open question Q6.
- Live feedback messages come from the `ar` text in `prototype/exercises/*.json`.

### Accessibility

WCAG AA contrast (amber is never used for text on white), visible 2 px blue focus ring, labels on every
input, icon + word for every status, large tap targets, captions on the demo video, voice feedback can be
turned off and its speed changed.

---

## 4. Screens

22 screens, 34 files (each as PNG + HTML). Codes are used in the flows below. S3–S6 and the rest state of P5
were added in November 2026 for the web build (prompts at the end of [stitch/prompts.md](stitch/prompts.md)).

| # | Screen | What it shows | Versions (PNG · HTML) |
|---|---|---|---|
| S1 | Landing page | what the app does, how it works, for whom, privacy, sign in | [desktop](screens/shared/01-landing/desktop.png) · [mobile](screens/shared/01-landing/mobile.png) |
| S2 | Sign in | one form, role switch patient / physiotherapist, invitation note | [desktop](screens/shared/02-sign-in/desktop.png) · [mobile](screens/shared/02-sign-in/mobile.png) |
| S3 | Physiotherapist sign-up | name, work e-mail, password, language, terms; e-mail confirmation note | [desktop](screens/shared/03-therapist-sign-up/desktop.png) |
| S4 | Accept invitation | invited patient creates a password; one-time, 7-day link | [mobile](screens/shared/04-accept-invitation/mobile.png) |
| S5 | Forgot password | e-mail field, neutral "if an account exists" confirmation | [mobile](screens/shared/05-forgot-password/mobile.png) |
| S6 | Reset password | new password twice, mismatch error, signs out other devices | [mobile](screens/shared/06-reset-password/mobile.png) |
| P1 | Welcome and consent | first use: how it works, privacy, language, consent | [mobile](screens/patient/01-welcome-consent/mobile.png) |
| P2 | Today | week adherence, today's exercises from the plan, last session | [desktop](screens/patient/02-today/desktop.png) · [mobile](screens/patient/02-today/mobile.png) · [mobile (Arabic)](screens/patient/02-today/mobile-ar.png) |
| P3 | Exercise guide | demo video, why, muscles, steps, common mistakes | [mobile](screens/patient/03-exercise-guide/mobile.png) |
| P4 | Camera setup check | phone placement, joints-visible checklist | [mobile](screens/patient/04-camera-setup/mobile.png) |
| P5 | Live session | skeleton, live angle, rep counter, progress to target, feedback; rest countdown between sets | [desktop](screens/patient/05-live-session/desktop.png) · [mobile](screens/patient/05-live-session/mobile.png) · [mobile (Arabic)](screens/patient/05-live-session/mobile-ar.png) · [rest between sets](screens/patient/05-live-session/mobile-rest.png) |
| P6 | Pain check | 0–10 scale after the exercise, high-pain safety message | [mobile](screens/patient/06-pain-check/mobile.png) |
| P7 | Session summary | accuracy, reps, best angle vs target, mistakes, written summary | [mobile](screens/patient/07-session-summary/mobile.png) |
| P8 | My progress | sessions, best angle over weeks vs target, accuracy, pain | [desktop](screens/patient/08-progress/desktop.png) · [mobile](screens/patient/08-progress/mobile.png) |
| P9 | Settings | language, voice, text size, reminders, privacy, sign out | [mobile](screens/patient/09-settings/mobile.png) |
| T1 | Dashboard | KPIs, needs your attention, recent sessions, most mistakes | [desktop](screens/therapist/01-dashboard/desktop.png) · [tablet](screens/therapist/01-dashboard/tablet.png) · [mobile](screens/therapist/01-dashboard/mobile.png) |
| T2 | Patients | list with adherence, accuracy trend, pain, status, add patient | [desktop](screens/therapist/02-patients/desktop.png) |
| T3 | Add patient | dialog: details, side, language, email invitation | [desktop](screens/therapist/03-add-patient/desktop.png) |
| T4 | Patient profile | ROM vs target, accuracy and pain trends, plan, sessions | [desktop](screens/therapist/04-patient-profile/desktop.png) · [tablet](screens/therapist/04-patient-profile/tablet.png) |
| T5 | Session report | per-rep angles, mistakes, patient summary, PDF | [desktop](screens/therapist/05-session-report/desktop.png) |
| T6 | Plan builder | weekly plan: exercises, sets, reps, target, days, rest, progression | [desktop](screens/therapist/06-plan-builder/desktop.png) |
| T7 | Alerts | open / resolved alerts with the rule that fired, alert rules | [desktop](screens/therapist/07-alerts/desktop.png) · [mobile](screens/therapist/07-alerts/mobile.png) |

Every PNG has an `.html` file next to it with the same name. Stitch IDs of the final versions are in
[stitch/screens.json](stitch/screens.json).

**Export sizes:** PNGs are rendered at 2×: phone screens are 780 px wide (390 px layout), desktop and tablet
screens 2560 px wide (1280 px layout). Stitch renders "tablet" at 1280 px, so the tablet files show the
collapsed icon-rail layout at the top of the tablet range; check them again at 834–1024 px when building.

### Using the HTML exports

- They are **Tailwind (CDN) pages** with Google Fonts and Material Symbols icons. Use them for structure,
  spacing and copy; do not ship them as-is.
- Their Tailwind colour config is Stitch's generated tonal palette (for example `primary: #041634`), which
  is close to but not the same as our tokens. **Map every colour to [tokens/tokens.css](tokens/tokens.css).**
- Charts, the skeleton overlay and the camera view are static drawings; the real ones come from the chart
  library and the MediaPipe overlay.

### Review results (done after export)

All 29 screens were checked side by side, and all visible text was scanned by a script.

| Check | Result |
|---|---|
| Same colours, type, radii, cards, chips and buttons on every screen | ✅ |
| Patient navigation: Today · Progress · Settings on every patient screen | ✅ |
| Therapist navigation: Dashboard · Patients · Alerts on every therapist screen (sidebar / icon rail / bottom tabs) | ✅ after a fix round (Stitch had added "Protocols", "Analytics", "Settings") |
| Privacy line and "does not diagnose" line present and in plain words | ✅ |
| No invented claims (Stitch had added "HIPAA & GDPR compliant", "calibrated model", "30 FPS · 0 ms latency", version numbers, "verified by clinicians") | ✅ removed in a fix round; the content rules are now in the Stitch design system |
| Sample data consistent (names, conditions, weeks, the 89% / 17 of 20 / 105° session) | ✅ after fixes |
| Arabic screens fully right-to-left, Arabic font | ✅ (see known issues) |
| Phone screens at phone width | ✅ after the live session and Arabic Today were regenerated |

**Known issues left in the mockups** (fix them in code, not worth another Stitch round):
1. **Arabic Today (P2-ar):** the weekly progress bar fills from the left; in the app it must fill from the
   right. The Arabic "last session" card still says "yesterday" (English says "Today, 08:42").
2. **Brand mark:** Stitch used a generic person icon instead of the stick figure with the amber angle arc.
   A real logo is still needed (Q14).
3. **Live session (P5, phone):** the Finish button is green; per the system it should be the secondary
   (outlined) style, so that Pause and Finish read as one pair.
4. **Small extras Stitch added** that are not decided requirements and can be dropped: "Export roster",
   "Send SMS reminders", patient IDs like `#PT-1082`, "Invite patient" next to "Add patient". Keep them
   only if the team wants them (see Q9, Q10). The patient profile's "Sessions", "Plan" and "Notes" tabs
   are drawn as tabs only; their content is not designed (Sessions and Plan reuse T4/T6 content).
5. Exercise pictures are AI-drawn placeholders; replace them with the team's own illustrations.

---

## 5. Main user flows

### Patient — first use (once)
1. The physiotherapist adds the patient (T3); the patient gets an invitation link by email (see Q1).
2. **Sign in** (S2, role "I'm a patient") → **Welcome and consent** (P1): how it works, privacy, language
   choice, two consent boxes → **Today** (P2).

### Patient — a daily exercise session (the core loop, guide chapter 2)
1. **Today** (P2): this week's adherence, today's exercises from the plan → tap **Start** on an exercise.
2. **Exercise guide** (P3): why, muscles, steps, common mistakes, demo video → **Set up camera**.
3. **Camera setup** (P4): where to put the phone; a checklist turns green when the needed joints are seen
   (from the exercise's `required` joints). Start is enabled only when all are visible.
4. **Live session** (P5): skeleton overlay, live angle, rep counter, progress to target, one feedback
   message at a time (screen + voice). Pause / Finish. Between sets: rest countdown (see Q7).
5. **Pain check** (P6): 0–10. If 7 or more → the "stop and contact your physiotherapist" message, and an
   alert is raised for the therapist.
6. **Session summary** (P7): accuracy, reps correct, best angle vs target, mistakes, the plain-language
   summary (Arabic or English), "only numbers were shared" → back to **Today**.

### Patient — checking progress
**Progress** tab (P8): sessions done vs planned, best angle over the weeks with the dashed target line,
accuracy and pain trends, recent sessions → a session opens its summary (P7).

### Physiotherapist — new patient and plan
**Patients** (T2) → **Add patient** (T3) → **Plan builder** (T6): pick exercises from the library, set sets,
reps, target angle, days per week, rest and a progression rule per week → **Publish to patient**. The plan
appears on the patient's **Today** (P2).

### Physiotherapist — daily monitoring and alerts
**Dashboard** (T1): KPIs, "Needs your attention", recent sessions, exercises with the most mistakes →
**Review** an alert → **Alerts** (T7) or straight to the **Patient profile** (T4) → open a **Session report**
(T5) → act (call the patient outside the app, **Edit plan** in T6) → **Mark resolved**.

### Physiotherapist — reviewing a patient
**Patients** (T2) → **Patient profile** (T4): ROM chart against the target, accuracy and pain trends,
current plan, sessions → **Session report** (T5) with every repetition → **Download PDF** or **Edit plan**.

### Shared
- **Language:** the `EN | ع` pill on every screen switches the whole UI (and the voice) and mirrors the
  layout. The patient's choice is also saved in Settings (P9).
- **Sign out:** patient Settings (P9); therapist menu under their name in the sidebar.

---

## 6. Sample data used in the screens (all fictional)

| | |
|---|---|
| Physiotherapist | Dr. Salma Adel, PT — 12 active patients, 4 open alerts |
| Main patient | Ahmed Mahmoud, 34 — right knee, ACL reconstruction, week 4 of 8. Plan: knee extension 2×10 target 110° (5 days/week), mini squat 2×10 knee 100°, sit-to-stand 2×8 (3 days/week) |
| Session report | the proposal's example: knee extension, 10 min, 20 reps (17 correct), best 105° of 110°, accuracy 89%, incomplete extension ×2, too fast ×1, pain 3/10 |
| Note (web build) | the mockups' knee numbers (105° of 110°) follow an angle scale a camera cannot produce. The app measures the inner hip-knee-ankle angle (90° with the lower leg hanging, 180° straight): the same session reads **165° of 170°**. Everything else on the mockups stays |
| Other patients | Mariam Fathy (left frozen shoulder, week 2, performance drop) · Omar Said (knee replacement, week 8, high pain 7 and 8) · Youssef Kamal (right elbow after fracture, week 6, getting worse) · Laila Mostafa (rotator cuff repair, week 3, missed sessions) · Hana Ibrahim (right ankle sprain, week 5, on track) |
| Exercises | the prototype's squat, shoulder abduction and elbow flexion, the two planned ones (forward arm raise, sit-to-stand) and the proposal's knee extension |
| Live messages | from `prototype/exercises/*.json`, e.g. "Go a little deeper." / "انزل أعمق قليلًا." |
| Alert rules | the five example rules of guide chapter 27 |

---

## 7. Design decisions taken (and why)

| # | Decision | Why |
|---|---|---|
| D1 | **Light theme** for the app; the dark presentation look is kept only for the live camera view | patients use it at home in daylight, often older or tired; dark text on light reads best. The camera stage stays dark so the skeleton stands out on video |
| D2 | **Patient portal phone first, therapist portal desktop first** | patients put a phone or laptop next to them; therapists work at a clinic desk |
| D3 | **One sign-in page** with a role switch, not two login pages | the guide has one `POST /auth/login` with two roles |
| D4 | **Three patient tabs only** (Today, Progress, Settings) | patients should never hunt for the next exercise; everything else hangs off Today |
| D5 | **Live session shows one message at a time** and a big counter | guide chapter 22: priority + cool-down, readable from 2–3 m |
| D6 | **Camera setup blocks Start** until the needed joints are visible | a 2D camera only measures angles in the right position (README "Important limits") |
| D7 | **Pain ≥ 7 shows a stop message** and raises an alert | proposal objective 7 and guide chapter 29 |
| D8 | **The plain-language summary is labelled** "written automatically from your numbers" | honesty about the LLM part; it is not in the live loop (guide chapter 23) |
| D9 | **"Thresholds are examples"** warning in the plan builder and alert rules | every threshold must be confirmed by a physiotherapist (README) |
| D10 | Amber is an accent only; status always = icon + word + colour | contrast (WCAG AA) and colour-blind users |
| D11 | Patients are **invited by their therapist** (no public sign-up) | keeps "therapists see only their own patients" simple. Needs confirmation: Q1 |

---

## 8. Open questions and missing requirements

These are not decided anywhere in the project documents. The designs use the option marked "assumed";
please confirm or change before the frontend is built.

| # | Question | Assumed in the designs |
|---|---|---|
| Q1 | How does a patient get an account: therapist invite, clinic code, or self sign-up? | therapist adds the patient, the patient gets an email invitation link (T3, S2) |
| Q2 | Is there an **admin** role (manage therapists, edit the exercise library and thresholds)? The guide says "an admin or therapist can adjust thresholds" | no admin screens designed; the exercise library is read-only inside the plan builder |
| Q3 | Who records the **demo videos**, and in which language? | a 16:9 video placeholder per exercise (P3) |
| Q4 | Final exercise list (proposal: knee extension; prototype: squat, shoulder abduction, elbow flexion; README next step: + forward arm raise, sit-to-stand) | the six above appear in the sample data |
| Q5 | Format of **progression rules** ("raise target by 5° when accuracy ≥ 85% for 3 sessions"?) | one editable sentence per exercise (T6) |
| Q6 | Arabic digits: Western (0–9) or Eastern Arabic (٠–٩)? | Western digits, as in the exercise files |
| Q7 | Rest between sets: automatic countdown or the patient taps "Next set"? | not drawn yet; rest time is shown in the guide and plan |
| Q8 | Default language for new patients: Arabic or English? | chosen on the welcome screen (P1) |
| Q9 | Reminders / notifications (email, push, WhatsApp) for missed sessions? | only a "Reminders" setting row (P9); no notification design |
| Q10 | Can the therapist message the patient inside the app? | no; the therapist contacts the patient outside the app |
| Q11 | Password reset and email verification flows | "Forgot password?" link only; flow not drawn |
| Q12 | PDF report content and layout | a "Download PDF" button (T4, T5); layout not drawn |
| Q13 | Dark mode for the app? | not designed (light only) |
| Q14 | A real **logo** and final product name | a placeholder stick-figure mark + "AI Physical Therapy" |
| Q15 | Consent and privacy notice text (Egypt's Personal Data Protection Law 151/2020 treats health data as sensitive) | short placeholder wording on P1 and P9; the legal text must be written |

---

## 9. Remaining tasks before the frontend

1. **Review and approve** the screens and the open questions above (Q1–Q15) with the team, and with a
   physiotherapist for the clinical wording (messages, pain scale, alert rules).
2. ~~Write `SPEC.md`~~: done, see [../SPEC.md](../SPEC.md) (November 2026).
3. ~~Draw forgot / reset password, invitation acceptance, therapist sign-up and the rest-between-sets
   state~~: done (S3–S6, P5 `mobile-rest`).
4. **States not drawn** in the static screens (the frontend must still build them): loading skeletons, empty
   states (no plan yet, no sessions yet, no alerts), errors (camera permission denied, no camera, network
   lost during upload, weak device / low FPS warning), and the 404 page.
5. Replace the placeholder logo; pick the final demo videos and exercise illustrations.
6. Check the Arabic copy with a native speaker (all Arabic text in the screens is a first draft).
7. Run an accessibility pass on the built pages (contrast, keyboard, screen reader, 200% zoom).

---

## 10. Changing a screen

1. Open the Stitch project "AI Physical Therapy — Web App" (the team member who owns the Stitch account can
   share it).
2. Edit the screen in Stitch, or paste its prompt from [stitch/prompts.md](stitch/prompts.md) with the change.
   Keep the design system "AI Physical Therapy — Clinical Calm" applied.
3. Export the new PNG and HTML into the same folder and file name, and update `stitch/screens.json`.
4. If a colour, font or spacing value changes, change it in **both** `tokens/tokens.css` and
   `tokens/tokens.json`, the Stitch design system, and section 3 of this file.
