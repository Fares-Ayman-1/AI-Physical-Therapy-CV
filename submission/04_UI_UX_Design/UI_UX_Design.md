# UI/UX Design

This part presents the user interface of the AI Physical Therapy web app. It has two portals:

- the **patient portal**, used at home on a phone or laptop;
- the **physiotherapist portal**, used at the clinic.

It covers:

- the users and their main tasks;
- the information architecture;
- the user flows;
- the design system;
- every designed screen;
- the decisions taken and the questions still open.

The screens were designed in **Google Stitch** and exported as PNG pictures and HTML code. All names and
numbers in the screens are **fictional sample data**. The same data is in the sample database of Part 3.

| In this folder | What it is |
|-----------------------|------------------------------------------------------------|
| `UI_UX_Design.pdf` / `.docx` / `.md` | this document |
| `index.html` | **an offline gallery of all 29 screen files**: open it in a browser, click a picture for full size, or "HTML" for the code export |
| `screens/` | the 29 designs: `shared/`, `patient/`, `therapist/`, one folder per screen, each with `<device>.png` and `<device>.html` |
| `tokens/` | the design system as CSS variables and JSON (the frontend's source of truth) |
| `figures/` | the pictures used in this document (smaller copies; long pages cut into columns) |

The full design notes, the Stitch prompt of every screen and the screen IDs live in the repository's
`design/` folder (`DESIGN.md`, `stitch/prompts.md`, `stitch/screens.json`).

## 1. Design goals

1. **Clear for people in pain.** Many patients are older, tired or recovering from surgery. Big text,
   one main action per screen, and plain words. Patients see "Best knee angle 105° · target 110°",
   never "ROM 105".
2. **Correct in the moment.** During an exercise, the screen is mostly camera. It shows one feedback
   message at a time, a huge rep counter, and the angle with its target. It must be readable from 2–3
   metres away.
3. **Honest and safe.** The app assists the physiotherapist and never diagnoses. Thresholds are labelled
   as examples. High pain stops the session and alerts the therapist. Automatic summaries are labelled
   "written automatically from your numbers".
4. **Private by design.** The video never leaves the device. The screens say so where it matters:
   welcome, Today, summary and settings.
5. **Efficient for the therapist.** "Who needs my attention today?" is answered on the first screen.
   Every number can be traced down to the single repetition.
6. **Arabic and English, equally.** Every screen works right-to-left. The Arabic font is chosen for
   Arabic, not a fallback.
7. **One consistent system.** The same colours, type, cards, chips and navigation on all 29 screens.

## 2. Users and their main tasks

The users are described as personas in Part 2: Ahmed (34, after knee surgery), Omar (67, after knee
replacement) and Dr. Salma Adel (physiotherapist).

| User | Device | Main tasks |
|----------------|----------------------|--------------------------------------------------------------|
| Patient | phone first, also a laptop webcam | see today's exercises · learn an exercise · place the camera · exercise with live correction · log pain · read the summary · see progress · change language, voice and text size |
| Physiotherapist | desktop first, also tablet and phone | see who needs attention · follow each patient's progress · open a session report · add a patient · build and publish a weekly plan · review and resolve alerts |

## 3. Information architecture

![Sitemap: one sign-in for both roles, then the patient portal (three tabs) or the physiotherapist portal (three sections).](figures/sitemap.png)

| Portal | Phone | Tablet | Desktop |
|------------|------------------------------|--------------------|------------------------------------------|
| Patient | top bar (brand, language) + bottom tabs **Today · Progress · Settings** | same as phone, wider cards | top navigation bar with the same three items |
| Physiotherapist | top bar (menu, alert bell) + bottom tabs **Dashboard · Patients · Alerts** | collapsed icon rail | navy sidebar **Dashboard · Patients · Alerts (badge)**, the therapist's name at the bottom; top bar with patient search |

The live session hides all navigation: the camera view fills the screen, with only Pause, Finish and close.

## 4. User flows

![Patient, first use: the physiotherapist adds the patient, the patient accepts the invitation, signs in and gives consent once.](figures/flow_first_use.png)

![Patient, daily session: the core loop of the app. The red step is the safety check.](figures/flow_session.png)

![Physiotherapist, new patient and plan. Dashed = a step whose screen or rule is still open.](figures/flow_plan.png)

![Physiotherapist, daily monitoring: from the dashboard to the single repetition, then action.](figures/flow_monitoring.png)

**Shared behaviour.**

- The language pill `EN | ع` is on every screen. It switches the whole interface and the voice, and
  mirrors the layout.
- The patient's language choice is saved in Settings.
- Sign out is in the patient's Settings, and in the physiotherapist's menu.

## 5. Design system: "Clinical Calm"

The look is calm, clinical, encouraging and honest. It continues the team's presentation (navy, light
blue, the amber angle arc), in a **light theme**, because patients use the app in daylight, on phones.
There is no gamification, no confetti and no emojis. The values are in `tokens/tokens.css` and
`tokens/tokens.json`, and in the Stitch design system.

