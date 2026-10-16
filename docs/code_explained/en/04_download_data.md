# 04 — The dataset download script

`data/download_data.py` downloads the datasets into `data/01_UI-PRMD` … `data/09_FitAQA`. It uses
**only standard Python** (no extra library), can **resume** a stopped download, and **unpacks** the
archives. Every dataset lives on a different website (Zenodo, KERAAL's server, Dropbox, Google Drive,
Harvard Dataverse, Hugging Face), so each one has a small function that builds its list of files.

```
main() -> run(keys) -> for each dataset: fn() gives a list of Items (url, destination, size)
                        -> download() each item (with resume) -> unpack() archives into raw/
```

---

**File:** [`data/download_data.py`](../../../data/download_data.py) — 319 lines

## Lines 1–15 — the docstring (also the `--help` text)

```python
"""
Download the project datasets into  data/01_UI-PRMD ... data/09_FitAQA.

    python data/download_data.py --list          # what each dataset needs, and sizes
    python data/download_data.py all             # core files of every dataset (~5 GB)
    python data/download_data.py 01 02 09        # only some datasets
    python data/download_data.py 03 --extra      # also the big optional files

Only Python's standard library is used.
If a download stops, run the same command again: finished files are skipped and
unfinished ones continue where they stopped (".part" files).
Archives are kept in <folder>/archives/ and unpacked into <folder>/raw/.
Datasets 07 and 08 need a personal login (Kaggle / Qualcomm): the script only
prints the steps. Read the README.md in each folder for what the data means.
"""
```

- **1–15** — how to use the script. This text is also shown by `--help` (line 303 passes `__doc__`).
  Important promises it makes: standard library only; run again to resume; archives in `archives/`,
  unpacked data in `raw/`; datasets 07 and 08 need your own login.

## Lines 16–27 — imports

```python
import argparse
import html
import json
import re
import sys
import tarfile
import time
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from pathlib import Path
```

- **16** — `argparse` (command line). **17** — `html` (turn `&amp;` into `&` in Google Drive page names).
- **18** — `json`. **19** — `re` (regular expressions: find patterns in text).
- **20** — `sys` (exit with a message). **21** — `tarfile` (open `.tar.xz` archives).
- **22** — `time` (wait between retries, measure speed). **23–24** — `urllib` (internet).
- **25** — `zipfile`. **26** — `dataclass`. **27** — `Path`.

## Lines 29–31 — constants

```python
DATA = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "Mozilla/5.0 (AI-Physical-Therapy dataset downloader)"}
MB = 1e6
```

- **29** — `DATA` = the `data/` folder (the folder of this script), wherever you run it from.
- **30** — a browser-like "User-Agent": some servers refuse requests that do not say who they are.
- **31** — 1 MB = 1,000,000 bytes.

## Lines 34–40 — `Item`: one file to download

```python
@dataclass
class Item:
    url: str
    dest: str             # path inside the dataset folder
    size: int = 0         # bytes, 0 = unknown
    extra: bool = False   # only with --extra
    unpack: bool = False  # unpack into raw/ after download
```

- **36** — the web address. **37** — where to save it inside the dataset folder (e.g. `archives/x.zip`).
- **38** — the expected size in bytes (0 = unknown); used to check the download is complete.
- **39** — `extra=True` → only downloaded with `--extra` (big optional files).
- **40** — `unpack=True` → unpack into `raw/` after downloading.

## Lines 43–54 — `get()`: read a web page, with retries

```python
# ---------------------------------------------------------------- small helpers
def get(url, timeout=60):
    req = urllib.request.Request(url, headers=HEADERS)
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except Exception as ex:  # network hiccup: wait and retry
            if attempt == 3:
                raise
            print(f"    retry ({ex})")
            time.sleep(3 * (attempt + 1))
```

- **45** — prepare the request with our headers.
- **46** — try up to 4 times.
- **47–49** — open the address (give up after `timeout` seconds) and return all the bytes. `with` closes
  the connection automatically.
- **50** — any problem (no internet for a moment, server busy)…
- **51–52** — …on the 4th failure, give up: `raise` passes the error on.
- **53–54** — otherwise print it and wait 3, 6, then 9 seconds before trying again.

## Lines 57–62 — two tiny helpers

```python
def get_json(url):
    return json.loads(get(url).decode("utf-8"))


def human(n):
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / MB:.1f} MB"
```

