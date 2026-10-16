# Code explained — every line of the project

This folder explains **every line of code** written in the AI Physical Therapy project so far
(50 files, about 6,200 lines), piece by piece, in simple words.

| | English | العربية |
|---|---|---|
| Start here: big picture + Python basics | [en/00_README.md](en/00_README.md) | [ar/00_README.md](ar/00_README.md) |
| 01 Demo app: camera, MediaPipe, screen | [en/01_prototype_app.md](en/01_prototype_app.md) | [ar/01_prototype_app.md](ar/01_prototype_app.md) |
| 02 Demo app: exercise logic | [en/02_prototype_logic.md](en/02_prototype_logic.md) | [ar/02_prototype_logic.md](ar/02_prototype_logic.md) |
| 03 Demo app: tests | [en/03_prototype_tests.md](en/03_prototype_tests.md) | [ar/03_prototype_tests.md](ar/03_prototype_tests.md) |
| 04 Dataset download script | [en/04_download_data.md](en/04_download_data.md) | [ar/04_download_data.md](ar/04_download_data.md) |
| 05 Data pipeline: core | [en/05_pipeline_core.md](en/05_pipeline_core.md) | [ar/05_pipeline_core.md](ar/05_pipeline_core.md) |
| 06 Readers: skeleton datasets | [en/06_readers_skeleton_datasets.md](en/06_readers_skeleton_datasets.md) | [ar/06_readers_skeleton_datasets.md](ar/06_readers_skeleton_datasets.md) |
| 07 Readers: video datasets | [en/07_readers_video_datasets.md](en/07_readers_video_datasets.md) | [ar/07_readers_video_datasets.md](ar/07_readers_video_datasets.md) |
| 08 Phase 2: MAP | [en/08_map.md](en/08_map.md) | [ar/08_map.md](ar/08_map.md) |
| 09 Phase 3: CLEAN | [en/09_clean.md](en/09_clean.md) | [ar/09_clean.md](ar/09_clean.md) |
| 10 Phase 4: CUT REPS | [en/10_cut_reps.md](en/10_cut_reps.md) | [ar/10_cut_reps.md](ar/10_cut_reps.md) |
| 11 Phase 5: LABELS | [en/11_labels.md](en/11_labels.md) | [ar/11_labels.md](ar/11_labels.md) |
| 12 Phase 6: FEATURES | [en/12_features.md](en/12_features.md) | [ar/12_features.md](ar/12_features.md) |
| 13 Phase 7: SPLIT | [en/13_split.md](en/13_split.md) | [ar/13_split.md](ar/13_split.md) |
| 14 Data pipeline: tests | [en/14_pipeline_tests.md](en/14_pipeline_tests.md) | [ar/14_pipeline_tests.md](ar/14_pipeline_tests.md) |

The code pieces inside these files are copied automatically from the real files, so they always
match the code at the date written at the bottom of each page.

## For whoever changes the code

These pages are **built**: edit the sources in [`../code_explained_src/`](../code_explained_src/), not the
pages here. After a code change, fix the line ranges in the sources and run:

```bash
python docs/code_explained_src/build_docs.py
```

It copies the code pieces and checks three things: every code file of the project is explained, every
line is explained exactly once, and every link works. It lists anything that is out of date.