![The design system: colours with their use, the type scale, and the main components.](figures/design_system.png "w=150")

| Area | Rules |
|----------------|------------------------------------------------------------------|
| Colour | navy `#1B2B4A` for primary actions and navigation; blue `#2F5E9E` for links and charts; amber `#E9A25A` **only** for targets and angle arcs, never for text; status colours green / amber / red, always with an icon and a word |
| Type | Plus Jakarta Sans (Latin), IBM Plex Sans Arabic (Arabic). Body 16 px (17–18 px on patient screens); headings 24–32 px; metric numbers 48 px; the live rep counter 96 px |
| Shape and space | 8 px grid; 16 px side margin on phones; radius 12 px for cards and inputs; white cards with a 1 px border and a very soft shadow; no gradients |
| Touch | targets at least 48 px tall on patient screens; main patient buttons 56 px |
| Camera stage | the live view only: dark background `#0B111E`, light bones, green joints when right, red when wrong, amber arc at the measured angle |

**Shared components:**

- brand mark;
- language switch;
- buttons (primary, secondary, text, destructive);
- status chip;
- metric tile;
- exercise card;
- rep strip (one square per repetition);
- progress-to-target bar;
- feedback banner;
- charts (target as a dashed amber line);
- alert card;
- privacy note.

### Responsive layout

| Breakpoint | Layout |
|-------------------|------------------------------------------------------------------|
| Phone `< 768 px` | one column; cards stack; tables become lists; bottom tabs |
| Tablet `768–1199 px` | two columns; the therapist sidebar becomes an icon rail |
| Desktop `≥ 1200 px` | full sidebar or top navigation; multi-column dashboards; content max width 1200 px |

The patient portal is designed **phone first** and the physiotherapist portal **desktop first**.

### Arabic and right-to-left

- Arabic pages use `<html lang="ar" dir="rtl">`. The whole layout mirrors: navigation, progress bars,
  chevrons, and the day row of the adherence card.
- Live feedback messages come from the Arabic text of the exercise files, for example "انزل أعمق قليلًا."
  ("Go a little deeper.").
- Numbers use Western digits for now (open question Q6).

### Accessibility

- WCAG AA contrast; amber is never used for text on white.
- A visible 2 px blue focus ring.
- A label on every input.
- Icon plus word for every status, never colour alone.
- Large tap targets.
- Captions on the demo videos.
- Voice feedback can be turned off, and its speed changed.

## 6. Screens

**18 screens, 29 files.** Codes: S = shared, P = patient, T = physiotherapist. The full-size files are in
`screens/`, and `index.html` shows them all.

**From wireframe to mockup.** No separate low-fidelity wireframes were drawn. Each screen was first
written as a precise text specification: layout, content, sample data and navigation. These
specifications are in `design/stitch/prompts.md` and played the role of wireframes. Each one was turned
directly into a high-fidelity mockup in Stitch, then checked and corrected.