- **57–58** — `get_json()`: download and decode JSON (the Zenodo, Dataverse and Hugging Face APIs answer in JSON).
- **61–62** — `human()`: 1 470 137 152 → `"1.47 GB"`, 5 437 → `"0.0 MB"`; easy to read sizes.

## Lines 65–75 — `download()`: preparing a resumable download

```python
def download(url, dest: Path, size=0, quiet=False):
    """Download with resume. Returns the number of new bytes."""
    if dest.exists() and (not size or dest.stat().st_size == size):
        return 0
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    for attempt in range(5):
        have = part.stat().st_size if part.exists() else 0
        headers = dict(HEADERS)
        if have:
            headers["Range"] = f"bytes={have}-"
```

- **67–68** — the file already exists with the right size (or the size is unknown) → nothing to do,
  0 new bytes. This is what makes "run the same command again" safe.
- **69** — create the folder.
- **70** — download into `name.part` first; only a **complete** file gets the real name. So a half file
  is never mistaken for a finished one.
- **71** — up to 5 attempts.
- **72** — how many bytes are already in the `.part` file from an earlier try.
- **73–75** — if some bytes are there, ask the server only for the rest: the HTTP header
  `Range: bytes=<have>-` means "from byte <have> to the end".

> **Key idea — resume with HTTP Range.** A 8.7 GB file stops at 5 GB. Next run: `have = 5 000 000 000`,
> the request says `Range: bytes=5000000000-`, the server answers **206 Partial Content** with only the
> missing 3.7 GB, and we append it to the `.part` file.

## Lines 76–104 — `download()`: receiving the data

```python
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=headers), timeout=60) as r:
                if have and r.status != 206:      # server ignored the resume request: start again
                    have = 0
                if r.headers.get("Content-Type", "").startswith("text/html") and dest.suffix != ".html":
                    raise IOError("the server sent a web page instead of the file (limit or login?)")
                length = int(r.headers.get("Content-Length") or 0)
                total = size or (have + length)
                start, done = time.time(), have
                with open(part, "ab" if have else "wb") as f:
                    while chunk := r.read(1 << 20):
                        f.write(chunk)
                        done += len(chunk)
                        if quiet:
                            continue
                        speed = (done - have) / max(time.time() - start, 1e-6) / MB
                        pct = f"{100 * done / total:5.1f}%" if total else ""
                        print(f"\r    {dest.name[:44]:44s} {human(done):>10s} {pct} {speed:5.1f} MB/s",
                              end="", flush=True)
            if not quiet:
                print()
            if size and part.stat().st_size != size:
                raise IOError(f"size is {part.stat().st_size}, expected {size}")
            part.replace(dest)
            return dest.stat().st_size - have
        except Exception as ex:
            print(f"\n    problem: {ex} - retrying in {5 * (attempt + 1)} s")
            time.sleep(5 * (attempt + 1))
    raise RuntimeError(f"could not download {url}")
```

- **77** — open the connection with our headers (including `Range`).
- **78–79** — status **206** = the server accepted the resume. Any other status means it is sending the
  whole file again → forget the partial bytes and start from 0.
- **80–81** — if the server sends a **web page** (HTML) instead of the file (e.g. a Google "quota"
  page or a login page), stop with a clear error instead of saving that page as data.
- **82–83** — the size announced by the server; the total = known size, or what we had + what comes.
- **84** — start time and bytes done (for the speed).
- **85** — open the `.part` file: `"ab"` = append bytes (resuming), `"wb"` = write from the start.
- **86** — read 1 MB (`1 << 20` = 1 048 576 bytes) at a time until nothing is left. `:=` (the "walrus")
  assigns and tests in one step.
- **87–88** — write the piece, count it.
- **89–90** — in quiet mode (thousands of tiny KIMORE files) skip the progress line.
- **91–94** — speed in MB/s, percentage, and one progress line rewritten in place (`\r` = go back to the
  start of the line; `end=""` = no new line; `flush=True` = show it now).
- **95–96** — finish the progress line.
- **97–98** — if we know the size and it does not match → error (a cut connection).
- **99** — complete: rename `x.part` → `x`.
- **100** — return the new bytes downloaded this time.
- **101–103** — any problem → print it and wait 5, 10, 15… seconds, then the loop tries again
  (it will resume from what is in the `.part` file).
- **104** — 5 failures → give up with an error.

## Lines 107–112 — `target_folder()`: avoid `raw/X/X/...`

