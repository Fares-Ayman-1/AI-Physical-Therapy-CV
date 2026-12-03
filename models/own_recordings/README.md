# Own phone recordings (models C2 and E on phone video)

Why: phase 10 showed the models are weakest on real phone video (model B found 66 % of MobiPhysio's shoulder
abductions; model E's alert would fire on 44 % of phone sessions), and the app's own mistake codes (model C2) have no
public dataset. One recording session gives all of it: C2's training data, a real phone test for A, B and E, and the
phone sessions of correct reps to recalibrate E's alert. The plan is `docs/models/03_mistake_types.md` ("C2 - your
own recordings"); this folder holds the kit.

## What to film

At least **8 people** (the 5 team members + friends or family; different heights and body types; ideally 1-2 older
adults). Per person and exercise: one set of **10 correct** reps, and for each mistake code of that exercise one set of
**8 reps** with the mistake (4 mild, 4 clear). About 180 reps and 40 minutes per person, 1,440 reps in all.

| Exercise (camera view) | Sets per person | Mistakes to act |
|---|---|---|
| Knee extension (side) | correct + 2 | incomplete range, too fast |
| Mini squat (side) | correct + 3 | incomplete range, trunk lean, too fast |
| Sit-to-stand (front) | correct + 2 | incomplete range, too fast |
| Shoulder abduction (front) | correct + 4 | incomplete range, trunk lean, shoulder shrug, too fast |
| Elbow flexion (side) | correct + 4 | incomplete range, upper-arm drift, body swing, too fast |
| Forward arm raise (side) | correct only | none in the app yet |

`python -m models.own_recordings.shotlist --people 8` writes `data/10_own_recordings/shotlist.csv` (every set to film,
with the file name to use and what to do) and an empty `labels.csv` to fill in while filming. That folder is git-ignored.

## How to film

- Exactly as the app asks (its camera-setup page): the exercise's camera view, 2-3 m away, phone at hip height, whole
  body visible, 30 fps, 720p or better, phone on a stand.
- At least 2 rooms, normal light, everyday clothes; some sets with the phone 10-20 degrees off-angle.
- Film in the app's own live session if you can (it saves the same per-rep numbers the models read); otherwise film with
  the phone's camera app and we run the video through the pipeline's MediaPipe path.
- Every person signs `consent.md` first. Videos stay on the team's computers in the git-ignored folder, are never
  uploaded, and are deleted when the form says so. People are P01, P02, ... in every file; names stay on the forms only.

## After filming (what I then do)

1. Cut the videos into reps and compute the same features as the pipeline.
2. A **second team member** confirms the label of every rep (which codes are present: people do not always manage the
   mistake); Cohen's kappa per code; disagreements dropped. The physiotherapist adviser labels about 100 reps blind.
3. **C2**: leave-one-person-out over the people, the ladder (tuned rule, then LightGBM per code), target F1 >= 0.80 per
   code. **E**: the correct phone reps recalibrate the confidence table; the alert is judged on phone sessions of
   correct reps (aim: false alarms under 5 %) and on sessions of the wrong exercise.
4. A and B get an honest phone test, with 2 of the people kept out of every choice (the test people).