### 6.1 Shared screens

**S1 Landing page:** what the app does (watches, counts, corrects, reports), how it works, the two
portals, the privacy promise, and sign in.

![S1 Landing page, desktop. The long page is shown in two columns.](figures/S1-desktop.jpg)

![S1 Landing page, phone, shown in three columns.](figures/S1-phone.jpg "h=150")

**S2 Sign in:** one form for both roles, with a patient / physiotherapist switch. New patients are told
that their physiotherapist sends them an invitation.

![S2 Sign in, desktop.](figures/S2-desktop.jpg "w=150")

![S2 Sign in, phone.](figures/S2-phone.jpg "h=130")

### 6.2 Patient portal

**P1 Welcome and consent** (first use, once): how the app works, the privacy promise, the language
choice, and two consent boxes. "Continue" is enabled only when both are ticked.

![P1 Welcome and consent, phone.](figures/P1-phone.jpg "h=150")

**P2 Today:** the home screen. It shows this week's adherence, today's exercises from the plan (done,
start, not started) and the last session. Shown in English and in Arabic (right to left).

![P2 Today, phone: English (left) and Arabic, right-to-left (right).](figures/P2-phone.jpg "h=150")

![P2 Today, desktop.](figures/P2-desktop.jpg "w=160")

**P3 Exercise guide:** demo video, why the exercise helps, the muscles worked, numbered steps, and the
common mistakes.

![P3 Exercise guide, phone.](figures/P3-phone.jpg "h=150")

**P4 Camera setup check:** where to put the phone, and a checklist that turns green when the needed
joints are visible. "Start session" waits for it.

![P4 Camera setup check, phone.](figures/P4-phone.jpg "h=150")

**P5 Live session:** the core screen. It shows the camera view with the skeleton, the live angle with
an amber arc, a big rep counter, the progress-to-target bar and one feedback message at a time.

![P5 Live session, phone: English and Arabic.](figures/P5-phone.jpg "h=150")

![P5 Live session, laptop webcam (desktop), with the last repetitions in the side panel.](figures/P5-desktop.jpg "w=160")

**P6 Pain check:** a 0–10 scale after each exercise, and an optional note. At 7 or more, the patient
sees "stop for today and contact your physiotherapist", and an alert is raised.

![P6 Pain check, phone.](figures/P6-phone.jpg "h=150")

**P7 Session summary:** accuracy, reps (correct / total), best angle against the target, pain, what to
work on, the written summary (Arabic or English), and the rep strip.

![P7 Session summary, phone.](figures/P7-phone.jpg "h=150")

**P8 My progress:** sessions done against planned, the best angle over the weeks with the dashed target
line, accuracy and pain trends, and recent sessions.

![P8 My progress, phone.](figures/P8-phone.jpg "h=150")

![P8 My progress, desktop.](figures/P8-desktop.jpg "w=165")

**P9 Settings:** language, voice on / off and speed, text size, camera, reminders, privacy (what is
shared, download my data), and sign out.

![P9 Settings, phone.](figures/P9-phone.jpg "h=150")

### 6.3 Physiotherapist portal

**T1 Dashboard:**

- KPI tiles: active patients, adherence, sessions today, open alerts;
- "Needs your attention";
- recent sessions;
- the exercises with the most mistakes.

![T1 Dashboard, desktop.](figures/T1-desktop.jpg "w=165")

![T1 Dashboard, tablet (icon rail).](figures/T1-tablet.jpg "w=165")

![T1 Dashboard, phone.](figures/T1-phone.jpg "h=150")

**T2 Patients:** each patient's condition, plan week, adherence, last session, accuracy trend, average
pain and status, plus "Add patient".

![T2 Patients, desktop.](figures/T2-desktop.jpg "w=165")