```python
def target_folder(names, raw: Path, stem: str):
    """One folder per archive: raw/<top> if the archive already has a single top folder, else raw/<stem>."""
    names = [n[2:] if n.startswith("./") else n for n in names]
    tops = {n.split("/")[0] for n in names if n.strip("/")}
    single_dir = len(tops) == 1 and any("/" in n.strip("/") for n in names)
    return raw if single_dir else raw / stem
```

- **108** — some archives contain one top folder (e.g. `Movements/...`), others contain loose files.
- **109** — remove a leading `./` from names (some tar files write `./annotatorA/...`).
- **110** — the set of first parts of every name (the "top" names).
- **111** — exactly one top name and it is a folder (some name has a `/` after it).
- **112** — yes → unpack straight into `raw/` (giving `raw/Movements/`); no → into `raw/<archive name>/`
  (so files of different archives never mix — this fixed KERAAL groups 1A and 2A being mixed).

## Lines 115–122 — `unpack()`: start

```python
def unpack(archive: Path, raw: Path):
    marker = raw / f".unpacked_{archive.name}"
    if marker.exists():
        return
    raw.mkdir(parents=True, exist_ok=True)
    print(f"    unpacking {archive.name} ...")
    stem = archive.name.split(".")[0]                  # "group1A.tar.xz" -> "group1A"
    junk = ("__MACOSX", ".DS_Store")                   # macOS leftovers inside some zips
```

- **116–118** — a hidden marker file `raw/.unpacked_<name>` records that this archive was already
  unpacked → skip it next time.
- **119–120** — create `raw/`, print.
- **121** — `"group1A.tar.xz".split(".")[0]` → `"group1A"`.
- **122** — junk to skip: `__MACOSX` folders and `.DS_Store` files that Mac computers add to zips (we
  found them in IntelliRehabDS).

## Lines 123–138 — `unpack()`: zip, tar, and zips inside zips

```python
    if archive.suffix == ".zip":
        with zipfile.ZipFile(archive) as z:
            members = [n for n in z.namelist() if not n.startswith(junk)]
            target = target_folder(members, raw, stem)
            z.extractall(target, members)
    else:
        with tarfile.open(archive) as t:
            members = [m for m in t.getmembers() if not m.name.startswith(junk)]
            target = target_folder([m.name for m in members], raw, stem)
            t.extractall(target, members, filter="data")
        members = [m.name for m in members]
    for inner in [target / n for n in members if n.endswith(".zip")]:   # zips inside the zip
        with zipfile.ZipFile(inner) as z:
            z.extractall(inner.with_suffix(""), [n for n in z.namelist() if not n.startswith(junk)])
        inner.unlink()        # the unpacked copy is enough; the original stays in archives/
    marker.write_text("done\n")
```

- **123–127** — a `.zip`: list the names without the junk, choose the target folder, extract only those names.
- **128–133** — otherwise a tar archive (`.tar.xz`): same idea. `filter="data"` is a safety option of
  Python 3.12+: it refuses dangerous entries (absolute paths, `../` that would write outside the folder).
  Line 133 keeps only the names for the next step.
- **134–137** — ExeCheck's zip contains two more zips (`execheck.zip`, `uiprmd.zip`): unpack each into a
  folder with its name and delete the inner zip (the original stays in `archives/`).
- **138** — write the "done" marker.

## Lines 141–148 — `zenodo()`: file lists from Zenodo

```python
# ---------------------------------------------------------------- the 9 datasets
def zenodo(record, keep):
    out = []
    for f in get_json(f"https://zenodo.org/api/records/{record}")["files"]:
        if keep(f["key"]):
            out.append(Item(f["links"]["self"], f"archives/{f['key']}", f["size"],
                            unpack=f["key"].endswith(".zip")))
    return out
```

- **144** — Zenodo's API returns the record's files with name (`key`), size and download link.
- **145** — `keep` is a function that decides which files we want.
- **146–147** — one `Item` per wanted file, saved in `archives/`, unpacked if it is a zip.

## Lines 151–157 — UI-PRMD and IntelliRehabDS

```python
def uiprmd():
    return zenodo(23104965, lambda name: True)


def irds():
    # the ten DepthImages*.zip files (41 GB) are not needed
    return zenodo(4610859, lambda name: name in ("SkeletonData.zip", "readme.txt"))
```

- **151–152** — UI-PRMD: keep every file (`lambda name: True`).
- **155–157** — IntelliRehabDS: only the skeletons and the readme — not the ten 41-GB depth-image zips.

## Lines 160–165 — KERAAL

