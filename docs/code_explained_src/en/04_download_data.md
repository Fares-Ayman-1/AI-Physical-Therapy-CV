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

@file data/download_data.py

## Lines 1–15 — the docstring (also the `--help` text)
@code data/download_data.py 1-15

- **1–15** — how to use the script. This text is also shown by `--help` (line 303 passes `__doc__`).
  Important promises it makes: standard library only; run again to resume; archives in `archives/`,
  unpacked data in `raw/`; datasets 07 and 08 need your own login.

## Lines 16–27 — imports
@code data/download_data.py 16-27

- **16** — `argparse` (command line). **17** — `html` (turn `&amp;` into `&` in Google Drive page names).
- **18** — `json`. **19** — `re` (regular expressions: find patterns in text).
- **20** — `sys` (exit with a message). **21** — `tarfile` (open `.tar.xz` archives).
- **22** — `time` (wait between retries, measure speed). **23–24** — `urllib` (internet).
- **25** — `zipfile`. **26** — `dataclass`. **27** — `Path`.

## Lines 29–31 — constants
@code data/download_data.py 29-31

- **29** — `DATA` = the `data/` folder (the folder of this script), wherever you run it from.
- **30** — a browser-like "User-Agent": some servers refuse requests that do not say who they are.
- **31** — 1 MB = 1,000,000 bytes.

## Lines 34–40 — `Item`: one file to download
@code data/download_data.py 34-40

- **36** — the web address. **37** — where to save it inside the dataset folder (e.g. `archives/x.zip`).
- **38** — the expected size in bytes (0 = unknown); used to check the download is complete.
- **39** — `extra=True` → only downloaded with `--extra` (big optional files).
- **40** — `unpack=True` → unpack into `raw/` after downloading.

## Lines 43–54 — `get()`: read a web page, with retries
@code data/download_data.py 43-54

- **45** — prepare the request with our headers.
- **46** — try up to 4 times.
- **47–49** — open the address (give up after `timeout` seconds) and return all the bytes. `with` closes
  the connection automatically.
- **50** — any problem (no internet for a moment, server busy)…
- **51–52** — …on the 4th failure, give up: `raise` passes the error on.
- **53–54** — otherwise print it and wait 3, 6, then 9 seconds before trying again.

## Lines 57–62 — two tiny helpers
@code data/download_data.py 57-62

- **57–58** — `get_json()`: download and decode JSON (the Zenodo, Dataverse and Hugging Face APIs answer in JSON).
- **61–62** — `human()`: 1 470 137 152 → `"1.47 GB"`, 5 437 → `"0.0 MB"`; easy to read sizes.

## Lines 65–75 — `download()`: preparing a resumable download
@code data/download_data.py 65-75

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
@code data/download_data.py 76-104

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
@code data/download_data.py 107-112

- **108** — some archives contain one top folder (e.g. `Movements/...`), others contain loose files.
- **109** — remove a leading `./` from names (some tar files write `./annotatorA/...`).
- **110** — the set of first parts of every name (the "top" names).
- **111** — exactly one top name and it is a folder (some name has a `/` after it).
- **112** — yes → unpack straight into `raw/` (giving `raw/Movements/`); no → into `raw/<archive name>/`
  (so files of different archives never mix — this fixed KERAAL groups 1A and 2A being mixed).

## Lines 115–122 — `unpack()`: start
@code data/download_data.py 115-122

- **116–118** — a hidden marker file `raw/.unpacked_<name>` records that this archive was already
  unpacked → skip it next time.
- **119–120** — create `raw/`, print.
- **121** — `"group1A.tar.xz".split(".")[0]` → `"group1A"`.
- **122** — junk to skip: `__MACOSX` folders and `.DS_Store` files that Mac computers add to zips (we
  found them in IntelliRehabDS).

## Lines 123–138 — `unpack()`: zip, tar, and zips inside zips
@code data/download_data.py 123-138

- **123–127** — a `.zip`: list the names without the junk, choose the target folder, extract only those names.
- **128–133** — otherwise a tar archive (`.tar.xz`): same idea. `filter="data"` is a safety option of
  Python 3.12+: it refuses dangerous entries (absolute paths, `../` that would write outside the folder).
  Line 133 keeps only the names for the next step.
- **134–137** — ExeCheck's zip contains two more zips (`execheck.zip`, `uiprmd.zip`): unpack each into a
  folder with its name and delete the inner zip (the original stays in `archives/`).