**T3 Add patient:** a dialog for details, affected side and preferred language. The patient receives an
e-mail invitation, and the therapist goes straight to the plan builder.

![T3 Add patient, desktop.](figures/T3-desktop.jpg "w=150")

**T4 Patient profile:** range of motion against the target, accuracy and pain trends, the current plan,
and recent sessions with their reports.

![T4 Patient profile, desktop.](figures/T4-desktop.jpg "w=165")

![T4 Patient profile, tablet.](figures/T4-tablet.jpg "w=165")

**T5 Session report:** the peak angle of every repetition against the target, a repetition table, the
mistakes with their quality group, the summary sent to the patient, and a PDF download.

![T5 Session report, desktop.](figures/T5-desktop.jpg "w=165")

**T6 Plan builder:**

- an exercise library on the left;
- for each week, the exercises with sets, reps, target angle, days per week, rest and a progression
  rule;
- "Thresholds are examples — confirm before use";
- Publish.

![T6 Plan builder, desktop.](figures/T6-desktop.jpg "w=165")

**T7 Alerts:** open and resolved alerts, each with the rule that fired, and the list of alert rules.

![T7 Alerts, desktop.](figures/T7-desktop.jpg "w=165")

![T7 Alerts, phone.](figures/T7-phone.jpg "h=150")

## 7. Review of the designs

All 29 screens were checked side by side, and all their visible text was scanned by a script.

| Check | Result |
|------------------------------------------------|------------------------------------------|
| Same colours, type, radii, cards, chips and buttons on every screen | passed |
| Patient navigation Today · Progress · Settings on every patient screen | passed |
| Physiotherapist navigation Dashboard · Patients · Alerts on every therapist screen | passed after a fix round (Stitch had added extra items) |
| Privacy line and "does not diagnose" line present, in plain words | passed |
| No invented claims (Stitch had added compliance badges, accuracy and speed claims, version numbers) | passed after a fix round; the content rules are now part of the Stitch design system |
| Sample data consistent (names, conditions, weeks, the 89% / 17 of 20 / 105° session) | passed after fixes; checked again against the database in Part 3 |
| Arabic screens fully right-to-left, with the Arabic font | passed (see the known issues) |
| Phone screens at phone width | passed after two screens were regenerated |

**Known issues left in the mockups.** These are to be fixed in code, not in Stitch:

1. **Arabic Today (P2):** the weekly progress bar fills from the left; in right-to-left it must fill
   from the right. The Arabic "last session" card says "yesterday" while the English one says
   "Today, 08:42".
2. **Weekday labels:** the mockups call 28 October 2026 a Tuesday (T1, P7, P8, T5). It is a Wednesday;
   26 and 27 October are a Monday and a Tuesday. In the app, dates come from the data, so this fixes
   itself.
3. **Brand mark:** Stitch used a generic person icon instead of the stick figure with the amber angle
   arc. A real logo is still needed (Q14).
4. **Live session (P5, phone):** the Finish button is green; it should be the secondary (outlined)
   style, so that Pause and Finish read as one pair.
5. **Small extras Stitch added** that are not agreed requirements: "Export roster", "Send SMS reminders",
   patient IDs like `#PT-1082`, and "Invite patient" next to "Add patient". Keep them only if the team
   wants them (Q9, Q10).
6. The patient profile's Sessions, Plan and Notes tabs are drawn as tabs only.
7. Exercise pictures are AI-drawn placeholders, to be replaced with the team's own illustrations.

## 8. Design decisions