```python
def keraal():
    base = "https://keraal.enstb.org/data/"   # https: plain http may be redirected by the provider
    return [Item(base + "readme_files_format.txt", "archives/readme_files_format.txt", 5437),
            Item(base + "group1A.tar.xz", "archives/group1A.tar.xz", 1470137152, unpack=True),
            Item(base + "group2A.tar.xz", "archives/group2A.tar.xz", 354174988, unpack=True),
            Item(base + "group3.tar.xz", "archives/group3.tar.xz", 8714472496, extra=True, unpack=True)]
```

- **161** — **https** on purpose: we found that the Internet provider redirected plain `http` links
  to its own page.
- **162–165** — the format readme, labelled groups 1A and 2A, and group 3 (big, so `extra=True`).
  The exact sizes let `download()` verify each file.

## Lines 168–175 — ExeCheck (Dropbox)

```python
def execheck():
    base = "https://www.dropbox.com/scl/fo/afw5kn4tq12sd7t22nib9/"
    key = "?rlkey=utbatchbzwfafj5zg82xkp2cz&dl=1"
    # raw_data (48 GB of RGB-D videos) is left out on purpose
    return [Item(base + "AOqPX9v6zUT7ANJoYGD6CJ4/processing_scripts" + key,
                 "archives/processing_scripts.zip", 32172, unpack=True),
            Item(base + "ABJmQzmHzvySwmdxoicTp2k/processed_dataset" + key,
                 "archives/processed_dataset.zip", 138620451, unpack=True)]
```

- **169–170** — the shared folder address and its key; `dl=1` = "download" (not "show the web page").
- **171** — the 48 GB of raw videos are skipped.
- **172–175** — the two sub-folders, which Dropbox sends as zip files.

## Lines 178–188 — Google Drive folder listing (for KIMORE)

```python
KIMORE_ROOT = "1b1anGzSytePiCUyoz8AlGMV2G54e_ZeC"


def drive_list(folder_id):
    page = get(f"https://drive.google.com/embeddedfolderview?id={folder_id}").decode("utf-8", "replace")
    entries = []
    for m in re.finditer(r'<div class="flip-entry" id="entry-([^"]+)".*?'
                         r'<div class="flip-entry-title">(.*?)</div>', page, re.S):
        block = m.group(0)
        entries.append((m.group(1), html.unescape(m.group(2)), "/folders/" in block))
    return entries
```

- **178** — the id of KIMORE's shared Drive folder.
- **182** — Google's simple "embedded folder view" page lists a folder without needing a login.
- **184–185** — a **regular expression** finds every entry: its id and its title. `.*?` = "any text, as
  little as possible"; `re.S` lets `.` also match new lines.
- **186–187** — the entry's text contains `/folders/` if it is a folder; `html.unescape` fixes `&amp;`.
- **188** — a list of (id, name, is_folder).

## Lines 191–212 — `kimore()`: walk the Drive tree once

```python
def kimore():
    index = DATA / "05_KIMORE" / "_drive_index.json"
    if index.exists():
        files = json.loads(index.read_text(encoding="utf-8"))
    else:
        print("    reading the Google Drive folder tree (one time, ~1,200 small requests) ...")
        files, todo = [], [(KIMORE_ROOT, "")]
        while todo:
            fid, path = todo.pop()
            time.sleep(0.1)   # be gentle with Google Drive
            for eid, name, is_folder in drive_list(fid):
                if is_folder or "." not in name:
                    todo.append((eid, f"{path}{name}/"))
                else:
                    files.append([eid, path + name])
            print(f"\r    folders left: {len(todo):4d}   files found: {len(files):5d}", end="", flush=True)
        print()
        index.parent.mkdir(parents=True, exist_ok=True)
        index.write_text(json.dumps(sorted(files, key=lambda f: f[1]), indent=0), encoding="utf-8")
    return [Item(f"https://drive.google.com/uc?export=download&id={fid}", f"raw/{path}",
                 extra=path.lower().endswith(".avi"))
            for fid, path in files if path.lower().endswith((".csv", ".xlsx", ".avi"))]
```

- **192–194** — if the list of files was saved before, reuse it (no need to ask Google again).
- **196–197** — otherwise: a "to do" list of folders, starting with the root.
- **198–205** — take a folder, list it, put sub-folders on the to-do list and remember files with their
  path. A name without a dot is treated as a folder too. `time.sleep(0.1)` = be polite to Google.
