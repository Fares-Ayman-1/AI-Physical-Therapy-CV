# Stitch prompts

The exact prompts used to generate each screen in the Stitch project "AI Physical Therapy — Web App",
with the design system "AI Physical Therapy — Clinical Calm" applied (see `../DESIGN.md`).
Paste a prompt into Stitch (same project, same design system) to regenerate or vary a screen.

**After generation, every screen except the phone sign-in got one text-fix edit in Stitch** (remove invented
claims such as "HIPAA & GDPR compliant" or "30 FPS", keep the therapist navigation to Dashboard · Patients ·
Alerts, keep sample data consistent). Those rules are now part of the design system's "Content rules",
so new generations follow them. The phone live session (EN) and the Arabic Today and live session were
regenerated at real phone width. The final screen IDs are in `screens.json`.

Sample people used everywhere (all fictional):
- Patient **Ahmed Mahmoud**, 34 — right knee, after ACL surgery, week 4 of 8.
- Physiotherapist **Dr. Salma Adel, PT**.
- Other patients: Mariam Fathy (left frozen shoulder, week 2), Omar Said (knee replacement, week 8),
  Youssef Kamal (right elbow after fracture, week 6), Laila Mostafa (rotator cuff repair, week 3),
  Hana Ibrahim (right ankle sprain, week 5).

Exercises used (the prototype's three plus the two planned ones, and the proposal's knee extension):
knee extension (side camera, target 110°), mini squat (side, knee 100°), sit-to-stand (front),
shoulder abduction (front, 150°), forward arm raise (side, 160°), elbow flexion (side, 50°).
Live messages come from `prototype/exercises/*.json`.

---

## Shared