| # | Decision | Why |
|-----|------------------------------------|--------------------------------------------------------|
| D1 | **Light theme**; the dark look only for the live camera view | patients use the app at home in daylight; the dark stage makes the skeleton stand out on video |
| D2 | **Patient portal phone first; therapist portal desktop first** | patients put a phone next to them; therapists work at a clinic desk |
| D3 | **One sign-in page** with a role switch | one login endpoint with two roles (technical guide ch. 26) |
| D4 | **Three patient tabs only** (Today, Progress, Settings) | patients should never hunt for the next exercise |
| D5 | **One feedback message at a time** and a big counter | priority and cool-down (guide ch. 22); readable from 2–3 m |
| D6 | **Camera setup blocks Start** until the needed joints are visible | a 2D camera measures angles correctly only from the right position |
| D7 | **Pain 7 or more shows a stop message** and raises an alert | proposal objective 7; guide ch. 29 |
| D8 | The written summary is labelled **"written automatically from your numbers"** | honesty about the language-model part, which is not in the live loop |
| D9 | **"Thresholds are examples"** in the plan builder and alert rules | every threshold must be confirmed by a physiotherapist |
| D10 | Amber is an accent only; status = icon + word + colour | contrast (WCAG AA) and colour-blind users |
| D11 | Patients are **invited by their physiotherapist** (no public sign-up) | keeps "therapists see only their own patients" simple; needs confirmation (Q1) |

## 9. Open questions

These are not decided anywhere in the project documents. The designs use the option marked "assumed".
They must be confirmed before the frontend is built (week 5 in Part 1).

| # | Question | Assumed in the designs |
|-----|------------------------------------------|------------------------------------------------|
| Q1 | How does a patient get an account: therapist invitation, clinic code, or self sign-up? | the therapist adds the patient; the patient gets an e-mail invitation link |
| Q2 | Is there an **admin** role (manage therapists, edit the exercise library and thresholds)? | no admin screens; the exercise library is read-only in the plan builder |
| Q3 | Who records the demo videos, and in which language? | a 16:9 video placeholder per exercise |
| Q4 | The final exercise list | six exercises in the sample data |
| Q5 | The format of progression rules | one editable sentence per exercise |
| Q6 | Arabic digits: Western (0–9) or Eastern Arabic (٠–٩)? | Western digits, as in the exercise files |
| Q7 | Rest between sets: automatic countdown, or the patient taps "Next set"? | not drawn yet; the rest time is shown in the guide and the plan |
| Q8 | Default language for new patients | chosen by the therapist (T3) and on the welcome screen (P1) |
| Q9 | Reminders (e-mail, push, WhatsApp) for missed sessions? | only a "Reminders" setting row |
| Q10 | Can the therapist message the patient inside the app? | no; contact happens outside the app |
| Q11 | Password reset and e-mail verification flows | a "Forgot password?" link only |
| Q12 | PDF report content and layout | a "Download PDF" button only |
| Q13 | Dark mode for the app? | not designed (light only) |
| Q14 | A real logo and the final product name | a placeholder mark and "AI Physical Therapy" |
| Q15 | Consent and privacy notice text (Law 151/2020) | short placeholder wording on P1 and P9 |

## 10. Remaining design work before the frontend

1. **Approve** the screens and answer Q1–Q15 with the team. Clinical wording (messages, pain scale, alert
   rules) goes to a physiotherapist.
2. **Draw the missing screens** once Q1, Q7 and Q11 are answered:
   - forgot / reset password;
   - invitation acceptance (create password);
   - the rest-between-sets state.
3. **Build the states** that static mockups cannot show:
   - loading;
   - empty: no plan yet, no sessions yet, no alerts;
   - errors: camera permission denied, no camera, network lost while saving, weak device / low frame
     rate;
   - the 404 page.
4. Replace the placeholder logo and exercise pictures; record the demo videos.
5. Have native speakers check the Arabic text (all Arabic in the screens is a first draft).
6. Run an accessibility pass on the built pages: contrast, keyboard, screen reader, 200% zoom.

**Changing a screen later.**

- Edit it in the Stitch project "AI Physical Therapy — Web App", with the design system "Clinical Calm"
  applied. The prompt of every screen is in `design/stitch/prompts.md`.
- Export the PNG and HTML into the same folder and file name.
- Keep `design/tokens/` and the Stitch design system in step.