- **138** — write the "done" marker.

## Lines 141–148 — `zenodo()`: file lists from Zenodo
@code data/download_data.py 141-148

- **144** — Zenodo's API returns the record's files with name (`key`), size and download link.
- **145** — `keep` is a function that decides which files we want.
- **146–147** — one `Item` per wanted file, saved in `archives/`, unpacked if it is a zip.

## Lines 151–157 — UI-PRMD and IntelliRehabDS
@code data/download_data.py 151-157

- **151–152** — UI-PRMD: keep every file (`lambda name: True`).
- **155–157** — IntelliRehabDS: only the skeletons and the readme — not the ten 41-GB depth-image zips.

## Lines 160–165 — KERAAL
@code data/download_data.py 160-165

- **161** — **https** on purpose: we found that the Internet provider redirected plain `http` links
  to its own page.
- **162–165** — the format readme, labelled groups 1A and 2A, and group 3 (big, so `extra=True`).
  The exact sizes let `download()` verify each file.

## Lines 168–175 — ExeCheck (Dropbox)
@code data/download_data.py 168-175

- **169–170** — the shared folder address and its key; `dl=1` = "download" (not "show the web page").
- **171** — the 48 GB of raw videos are skipped.
- **172–175** — the two sub-folders, which Dropbox sends as zip files.

## Lines 178–188 — Google Drive folder listing (for KIMORE)
@code data/download_data.py 178-188

- **178** — the id of KIMORE's shared Drive folder.
- **182** — Google's simple "embedded folder view" page lists a folder without needing a login.
- **184–185** — a **regular expression** finds every entry: its id and its title. `.*?` = "any text, as
  little as possible"; `re.S` lets `.` also match new lines.
- **186–187** — the entry's text contains `/folders/` if it is a folder; `html.unescape` fixes `&amp;`.
- **188** — a list of (id, name, is_folder).

## Lines 191–212 — `kimore()`: walk the Drive tree once
@code data/download_data.py 191-212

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
@code data/download_data.py 215-234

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
@code data/download_data.py 237-241

- **238** — the API that lists every file of the dataset repository.
- **239–241** — every file except `.gitattributes`, downloaded through the `resolve/main/` address.

## Lines 244–261 — the table of datasets
@code data/download_data.py 244-261

- **244–248** — the text printed for 07 and 08, which need a personal login (the script must not log in
  for you).
- **250–260** — one row per dataset: folder name, the function that lists its files (or `None`), the
  manual text, and a short description for `--list`.
- **261** — Google Drive does not give file sizes, so KIMORE's sizes are written by hand (measured).

## Lines 264–275 — `--list`
@code data/download_data.py 264-275

- **265** — a header row (`:20s` = 20 characters wide, `:>10s` = right-aligned in 10).
- **267–268** — manual datasets: no sizes.
- **269–270** — KIMORE: the estimates.
- **271–274** — others: build the file list and add up the sizes of core and extra files.
- **275** — one row per dataset.

## Lines 278–299 — `run()`: download the chosen datasets
@code data/download_data.py 278-299

- **281–285** — for each dataset: print its name; manual ones only print their steps.
- **286–287** — the dataset folder and its files (with or without the extras).
- **288** — how many files and their total size (if every size is known).
- **289** — more than 20 files (KIMORE: ~2,000) → show one counter line instead of one line per file.
- **290–296** — download each file; unpack it if needed.
- **297–299** — end the counter line; print the total downloaded.

## Lines 302–315 — `main()`
@code data/download_data.py 302-315

- **303** — `description=__doc__` shows the docstring in `--help`; `RawDescriptionHelpFormatter` keeps its
  line breaks.
- **304–306** — the dataset numbers, `--extra`, `--list`.
- **308–310** — `--list` or no dataset given → show the table and stop.
- **311** — `all` → every dataset; otherwise `"3"` → `"03"` (`zfill(2)` adds a leading zero).
- **312–314** — unknown numbers → stop with a message.
- **315** — go.

## Lines 318–319
@code data/download_data.py 318-319

- **318–319** — run `main()` when started directly.

---

## Summary
- One function per website builds a list of `Item`s; `download()` and `unpack()` are shared.
- Safe to re-run: complete files are skipped, `.part` files are resumed with HTTP `Range`, archives are
  unpacked once (marker file).
- Protections we added after real problems: https for KERAAL, refuse HTML pages instead of files,
  skip Mac junk, one folder per archive, unpack zips inside zips.