- **206** — a live counter of folders left and files found.
- **208–209** — save the list as `_drive_index.json`, sorted by path.
- **210–212** — `Item`s for the CSV and Excel files (and the `.avi` depth videos as `extra`), saved
  under `raw/` with the same folder tree. Drive files download through `uc?export=download&id=...`.

> **Key idea — walking a tree with a to-do list.** Start: to-do = [root]. Take one folder, list it, add
> its sub-folders to the to-do list. Repeat until the list is empty. KIMORE: ~1,200 folders, 4,100 files.

## Lines 215–234 — MobiPhysio (Harvard Dataverse)

```python
def mobiphysio():
    meta = get_json("https://dataverse.harvard.edu/api/datasets/:persistentId/?persistentId=doi:10.7910/DVN/XSI0QN")
    items = []
    for f in meta["data"]["latestVersion"]["files"]:
        d = f["dataFile"]
        name, url = d["filename"], f"https://dataverse.harvard.edu/api/access/datafile/{d['id']}"
        if not name.endswith(".mp4"):
            if d.get("originalFileFormat"):        # Dataverse converted it to .tab: ask for the original
                name, url = d.get("originalFileName", name), url + "?format=original"
            items.append(Item(url, f"raw/{name}", d.get("originalFileSize") or d.get("filesize", 0)))
            continue
        parts = name[:-4].split("_")
        if len(parts) != 5:
            continue
        ex, person, angle, variation, _ = parts
        front_full = angle == "AF" and variation == "VFL"
        core = front_full and (ex == "E01" or person == "P02")
        if core or front_full:
            items.append(Item(url, f"raw/videos/{name}", d.get("filesize", 0), extra=not core))
    return items
```

- **216** — the dataset's description from the Dataverse API (all 3,688 files with id and size).
- **218–220** — for every file: its name and its download address.
- **221–225** — not a video (the scores CSV and the description): always download. If Dataverse
  converted a table to its own `.tab` format, `?format=original` asks for the original file.
- **226–229** — split a video name `E01_P02_AF_VFL_GM` into its 5 parts (skip names that do not fit).
- **230** — front camera AND full light.
- **231** — the core test set: E01 (abduction) for everybody, plus person P02 for every exercise.
- **232–233** — core videos are normal, other front/full-light videos are `extra`.
- **234** — return the list (the other 3,600 videos, 159 GB, are never downloaded).

## Lines 237–241 — FitAQA (Hugging Face)

```python
def fitaqa():
    repo = "https://huggingface.co/api/datasets/Kelly0510/FitAQA/tree/main?recursive=true"
    return [Item(f"https://huggingface.co/datasets/Kelly0510/FitAQA/resolve/main/{f['path']}",
                 f"raw/{f['path']}", f.get("size", 0))
            for f in get_json(repo) if f["type"] == "file" and f["path"] != ".gitattributes"]
```

- **238** — the API that lists every file of the dataset repository.
- **239–241** — every file except `.gitattributes`, downloaded through the `resolve/main/` address.

## Lines 244–261 — the table of datasets

```python
MANUAL_07 = """    Needs a Kaggle login - do it yourself (see 07_QEVD-FIT-COACH/README.md):
      1. sign in at kaggle.com   2. open kaggle.com/datasets/martinp77/qevd-fit-coach
      3. Download (1.55 GB)      4. unzip into data/07_QEVD-FIT-COACH/raw/"""
MANUAL_08 = """    Needs a Qualcomm login + accepting a research license - do it yourself
    (see 08_QEVD-FIT-300K/README.md). Not needed now; very large."""

DATASETS = {
    "01": ("01_UI-PRMD", uiprmd, None, "all 7 files"),
    "02": ("02_IntelliRehabDS", irds, None, "skeletons only, no depth images"),
    "03": ("03_KERAAL", keraal, None, "labelled groups 1A + 2A  | extra: group 3"),
    "04": ("04_ExeCheck", execheck, None, "processed data + scripts, no 48 GB raw videos"),
    "05": ("05_KIMORE", kimore, None, "skeleton CSV + score Excel  | extra: depth videos"),
    "06": ("06_MobiPhysio", mobiphysio, None, "scores + ~1 GB test videos  | extra: front/full-light set"),
    "07": ("07_QEVD-FIT-COACH", None, MANUAL_07, "manual (Kaggle login)"),
    "08": ("08_QEVD-FIT-300K", None, MANUAL_08, "manual (Qualcomm login), not needed now"),
    "09": ("09_FitAQA", fitaqa, None, "all files (annotations only)"),
}
ESTIMATES = {"05": (0.47e9, 9.1e9)}    # Drive does not give sizes: measured core, estimated depth videos
```

