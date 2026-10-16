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

DATA = Path(__file__).resolve().parent
HEADERS = {"User-Agent": "Mozilla/5.0 (AI-Physical-Therapy dataset downloader)"}
MB = 1e6


@dataclass
class Item:
    url: str
    dest: str             # path inside the dataset folder
    size: int = 0         # bytes, 0 = unknown
    extra: bool = False   # only with --extra
    unpack: bool = False  # unpack into raw/ after download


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


def get_json(url):
    return json.loads(get(url).decode("utf-8"))


def human(n):
    return f"{n / 1e9:.2f} GB" if n >= 1e9 else f"{n / MB:.1f} MB"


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


def target_folder(names, raw: Path, stem: str):
    """One folder per archive: raw/<top> if the archive already has a single top folder, else raw/<stem>."""
    names = [n[2:] if n.startswith("./") else n for n in names]
    tops = {n.split("/")[0] for n in names if n.strip("/")}
    single_dir = len(tops) == 1 and any("/" in n.strip("/") for n in names)
    return raw if single_dir else raw / stem


def unpack(archive: Path, raw: Path):
    marker = raw / f".unpacked_{archive.name}"
    if marker.exists():
        return
    raw.mkdir(parents=True, exist_ok=True)
    print(f"    unpacking {archive.name} ...")
    stem = archive.name.split(".")[0]                  # "group1A.tar.xz" -> "group1A"
    junk = ("__MACOSX", ".DS_Store")                   # macOS leftovers inside some zips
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


# ---------------------------------------------------------------- the 9 datasets
def zenodo(record, keep):
    out = []
    for f in get_json(f"https://zenodo.org/api/records/{record}")["files"]:
        if keep(f["key"]):
            out.append(Item(f["links"]["self"], f"archives/{f['key']}", f["size"],
                            unpack=f["key"].endswith(".zip")))
    return out


def uiprmd():
    return zenodo(23104965, lambda name: True)


def irds():
    # the ten DepthImages*.zip files (41 GB) are not needed
    return zenodo(4610859, lambda name: name in ("SkeletonData.zip", "readme.txt"))


def keraal():
    base = "https://keraal.enstb.org/data/"   # https: plain http may be redirected by the provider
    return [Item(base + "readme_files_format.txt", "archives/readme_files_format.txt", 5437),
            Item(base + "group1A.tar.xz", "archives/group1A.tar.xz", 1470137152, unpack=True),
            Item(base + "group2A.tar.xz", "archives/group2A.tar.xz", 354174988, unpack=True),
            Item(base + "group3.tar.xz", "archives/group3.tar.xz", 8714472496, extra=True, unpack=True)]


def execheck():
    base = "https://www.dropbox.com/scl/fo/afw5kn4tq12sd7t22nib9/"
    key = "?rlkey=utbatchbzwfafj5zg82xkp2cz&dl=1"
    # raw_data (48 GB of RGB-D videos) is left out on purpose
    return [Item(base + "AOqPX9v6zUT7ANJoYGD6CJ4/processing_scripts" + key,
                 "archives/processing_scripts.zip", 32172, unpack=True),
            Item(base + "ABJmQzmHzvySwmdxoicTp2k/processed_dataset" + key,
                 "archives/processed_dataset.zip", 138620451, unpack=True)]


KIMORE_ROOT = "1b1anGzSytePiCUyoz8AlGMV2G54e_ZeC"


def drive_list(folder_id):
    page = get(f"https://drive.google.com/embeddedfolderview?id={folder_id}").decode("utf-8", "replace")
    entries = []
    for m in re.finditer(r'<div class="flip-entry" id="entry-([^"]+)".*?'
                         r'<div class="flip-entry-title">(.*?)</div>', page, re.S):
        block = m.group(0)
        entries.append((m.group(1), html.unescape(m.group(2)), "/folders/" in block))
    return entries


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


def fitaqa():
    repo = "https://huggingface.co/api/datasets/Kelly0510/FitAQA/tree/main?recursive=true"
    return [Item(f"https://huggingface.co/datasets/Kelly0510/FitAQA/resolve/main/{f['path']}",
                 f"raw/{f['path']}", f.get("size", 0))
            for f in get_json(repo) if f["type"] == "file" and f["path"] != ".gitattributes"]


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


if __name__ == "__main__":
    main()
