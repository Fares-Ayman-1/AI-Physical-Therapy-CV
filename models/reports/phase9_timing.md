# Phase 9, part 3 (MODEL F2, MISTAKE TIMING, research) report

Made by `python -m models.phases.timing` in 1 minutes.

When does the mistake happen inside a rep? KERAAL's doctors marked the start and end of the error in the reps of groups 1A and 2A. Frames inside a span are "mistake", the rest not; the correct reps of the same people have no mistake frames. Training people only (the test people wait for phase 10).

| group   | exercise       |   correct reps |   incorrect reps with a span |
|:--------|:---------------|---------------:|-----------------------------:|
| 1A      | flank_stretch  |              8 |                           25 |
| 1A      | hiding_face    |             20 |                           26 |
| 1A      | torso_rotation |             20 |                            7 |
| 2A      | flank_stretch  |              1 |                            0 |
| 2A      | hiding_face    |              9 |                            2 |
| 2A      | torso_rotation |              6 |                            4 |

64 incorrect reps from 6 people (reps of 35 s median); a span lasts 3.8 s median (0.1-7.8 s); 3 reps have more than one span. Reps on which the annotators disagree about the code are included (their span is given).

## The steps

- **F2-0a**: the whole rep is the mistake.
- **F2-0b**: the average span of the exercise (the mean start and end, as shares of the rep, of the other people's incorrect reps).
- **F2-1**: F1's causal TCN with one output per frame (it sees only the past 2 s), the exercise as input, the same strong training noise; 3 seeds averaged; a frame is a mistake when the probability is at least 0.5.

The baselines need to know that the rep is incorrect; F2-1 does not (its rate on correct reps is shown). The app's rules cannot be the baseline: KERAAL's error codes are not app codes.

## Results (leave-one-person-out, pooled)

| step                               |   incorrect reps |   frame F1 |   IoU (mean per rep) |   start error (s, median) |   reps with no mistake found |   correct reps |   correct reps marked >= 0.5 s |
|:-----------------------------------|-----------------:|-----------:|---------------------:|--------------------------:|-----------------------------:|---------------:|-------------------------------:|
| F2-0a whole rep                    |               64 |      0.189 |                0.105 |                     5.2   |                        0     |             64 |                        nan     |
| F2-0b average span of the exercise |               64 |      0.221 |                0.15  |                     3.133 |                        0     |             64 |                        nan     |
| F2-1 causal TCN                    |               64 |      0.179 |                0.089 |                     5.1   |                        0.062 |             64 |                          0.922 |

F2-1 has a higher overlap than F2-0b average span of the exercise (the better baseline) for 2 of the 6 people with spans.

## Per exercise

| exercise       | step   |   incorrect reps |   IoU |   frame F1 |   start error (s) |
|:---------------|:-------|-----------------:|------:|-----------:|------------------:|
| flank_stretch  | F2-0a  |               25 | 0.104 |      0.187 |              5.13 |
| flank_stretch  | F2-0b  |               25 | 0.136 |      0.2   |              3.63 |
| flank_stretch  | F2-1   |               25 | 0.113 |      0.215 |              5.13 |
| hiding_face    | F2-0a  |               28 | 0.096 |      0.173 |              5.1  |
| hiding_face    | F2-0b  |               28 | 0.171 |      0.261 |              2.63 |
| hiding_face    | F2-1   |               28 | 0.082 |      0.159 |              5.1  |
| torso_rotation | F2-0a  |               11 | 0.131 |      0.231 |              5.67 |
| torso_rotation | F2-0b  |               11 | 0.13  |      0.198 |              3.93 |
| torso_rotation | F2-1   |               11 | 0.053 |      0.149 |              5.3  |

## Per person

| subject           | step   |   incorrect reps |   IoU |   frame F1 |   start error (s) |
|:------------------|:-------|-----------------:|------:|-----------:|------------------:|
| keraal_R1_Brest   | F2-0a  |               23 | 0.102 |      0.185 |              4.9  |
| keraal_R1_Brest   | F2-0b  |               23 | 0.157 |      0.218 |              3    |
| keraal_R1_Brest   | F2-1   |               23 | 0.134 |      0.226 |              4.9  |
| keraal_R2_Brest   | F2-0a  |               11 | 0.114 |      0.205 |              4.4  |
| keraal_R2_Brest   | F2-0b  |               11 | 0.19  |      0.316 |              2.7  |
| keraal_R2_Brest   | F2-1   |               11 | 0.038 |      0.084 |              4.4  |
| keraal_R3_Brest   | F2-0a  |               12 | 0.11  |      0.197 |              9.18 |
| keraal_R3_Brest   | F2-0b  |               12 | 0.097 |      0.146 |              5.07 |
| keraal_R3_Brest   | F2-1   |               12 | 0.105 |      0.226 |              7.87 |
| keraal_R5_Roscoff | F2-0a  |               12 | 0.099 |      0.179 |              5.9  |
| keraal_R5_Roscoff | F2-0b  |               12 | 0.149 |      0.204 |              4.43 |
| keraal_R5_Roscoff | F2-1   |               12 | 0.025 |      0.053 |              5.8  |
| keraal_S3_Roscoff | F2-0a  |                3 | 0.078 |      0.145 |              5.3  |
| keraal_S3_Roscoff | F2-0b  |                3 | 0.03  |      0.062 |              2.47 |
| keraal_S3_Roscoff | F2-1   |                3 | 0.082 |      0.176 |              5.3  |
| keraal_S6_Roscoff | F2-0a  |                3 | 0.129 |      0.229 |              8.33 |
| keraal_S6_Roscoff | F2-0b  |                3 | 0.287 |      0.386 |              4.23 |
| keraal_S6_Roscoff | F2-1   |                3 | 0.127 |      0.213 |              8.33 |

## Training

33 networks (people x seeds); best epochs 2-31 (median 21).

## What this means

- F2-1 overlaps the true span by 0.09 on average against 0.15 for the average span of the exercise, and marks at least 0.5 s as a mistake in 92% of the correct reps: it has not learnt when the mistake happens. (With balanced class weights a probability of 0.5 is not a 50 % chance; a threshold chosen on these same people would only be tuned on them.)
- A research result, as the guide expects: with this few reps and people, the numbers mostly show how far the method is from being usable.
- The timing model for the app is step 2 of the guide: model C2's network with a per-frame head, fine-tuned on the team's own reps with marked mistakes (about 100 for testing).

## Not done here

- F2-2 (needs the team's recordings, model C2).
- The test people: phase 10.