- **244–248** — the text printed for 07 and 08, which need a personal login (the script must not log in
  for you).
- **250–260** — one row per dataset: folder name, the function that lists its files (or `None`), the
  manual text, and a short description for `--list`.
- **261** — Google Drive does not give file sizes, so KIMORE's sizes are written by hand (measured).

## Lines 264–275 — `--list`

```python
def show_list():
    print(f"{'':3s} {'folder':20s} {'core':>10s} {'extra':>10s}   what")
    for key, (folder, fn, manual, what) in DATASETS.items():
        if fn is None:
            core = extra = "-"
        elif key in ESTIMATES:
            core, extra = (f"~{human(x)}" for x in ESTIMATES[key])
        else:
            items = fn()
            core = human(sum(i.size for i in items if not i.extra))
            extra = human(sum(i.size for i in items if i.extra))
        print(f"{key:3s} {folder:20s} {core:>10s} {extra:>10s}   {what}")
```

- **265** — a header row (`:20s` = 20 characters wide, `:>10s` = right-aligned in 10).
- **267–268** — manual datasets: no sizes.
- **269–270** — KIMORE: the estimates.
- **271–274** — others: build the file list and add up the sizes of core and extra files.
- **275** — one row per dataset.

## Lines 278–299 — `run()`: download the chosen datasets

```python
def run(keys, extra):
    total = 0
    for key in keys:
        folder, fn, manual, _ = DATASETS[key]
        print(f"\n=== {folder}")
        if fn is None:
            print(manual)
            continue
        root = DATA / folder
        items = [i for i in fn() if extra or not i.extra]
        print(f"    {len(items)} files, {human(sum(i.size for i in items)) if all(i.size for i in items) else 'size unknown'}")
        many = len(items) > 20          # many small files: one counter line instead of one line each
        for n, item in enumerate(items, 1):
            dest = root / item.dest
            if many:
                print(f"\r    file {n}/{len(items)}  {dest.name[:50]:50s}", end="", flush=True)
            total += download(item.url, dest, item.size, quiet=many)
            if item.unpack:
                unpack(dest, root / "raw")
        if many:
            print()
    print(f"\nDone. Downloaded {human(total)} this time.")
```

- **281–285** — for each dataset: print its name; manual ones only print their steps.
- **286–287** — the dataset folder and its files (with or without the extras).
- **288** — how many files and their total size (if every size is known).
- **289** — more than 20 files (KIMORE: ~2,000) → show one counter line instead of one line per file.
- **290–296** — download each file; unpack it if needed.
- **297–299** — end the counter line; print the total downloaded.

## Lines 302–315 — `main()`

```python
def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("datasets", nargs="*", help="01 ... 09, or 'all'")
    p.add_argument("--extra", action="store_true", help="also download the big optional files")
    p.add_argument("--list", action="store_true", help="show sizes and exit")
    args = p.parse_args()
    if args.list or not args.datasets:
        show_list()
        return
    keys = list(DATASETS) if "all" in args.datasets else [k.zfill(2) for k in args.datasets]
    bad = [k for k in keys if k not in DATASETS]
    if bad:
        sys.exit(f"unknown dataset(s): {bad}. Use 01 ... 09 or all.")
    run(keys, args.extra)
```

- **303** — `description=__doc__` shows the docstring in `--help`; `RawDescriptionHelpFormatter` keeps its
  line breaks.
- **304–306** — the dataset numbers, `--extra`, `--list`.
- **308–310** — `--list` or no dataset given → show the table and stop.
- **311** — `all` → every dataset; otherwise `"3"` → `"03"` (`zfill(2)` adds a leading zero).
- **312–314** — unknown numbers → stop with a message.
- **315** — go.

## Lines 318–319

```python
if __name__ == "__main__":
    main()
```

- **318–319** — run `main()` when started directly.

---

## Summary
- One function per website builds a list of `Item`s; `download()` and `unpack()` are shared.
- Safe to re-run: complete files are skipped, `.part` files are resumed with HTTP `Range`, archives are
  unpacked once (marker file).
- Protections we added after real problems: https for KERAAL, refuse HTML pages instead of files,
  skip Mac junk, one folder per archive, unpack zips inside zips.

---

*Matches the code on 2026-10-17.*
