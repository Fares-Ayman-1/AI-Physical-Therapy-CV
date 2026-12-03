# DEPI submission: the sources of part 5 and the part 3 addendum

The DEPI submission (`submission/`, not in git) was cleaned of its sources on 31 Oct 2026; its build tools live in
commit `3e1c1e8` (`submission/_build/`). These files are the sources added later:

| File | What it is |
|---|---|
| `AI_Models.md` | part 5, "AI Models" (`submission/05_AI_Models/AI_Models.pdf` and `.docx`); its figures are `models/reports/figures/phase2_shap.png`, `phase5_confidence.png`, `phase7_predicted_vs_true.png` |
| `Database_Design_Addendum.md` | the page appended to part 3 (PDF and Word) |
| `build_v2.py` | first build (28 Nov 2026): covers "Part N of 5", the part 3 addendum, part 5, the combined PDF and the zip |
| `rebuild_part5.py` | rebuilds part 5, the combined PDF and the zip only |

To rebuild part 5: `git archive 3e1c1e8 submission/_build | tar -x -C <folder>`, put `AI_Models.md` in
`<folder>/submission/05_AI_Models/` with a `figures/` folder holding the three figures, copy the two scripts into
`<folder>/submission/_build/`, then run `python rebuild_part5.py <the real submission folder>` there (needs pandoc 3,
Edge, PyMuPDF, Pillow; Word for the table of contents).
