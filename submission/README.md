# AI Physical Therapy — DEPI submission: planning, stakeholders, database, UI/UX

Graduation project of the Digital Egypt Pioneers Initiative (DEPI), Microsoft Machine Learning track.
Instructor: Eng. Abdelrahman Elmashtoly. Repository: github.com/Fares-Ayman-1/AI-Physical-Therapy-CV.

**Start here:** `AI_Physical_Therapy_Submission.pdf` holds all four parts in one file, with a cover and
contents. Each part is also in its own folder, as PDF (to read), Word (to edit) and Markdown (the source).

| Folder | Part | Main files | Extras |
|----------------------------|--------------------|------------------------------|------------------------------------------|
| `01_Project_Planning/` | 1. Project planning | `Project_Planning.pdf` / `.docx` | Gantt chart, risk matrix, the original proposal (annex) |
| `02_Stakeholder_Analysis/` | 2. Stakeholder analysis | `Stakeholder_Analysis.pdf` / `.docx` | power / interest grid |
| `03_Database_Design/` | 3. Database design | `Database_Design.pdf` / `.docx` | ERDs (PNG, SVG, Mermaid), `schema.sql`, `seed.sql`, `queries.sql`, `checks.sql` |
| `04_UI_UX_Design/` | 4. UI/UX design | `UI_UX_Design.pdf` / `.docx` | `index.html` (gallery of all screens), `screens/` (29 PNG + HTML), `tokens/` |

**Good to know**

- All people, e-mails and numbers in the designs and the sample data are **fictional**.
- Accuracy numbers are **targets** from the proposal. No model has been trained yet.
- Thresholds and alert rules are **examples**, to be confirmed by a physiotherapist.
- The SQL scripts were run on PostgreSQL 18.6. All 13 integrity checks pass, and every screen query
  returns the numbers shown in the designs (Part 3, section 11).

## Rebuilding

The sources are the four `.md` files. Figures and documents are built by the scripts in `_build/`, which
is not part of the zip. Run these from the repository root:

```bash
cd submission/_build && npm install && node db_check.js && node erd.js && cd ../..
python submission/_build/figures.py
python submission/_build/build.py
```

- `db_check.js`: runs the four SQL scripts on PostgreSQL (PGlite) and prints every result.
- `erd.js`: draws the ERDs from the database catalog.
- `figures.py`: makes the charts, diagrams and screen previews.
- `build.py`: writes the PDF and Word files, the combined PDF and the zip.

Tools needed: Node.js, Python 3 with matplotlib, Pillow and PyMuPDF, pandoc 3, and Microsoft Edge or
Chrome. Word is optional; it fills in the contents of the `.docx` files.
