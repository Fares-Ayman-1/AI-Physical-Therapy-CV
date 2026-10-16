# AI Physical Therapy — presentation

A 15-slide presentation of the whole project for a non-technical audience, in English, with speaker notes on every slide.

**Live deck (present, edit, download as .pptx or PDF):** ask the team for the private link.

## What is in this folder

| File | What it is |
|---|---|
| `deck.json` | The slide order, the 5 sections and the font (Plus Jakarta Sans) |
| `slides/*.html` | One file per slide. The speaker notes are in the `<aside>` at the end of each file |

These are the deck's source files. Open them in a text editor to read or copy the text. To view the slides properly, use the live deck (see above).

## Slide order

| # | File | Slide |
|---|---|---|
| 1 | `cover.html` | AI Physical Therapy |
| 2 | `problem.html` | Between visits, nobody is watching |
| 3 | `solution.html` | Our solution |
| 4 | `session.html` | One session, step by step |
| 5 | `features.html` | What each person gets |
| 6 | `seeing.html` | How the camera "sees" movement |
| 7 | `system.html` | How the system fits together |
| 8 | `data.html` | What goes in: the data |
| 9 | `ai.html` | What comes out, and why it matters |
| 10 | `demo.html` | Demo flow (3 screenshot placeholders to fill) |
| 11 | `status.html` | Where we are today |
| 12 | `targets.html` | Our targets, not results yet |
| 13 | `limits.html` | Honest limits, and how we handle them |
| 14 | `next.html` | What comes next |
| 15 | `team.html` | The team behind it |

## Still to do before presenting

- Replace the 3 screenshot placeholders on slide 10 with real screenshots from `python run_demo.py` (see `prototype/README.md`).
- Update slides 11 and 12 when there are real results (real-person test, trained models).

---

# The website version (`website/`)

The same story as an animated, scroll-driven website for the graduation panel, in **English and Arabic**.

**Open it:** double-click `website/index.html`. It is one self-contained file (about 1 MB: all images and the animation library inside).
It works without internet, animations included; only the web fonts fall back to system fonts.
To change the site, edit the parts in `website/src/` and run `python build.py` inside `website/` (see `website/README.md`).

## Presenting

| Key | What it does |
|---|---|
| ← → (or PgUp / PgDn) | Previous / next screen. On a screen taller than the window, → first shows the rest of it (a "More below" tag says so). In Arabic the arrows are mirrored: ← is next |
| Home / End | First / last screen |
| P | Speaker notes for the current screen (in the current language) |
| S | Presenter window: notes, a timer and the next screen, for your laptop while the projector shows the site. If the browser blocks it, allow pop-ups for the page |
| F | Fullscreen |
| L | Switch English / Arabic (also the button in the top bar) |
| T | Switch light / dark theme (also the sun/moon button): the new theme spreads out as a circle from the button |
| ? | Shows these keys |
| Esc | Closes the notes, the help or the image viewer |

Click any image to open it full screen; ← → move between images there.

What moves (all of it switches to simple fades for viewers who ask for reduced motion):
- **Opening screen:** the figure keeps doing shoulder raises and its angle is measured live (40°–150°).
- **Progress:** the bar at the top has a gap at every screen and a wider one at every chapter; the dot tooltips say where you are inside a chapter (e.g. "7 · Data & AI · 2/3").
- **Between screens:** on a laptop or desktop, the screen you leave sinks back and the next one rises into place. A chapter card ("07 · Data & AI") slides in at each new chapter.
- **Within screens:**
  - headlines reveal word by word, and photos uncover with a wipe
  - the 8 steps light up as the line reaches them
  - the pipeline stages glow in sequence
  - the gallery and the tabs slide in the direction you move (swipe works on phones and tablets, in the gallery and the image viewer)
  - the help and the image viewer fade and settle in
  - "In progress" shimmers
  - cards glow under the cursor

The site opens in the dark theme and remembers the last theme you picked. Useful links: `index.html#light` (or `?theme=light`) opens in the light theme, `index.html#ar` opens in Arabic, `index.html#demo` opens on a given screen (screen ids: hero, problem, solution, how, features, arch, data, pipeline, decide, demo, status, targets, limits, roadmap, team), and `index.html?motion=reduce` shows the calm version (no movement). The calm version is also used automatically for anyone whose device asks for reduced motion.

## Adding or replacing photos

1. Save your file in `website/images/` under the slot's name, for example `team-fares.jpg`.
2. Run `python build.py` inside `website/`. It rebuilds `index.html` with every image inside.

| Slot | Where it appears |
|---|---|
| `team-fares`, `team-sama`, `team-malak`, `team-sarah`, `team-mohamed` | Team photos |
| `hero`, `problem-clinic`, `problem-home`, `home-laptop`, `clinic-bars`, `rehab-home`, ... | Existing photos, replaceable the same way |

## What every image is

| Image | What it is | Source / licence |
|---|---|---|
| Hero, problem (2), features (2) photos | Stock photos | Unsplash licence: Vitaly Gariev, yury kirillov, Ortopediatri Çocuk Ortopedi Akademisi |
| Before/after (demo) and the pose overlay (pipeline) | Stock photos with the **real output** of our prototype's MediaPipe model (`prototype/pt_demo/pose.py`) drawn on top; the 85° elbow angle is computed by `pt_demo/geometry.py` | Photos: Care Assure, Vitaly Gariev (Unsplash) |
| MediaPipe example + 33-point map | Google's own images from the MediaPipe documentation | © Google, CC BY 4.0 |
| Figure 1, 20-step pipeline | Our technical guide (page 5) and `pipline.jpeg` | Ours |
| Phone and feature mock-ups | Drawn in code; labelled "concept" on the page | Ours |

Numbers on the site come from the proposal, the technical guide, the prototype and the data folder (sizes measured on 9 Oct 2026). Accuracy figures are shown as **targets**, not results.