### shared/01-landing — desktop
Public landing page (desktop 1440px, English). Calm clinical marketing page for a university graduation project, not a commercial product.
Top nav: brand mark (line stick figure with joint dots and small amber angle arc) + "AI Physical Therapy"; links "How it works", "For patients", "For physiotherapists", "Privacy"; language pill "EN | ع"; navy button "Sign in".
Hero (two columns): left — eyebrow "Home rehab, coached by your camera"; headline "Your phone camera becomes your home exercise coach"; paragraph "It watches each exercise, counts every repetition, corrects your form out loud in Arabic or English, and sends the numbers to your physiotherapist."; buttons "Sign in" (navy) and "How it works" (outline). Right — a phone mockup showing a dark camera view of a person in side view doing a knee extension, a light skeleton overlay with green joint dots, an amber angle arc at the knee reading "105°", a big counter "7 / 10", and a feedback pill "Straighten your knee a little more".
Section "How it works" — 4 steps in a row with line icons: 1 "Watches" — finds your joints through the camera; 2 "Counts" — counts every repetition; 3 "Corrects" — speaks up when your form slips; 4 "Reports" — sends the numbers, never the video, to your physiotherapist.
Section with two cards: "For patients" (today's plan, live coaching, pain check, your progress) and "For physiotherapists" (plan builder, monitoring dashboard, patient history, alerts).
Privacy band (navy background, white text): lock icon, "Your video never leaves your device. Only numbers are sent: angles, repetitions, mistakes and pain score."
Footer: "An assistant to your physiotherapist, not a replacement. It does not diagnose." and "DEPI graduation project · 2026".

### shared/01-landing — mobile
Same landing page as the desktop version, mobile layout: hamburger menu, stacked hero with the phone mockup below the text, the 4 steps as a vertical list, the two audience cards stacked, the navy privacy band, footer.

### shared/02-sign-in — mobile
Sign-in screen (mobile, English), shared by patients and physiotherapists.
Top: brand mark + "AI Physical Therapy", language pill "EN | ع" at top right.
Headline "Welcome back". Subline "Sign in to continue your rehab plan."
Segmented control: "I'm a patient" (selected) and "I'm a physiotherapist".
Fields: "Email" (ahmed.mahmoud@example.com), "Password" with show/hide eye icon. Link "Forgot password?" right-aligned.
Primary navy full-width button "Sign in" (56px tall).
Muted helper text: "New patient? Your physiotherapist sends you an invitation link to create your account."
Footer note with info icon: "This app assists your physiotherapist. It does not diagnose."

### shared/02-sign-in — desktop
Same sign-in screen, desktop split layout: left half navy panel with the brand mark, the line "A camera that coaches home rehab exercises" and a simple light skeleton illustration with an amber angle arc; right half the sign-in card centred.

---

## Patient portal (mobile first)

### patient/01-welcome-consent — mobile
First-use welcome and consent screen for a new patient (mobile, English). Shown once, before the first session.
Top bar: brand + language pill "EN | ع". Step indicator "Step 1 of 2".
Headline "Welcome, Ahmed". Text "Dr. Salma Adel has set up your rehab plan. Before you start, here is how the app works."
Three short rows with line icons: (camera) "Your camera watches your exercise and counts each repetition." (lock) "Your video never leaves your device. Only the numbers are sent: angles, repetitions, mistakes and your pain score." (stethoscope) "This app assists your physiotherapist. It does not diagnose, and it never changes your plan."
Card "Language for voice and text" with two large radio options: "العربية" and "English" (selected).
Two checkboxes: "I agree that my exercise numbers are shared with my physiotherapist." and "I have read the privacy notice" (link).
Navy full-width button "Continue" (disabled look until both boxes are ticked; show it enabled with both ticked). Small link "Read the full privacy notice".

### patient/02-today — mobile
Patient portal — "Today" home screen (mobile, English). The first screen a rehab patient sees each day.
Top bar: brand mark + "AI Physical Therapy", language switch pill "EN | ع".
Greeting "Good morning, Ahmed" and muted line "Week 4 of 8 · Right knee, after ACL surgery · Plan by Dr. Salma Adel".
Card "This week": 7 day circles Sat→Fri (Sat, Sun, Mon done with green checks; Tue = today with navy ring; Wed–Fri empty). "3 of 5 planned days done".
Section "Today's exercises" — 3 white cards with a small line illustration of the movement:
1. "Knee extension" — "2 sets × 10 reps · Target 110°" — chip "Side camera" — green chip "Done · 89%".
2. "Mini squat" — "2 sets × 10 reps · Target knee 100°" — chip "Side camera" — navy button "Start".
3. "Sit-to-stand" — "2 sets × 8 reps" — chip "Front camera" — grey chip "Not started".
Card "Last session: Knee extension · yesterday · 17 of 20 reps correct · pain 3/10" with link "See summary".
Privacy note with lock icon: "Your video never leaves your device. Only the numbers are sent to your physiotherapist."
Bottom tab bar: Today (selected), Progress, Settings.

### patient/02-today — desktop
Same "Today" screen for a laptop (desktop 1440px): top navigation bar (brand, Today selected, Progress, Settings, language pill, avatar "AM"). Two-column layout: left (2/3) greeting + "Today's exercises" cards in a grid; right (1/3) "This week" adherence card, "Last session" card, and the privacy note.

### patient/03-exercise-guide — mobile
Exercise guide screen before starting (mobile, English) for "Mini squat".
Top app bar with back arrow and title "Mini squat". A 16:9 demo video placeholder (paused, play button, caption "Demo · 0:42").
Chips row: "2 sets × 10 reps", "Target knee 100°", "Rest 60 s", "Side camera".
Section "Why this exercise" — "Builds strength in the thigh and hip muscles to support your new knee ligament."
Section "Muscles worked" — chips "Quadriceps", "Glutes", "Hamstrings".
Section "How to do it" — numbered steps: 1 Stand sideways to the camera, feet hip-width apart. 2 Slowly bend your knees as if sitting back into a chair. 3 Stop when your knee reaches about 100°, keep your chest up. 4 Push through your heels to stand up straight.
Section "Common mistakes" — three rows with small red-outline icons: "Not going deep enough", "Chest dropping forward", "Moving too fast".
Sticky bottom: navy full-width button "Set up camera".

### patient/04-camera-setup — mobile
Camera setup check screen (mobile, English) before the "Mini squat" session.
Title "Set up your camera". Instruction "Place your phone at hip height, 2–3 metres away, with your right side facing the camera. Your whole body must be visible."
A large camera preview area (dark navy #0B111E) showing a person standing sideways, with a dashed body outline guide and a light skeleton overlay with green joint dots.
Checklist card: green check "Shoulder visible", green check "Hip visible", green check "Knee visible", amber warning "Ankle partly hidden — step back a little".
Small row: "Good light" (green check), "Phone steady" (green check).
Navy full-width button "Start session" (enabled look) and a secondary text button "Show me how to place my phone".

### patient/05-live-session — mobile
Live exercise session screen (mobile, portrait, English) — the core screen. Almost full-screen dark camera stage #0B111E.
The camera view shows a person in side view mid mini-squat with a light skeleton overlay (bones #C9D4E3); hip and ankle joints green #34C77B, the knee joint red #FF5A4E; an amber arc at the knee with the live angle "112°".
Top overlay: small pill "Set 1 of 2", exercise name "Mini squat", a voice on/off toggle (speaker icon, on) and a close (X) button.
Large rep counter at top-right: "7" huge, "/ 10" smaller.
Feedback banner near the bottom (white text on a red-tinted translucent pill with a warning icon): "Go a little deeper."
Bottom bar on the dark stage: a horizontal "progress to target" bar from 170° to 100° with an amber target marker at 100°, current position at 112°; labels "Knee 112°" and "Target 100°". Below: a large pause button and a "Finish" button.
High contrast, readable from 2–3 metres away.

### patient/05-live-session — desktop
Same live session for a laptop webcam (desktop 1440px, landscape). The dark camera stage fills the left ~70% with the person, skeleton overlay, amber knee arc "112°", and the feedback banner "Go a little deeper." Right panel (~30%, dark navy) with: big rep counter "7 / 10", "Set 1 of 2", live knee angle "112°" with target "100°" and a vertical progress bar, a list of the last reps (Rep 6 green check "Good rep", Rep 5 red mark "Not deep enough", Rep 4 green check), voice toggle, Pause and Finish buttons.

### patient/06-pain-check — mobile
Post-exercise pain check screen (mobile, English) after finishing "Mini squat".
Headline "How much pain do you feel now?" Subline "0 means no pain, 10 means the worst pain you can imagine."
An 11-step scale 0–10 as large round buttons in two rows with simple face icons at 0, 5 and 10 and colour going from green to amber to red; "3" is selected (navy ring).
Optional text area "Anything to tell your physiotherapist? (optional)".
Navy full-width button "Save and see my summary".
Below, an example (shown greyed as a preview card titled "If pain is 7 or more") red-tinted card: "Please stop for today and contact your physiotherapist. We have let Dr. Salma Adel know."

### patient/07-session-summary — mobile
Session summary screen (mobile, English) after "Knee extension".
Header: "Session complete" with a green check, "Knee extension · Tue 28 Oct · 10 min".
Score card: big "89%" labelled "Exercise accuracy", and three metric tiles: "Reps 20 · 17 correct", "Best angle 105° · target 110°" (with a small amber progress ring at 95%), "Pain 3/10".
Card "What to work on": two rows with red-outline icons — "Incomplete extension · 2 reps" and "Moving too fast · 1 rep".
Card "Your summary" (an AI-written plain-language summary, with a small label "Written automatically from your numbers"): "Great work today! You completed all 20 reps and 17 were correct. Your knee reached 105°, very close to your 110° target. Next time, straighten your knee fully at the top and move a bit more slowly. If your pain goes up, tell your physiotherapist." With a toggle "Read in Arabic".
Rep strip: 20 small squares in a row, green for correct, red for reps 7, 12 and 15.
Note: "Sent to Dr. Salma Adel. Only numbers were shared." Navy button "Back to today".

### patient/08-progress — mobile
Patient "Progress" screen (mobile, English). Top bar brand + language pill. Title "My progress", segmented control "4 weeks" (selected) / "All".
Metric tiles row: "Sessions 14 of 16 planned", "Best knee angle 105° (+18° since week 1)", "Average pain 3/10".
Line chart "Knee extension — best angle" over weeks 1–4 rising from 87° to 105°, blue line #2F5E9E, dashed amber target line at 110°.
Small line chart "Accuracy" 72% → 89%. Small bar chart "Pain after sessions" mostly 2–4.
List "Recent sessions": "Tue 28 Oct · Knee extension · 89% · pain 3", "Mon 27 Oct · Mini squat · 84% · pain 3", "Sun 26 Oct · Knee extension · 86% · pain 2", each with a chevron.
Bottom tab bar: Today, Progress (selected), Settings.

### patient/08-progress — desktop
Same "My progress" screen on desktop (1440px) with the patient top navigation bar (Progress selected): metric tiles in one row, a large ROM line chart with the dashed amber target, accuracy and pain charts side by side, and a "Recent sessions" table (date, exercise, reps correct, best angle, accuracy, pain).

### patient/09-settings — mobile
Patient "Settings" screen (mobile, English). Top bar brand + language pill. Profile card: avatar "AM", "Ahmed Mahmoud", "ahmed.mahmoud@example.com", "Physiotherapist: Dr. Salma Adel".
Groups of list rows with toggles/values: "Language" — "English" (chevron; options العربية / English). "Voice feedback" toggle on. "Voice speed" — "Normal". "Text size" — "Large". "Camera" — "Front camera on phone". "Reminders" — "Daily at 6:00 pm".
Group "Privacy": "Your video stays on this device" (info row with lock icon), "What is shared with my physiotherapist" (chevron), "Download my data" (chevron).
Destructive-styled text button "Sign out".
Bottom tab bar: Today, Progress, Settings (selected).

### patient/02-today — mobile, Arabic (RTL)
The patient "Today" screen in Arabic, fully right-to-left (mirrored layout, IBM Plex Sans Arabic). Top bar: brand on the right, language pill "ع | EN" on the left. Greeting "صباح الخير يا أحمد"، subline "الأسبوع 4 من 8 · الركبة اليمنى بعد جراحة الرباط الصليبي · خطة د. سلمى عادل".
Card "هذا الأسبوع" with 7 day circles from right to left (السبت … الجمعة), 3 done, today highlighted, "تم 3 من 5 أيام مخططة".
Section "تمارين اليوم": "مدّ الركبة" — "مجموعتان × 10 تكرارات · الهدف 110°" — "تم · 89%"; "قرفصاء خفيفة" — "مجموعتان × 10 تكرارات · هدف الركبة 100°" — navy button "ابدأ"; "الوقوف من الجلوس" — "مجموعتان × 8 تكرارات" — "لم يبدأ".
Privacy note: "الفيديو لا يغادر جهازك أبدًا. تُرسل الأرقام فقط إلى أخصائي العلاج الطبيعي."
Bottom tab bar (right to left): اليوم (selected)، التقدّم، الإعدادات.

### patient/05-live-session — mobile, Arabic (RTL)
The live session screen in Arabic, right-to-left. Same dark camera stage with the person in side view mid mini-squat, skeleton overlay, red knee joint and amber arc "112°". Rep counter on the top-left "7 / 10". Top pill "المجموعة 1 من 2", exercise name "قرفصاء خفيفة", voice toggle. Feedback banner: "انزل أعمق قليلًا." Progress-to-target bar mirrored (right to left) with labels "الركبة 112°" and "الهدف 100°". Buttons "إيقاف مؤقت" and "إنهاء".

---

## Physiotherapist portal (desktop first)

Shared shell: navy left sidebar (248px) with brand, nav items Dashboard, Patients, Alerts (badge "4"), and at the bottom avatar "SA" + "Dr. Salma Adel, PT"; top bar with search "Search patients", language pill "EN | ع".

### therapist/01-dashboard — desktop
Physiotherapist monitoring dashboard (desktop 1440px, English) with the shared shell (Dashboard selected).
Header "Good morning, Dr. Salma" and "Tuesday 28 October 2026".
KPI tiles: "Active patients 12", "Adherence this week 78% (−4% vs last week)", "Sessions today 9", "Open alerts 4" (red accent).
Card "Needs your attention" (alerts preview, 4 rows with coloured icons and chips): Omar Said — "High pain: 7/10 and 8/10 in two sessions in a row" — red "High pain"; Laila Mostafa — "No session for 3 planned days" — amber "Missed sessions"; Mariam Fathy — "Score 62%, 24% below last week's average" — amber "Performance drop"; Youssef Kamal — "Best elbow angle went down in 3 sessions" — amber "Getting worse". Each with a "Review" link.
Card "Recent sessions" table: patient, exercise, reps correct, accuracy, pain, time — e.g. Ahmed Mahmoud · Knee extension · 17/20 · 89% · 3 · 08:42; Hana Ibrahim · Sit-to-stand · 15/16 · 93% · 1 · 08:10; Mariam Fathy · Shoulder abduction · 12/20 · 62% · 4 · yesterday.
Card "Exercises with the most mistakes": horizontal bars — Shoulder abduction 31% (most common: "Leaning sideways"), Mini squat 22% ("Not deep enough"), Elbow flexion 18% ("Upper arm moves"), Knee extension 11% ("Incomplete extension").
Card "Adherence by patient" small list with progress bars.

### therapist/01-dashboard — tablet
Same dashboard on a tablet (1024px landscape / 834px portrait): the sidebar collapses to a narrow icon rail; KPI tiles in a 2×2 grid; "Needs your attention" full width; recent sessions and mistakes cards stacked.

### therapist/01-dashboard — mobile
Same dashboard on a phone: top app bar with menu icon, brand and an alert bell with badge "4". KPI tiles in a 2×2 grid. "Needs your attention" as a stack of alert cards with "Review" buttons. "Recent sessions" as a compact list.

### therapist/02-patients — desktop
Patients list (desktop, English) with the shared shell (Patients selected).
Header "Patients" with count "12 active", search field, filter chips "All", "Needs attention", "On track", "Plan ending soon", and a navy button "+ Add patient".
Table columns: Patient (avatar initials + name + condition), Week, Adherence (progress bar + %), Last session, Accuracy trend (tiny sparkline), Avg pain, Status chip, chevron.
Rows: Ahmed Mahmoud — Right knee, ACL reconstruction — Week 4/8 — 92% — today — 89% — 3 — "On track"; Mariam Fathy — Left frozen shoulder — 2/6 — 70% — yesterday — 62% — 4 — "Needs attention"; Omar Said — Knee replacement — 8/10 — 85% — yesterday — 81% — 7.5 — "Alert"; Youssef Kamal — Right elbow, after fracture — 6/8 — 88% — 2 days ago — 77% — 2 — "Needs attention"; Laila Mostafa — Rotator cuff repair — 3/8 — 40% — 4 days ago — 80% — 2 — "Needs attention"; Hana Ibrahim — Right ankle sprain — 5/6 — 100% — today — 93% — 1 — "On track".
Pagination at the bottom.

### therapist/03-add-patient — desktop
"Add patient" dialog (modal) over the dimmed patients list (desktop, English).
Title "Add a patient". Fields: Full name, Email, Phone (optional), Date of birth, Condition / diagnosis (free text, e.g. "ACL reconstruction"), Affected side (Left / Right / Both segmented), Preferred language (العربية / English).
Info box: "The patient receives an invitation link by email to create a password. You will build their plan next."
Buttons: "Cancel" (outline) and "Add and build plan" (navy).

### therapist/04-patient-profile — desktop
Patient profile (desktop, English) with the shared shell (Patients selected), for Ahmed Mahmoud.
Header card: avatar "AM", "Ahmed Mahmoud", "34 · Right knee · ACL reconstruction", chips "Week 4 of 8", "On track"; buttons "Edit plan" (navy) and "Download report (PDF)" (outline).
Tabs: Overview (selected), Sessions, Plan, Notes.
Metric tiles: "Adherence 92%", "Best knee extension 105° (target 110°)", "Accuracy 89% (+17% since week 1)", "Average pain 2.8/10".
Large line chart "Range of motion — knee extension" weeks 1–4 (87° → 105°), dashed amber target line at 110°.
Two smaller charts side by side: "Accuracy trend" and "Pain after sessions".
Card "Current plan" listing exercises: Knee extension 2×10 target 110° 5×/week; Mini squat 2×10 target 100° 5×/week; Sit-to-stand 2×8 3×/week.
Table "Recent sessions" with date, exercise, reps correct, best angle, accuracy, pain, and a "View report" link.

### therapist/04-patient-profile — tablet
Same patient profile on a tablet: icon-rail sidebar, header card full width, metric tiles 2×2, the ROM chart full width, the smaller charts stacked, plan and sessions below.

### therapist/05-session-report — desktop
Session report detail (desktop, English) with the shared shell. Breadcrumb "Patients / Ahmed Mahmoud / Session · Tue 28 Oct".
Header: "Knee extension · 10 min · 08:42", buttons "Download PDF" and "Add note".
Summary tiles: "Accuracy 89%", "Reps 20 · 17 correct · 3 incorrect", "Best angle 105° · target 110°", "Pain 3/10".
Chart "Knee angle per repetition": bars or dots for reps 1–20 showing the peak angle, dashed amber target line at 110°, reps 7, 12 and 15 marked red.
Table "Repetitions": rep no, peak angle, duration (s), result (Good / mistake name), e.g. Rep 7 — 96° — 2.4 s — "Incomplete extension"; Rep 15 — 104° — 0.9 s — "Moving too fast".
Card "Mistakes": Incomplete extension ×2, Moving too fast ×1, with quality dimensions "completeness", "tempo".
Card "Patient's summary (sent to the patient)" with the plain-language text, and a note "Generated from the numbers only. No video was recorded."

### therapist/06-plan-builder — desktop
Plan builder (desktop, English) with the shared shell, editing Ahmed Mahmoud's plan.
Header "Rehab plan · Ahmed Mahmoud", fields "Start date 7 Oct 2026", "Length 8 weeks", week selector tabs "Week 1 … Week 8" with "Week 5" selected.
Left: exercise library panel with search and cards (Knee extension, Mini squat, Sit-to-stand, Shoulder abduction, Forward arm raise, Elbow flexion), each with camera view chip and an "Add" button.
Main: list of plan exercise rows (draggable), each an editable card: exercise name + camera chip; inputs Sets [2], Reps [10], Target angle [110°], Days per week [5], Rest between sets [60 s]; "Progression rule" line "Raise target by 5° when accuracy ≥ 85% for 3 sessions" (editable). Rows: Knee extension (target 110° → 115° suggested), Mini squat, Sit-to-stand.
Right summary panel: "This week: 3 exercises · about 18 min per day", warning chip "Thresholds are examples — confirm before use", buttons "Save draft" (outline) and "Publish to patient" (navy).

### therapist/07-alerts — desktop
Alerts page (desktop, English) with the shared shell (Alerts selected, badge 4).
Header "Alerts", tabs "Open (4)" (selected) / "Resolved". Filters by type: High pain, Missed sessions, Performance drop, Getting worse, Abnormal movement.
List of alert cards with severity colour bar, icon, patient name, rule text, time and actions:
Omar Said — "High pain" (red) — "Pain 7/10 and 8/10 in two sessions in a row (sit-to-stand)" — 2 h ago — buttons "Open patient", "Mark resolved".
Laila Mostafa — "Missed sessions" (amber) — "No session for 3 planned days" — today.
Mariam Fathy — "Performance drop" (amber) — "Score 62%, 24% below last week's average (shoulder abduction)" — yesterday.
Youssef Kamal — "Getting worse" (amber) — "Best elbow angle went down in 3 sessions in a row: 58°, 61°, 64° (target 50°)" — yesterday.
Right panel "Alert rules" listing the 5 rules with thresholds and a note "Example rules — to be agreed with a physiotherapist".

### therapist/07-alerts — mobile
Same alerts page on a phone: top app bar with back/menu, tabs "Open (4)" / "Resolved", filter chips scrolling horizontally, stacked alert cards with severity bar and two buttons each.

---

## Added for the web build (November 2026)

Four pages the first round left out, generated with the same design system before building the frontend.
Every prompt ended with the content rules below (now part of the design system too).

> Content rules: this is a university graduation project; no compliance badges, no accuracy or speed claims, no version numbers, no testimonials. Brand mark = line stick figure with joint dots and a small amber angle arc + wordmark "AI Physical Therapy". Language pill "EN | ع" in the top bar. All people are fictional.

### shared/03-therapist-sign-up — desktop
Physiotherapist sign-up page (desktop 1440px, English) for the AI Physical Therapy web app. Same split layout as the desktop sign-in: left half navy panel with the brand mark, the line "A camera that coaches home rehab exercises" and a simple light skeleton illustration with an amber angle arc; right half a centred white card. Card title "Create your physiotherapist account", subline "Patients cannot sign up here: their physiotherapist invites them." Fields: "Full name" (Dr. Salma Adel), "Work e-mail" (salma.adel@example.com), "Password" with show/hide icon and a helper line "At least 8 characters", "Preferred language" segmented control English / العربية. Checkbox "I agree to the terms and the privacy notice" (link). Navy full-width button "Create account" (56px). Below: "Already have an account? Sign in". Info note with envelope icon: "We will send you an e-mail to confirm your address." Footer note: "This app assists physiotherapists. It does not diagnose."

### shared/04-accept-invitation — mobile
Accept-invitation screen (mobile 390px, English): a patient opens the e-mail link from their physiotherapist and creates a password. Top bar: brand mark + "AI Physical Therapy", language pill. A soft blue info card with a stethoscope icon: "Dr. Salma Adel invited you to follow your rehab plan here." Headline "Create your password". Read-only field "E-mail" showing ahmed.mahmoud@example.com with a lock icon. Fields "New password" and "Repeat password" with show/hide icons; helper "At least 8 characters". Navy full-width button "Create password and continue" (56px). Small muted line: "This link works once and expires in 7 days." Privacy note with lock icon at the bottom: "Your video never leaves your device. Only the numbers are sent to your physiotherapist."

### shared/05-forgot-password — mobile
Forgot-password screen (mobile 390px, English). Top bar: back arrow, brand mark + "AI Physical Therapy", language pill. Headline "Forgot your password?" Subline "Enter your e-mail and we will send you a link to choose a new one." Field "E-mail" (ahmed.mahmoud@example.com). Navy full-width button "Send reset link" (56px). Below, a green-tinted confirmation card with a check icon showing the state after sending: "If an account exists for this e-mail, we have sent a link. It works once and expires in 1 hour." Text link "Back to sign in".

### shared/06-reset-password — mobile
Reset-password screen (mobile 390px, English), opened from the e-mail link. Top bar: brand mark + "AI Physical Therapy", language pill. Headline "Choose a new password". Fields "New password" and "Repeat password" with show/hide icons; helper "At least 8 characters". A small red-tinted inline error example under the second field: "The passwords do not match." Navy full-width button "Save new password" (56px). Muted note: "For your safety you will be signed out on your other devices." Text link "Back to sign in".

### patient/05-live-session — mobile, rest between sets
Rest-between-sets state of the live exercise session (mobile 390px portrait, English), shown after set 1 of 2 of "Mini squat". Almost full-screen dark camera stage #0B111E with the camera view dimmed and the light skeleton faded. Top overlay: pill "Set 1 of 2 done", exercise name "Mini squat", voice toggle (on) and close (X). Centre: a large circular countdown ring in amber #E9A25A with "45" seconds in huge white digits and the label "Rest" below; text "Next: set 2 of 2 · 10 reps". A compact summary card of set 1 on the dark stage: "9 of 10 reps correct", "Best knee angle 101° · target 100°", rep strip of 10 small squares (9 green, rep 6 red). Bottom bar: white outlined button "Skip rest" and navy-on-white primary button "Start set 2 now"; small muted line "Set 2 starts automatically when the timer ends." High contrast, readable from 2-3 metres.
