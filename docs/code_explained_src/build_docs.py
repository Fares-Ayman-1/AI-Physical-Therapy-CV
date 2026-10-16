"""Build docs/code_explained/{en,ar}/*.md from the sources in docs/code_explained_src/{en,ar}/.

    python docs/code_explained_src/build_docs.py

Edit the SOURCES here, never the built pages. When the code changes, fix the line ranges in the
sources and run this again: the checks below say what is out of date.

Markers in the sources:
    @code <path> <a>-<b>        -> the exact lines a..b of the file in a code block
    @file <path>                -> link to the file + its number of lines
Arabic files: every text part is wrapped in <div dir="rtl"> ... </div>; code blocks stay outside
(left-to-right).
Checks: every code file of the project is explained, every non-blank line of it is covered by a
@code range exactly once (per language), and every relative link points to an existing file.
Built pages without a source (e.g. after a page was renamed) are removed.
"""
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

SRC = Path(__file__).resolve().parent
ROOT = SRC.parents[1]
OUT = ROOT / "docs" / "code_explained"
DATE = date.today().isoformat()
CODE_FILES = ["prototype/**/*.py", "prototype/exercises/*.json", "data/download_data.py",
              "data_pipeline/**/*.py", ".gitignore"]
CODE_RE = re.compile(r"^@{1,2}code\s+(\S+)\s+(\d+)-(\d+)\s*$")
FILE_RE = re.compile(r"^@{1,2}file\s+(\S+)\s*$")
LANG = {".py": "python", ".json": "json", ".txt": "text", "": "text", ".gitignore": "gitignore"}


def file_lines(rel):
    return (ROOT / rel).read_text(encoding="utf-8").splitlines()


def build_one(src: Path, lang: str, coverage: dict) -> str:
    depth = len(Path("docs/code_explained").parts) + 1          # en/ or ar/ folder
    up = "../" * depth
    out, text_buf = [], []

    def flush_text():
        text = "\n".join(text_buf).strip("\n")
        text_buf.clear()
        if not text.strip():
            return
        if lang == "ar":
            out.append(f'<div dir="rtl" markdown="1">\n\n{text}\n\n</div>')
        else:
            out.append(text)

    in_fence = False
    fence_buf = []
    for line in src.read_text(encoding="utf-8").splitlines():
        if line.startswith("```"):                              # hand-written code blocks in the source
            if not in_fence:
                flush_text()
                in_fence, fence_buf = True, [line]
            else:
                fence_buf.append(line)
                out.append("\n".join(fence_buf))
                in_fence = False
            continue
        if in_fence:
            fence_buf.append(line)
            continue
        m = CODE_RE.match(line)
        if m:
            flush_text()
            rel, a, b = m.group(1), int(m.group(2)), int(m.group(3))
            lines = file_lines(rel)
            if not (1 <= a <= b <= len(lines)):
                raise SystemExit(f"{src.name}: {rel} {a}-{b} out of range (file has {len(lines)} lines)")
            coverage[rel].append((a, b, src.name))
            suffix = Path(rel).suffix or Path(rel).name
            out.append(f"```{LANG.get(suffix, 'text')}\n" + "\n".join(lines[a - 1:b]) + "\n```")
            continue
        m = FILE_RE.match(line)
        if m:
            rel = m.group(1)
            n = len(file_lines(rel))
            label = "File" if lang == "en" else "الملف"
            unit = "lines" if lang == "en" else "سطرًا"
            text_buf.append(f"**{label}:** [`{rel}`]({up}{rel}) — {n} {unit}")
            continue
        text_buf.append(line)
    flush_text()
    stamp = (f"*Matches the code on {DATE}.*" if lang == "en"
             else f'<div dir="rtl" markdown="1">\n\n*هذا الشرح مطابق للكود بتاريخ {DATE}.*\n\n</div>')
    return "\n\n".join(out) + "\n\n---\n\n" + stamp + "\n"


def check_links(md: str, out_file: Path, problems: list):
    for target in re.findall(r"\]\(([^)#\s]+)(?:#[^)]*)?\)", md):
        if target.startswith(("http://", "https://", "mailto:")):
            continue
        if not (out_file.parent / target).resolve().exists():
            problems.append(f"{out_file.relative_to(ROOT)}: broken link -> {target}")


def main():
    problems = []
    code_files = {p.relative_to(ROOT).as_posix() for pattern in CODE_FILES for p in ROOT.glob(pattern)
                  if "__pycache__" not in p.parts}
    for lang in ("en", "ar"):
        coverage = defaultdict(list)
        sources = sorted((SRC / lang).glob("*.md"))
        for src in sources:
            md = build_one(src, lang, coverage)
            dest = OUT / lang / src.name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(md, encoding="utf-8")
            check_links(md, dest, problems)
        for old in sorted(set((OUT / lang).glob("*.md")) - {OUT / lang / s.name for s in sources}):
            old.unlink()                                        # a built page whose source is gone
            print(f"[{lang}] removed old page {old.name}")
        for rel in sorted(code_files - set(coverage)):
            problems.append(f"[{lang}] {rel}: not explained on any page")
        # coverage: every non-blank line of each explained file
        for rel, ranges in sorted(coverage.items()):
            lines = file_lines(rel)
            covered = [0] * (len(lines) + 1)
            for a, b, _ in ranges:
                for i in range(a, b + 1):
                    covered[i] += 1
            missing = [i for i in range(1, len(lines) + 1) if lines[i - 1].strip() and covered[i] == 0]
            twice = [i for i in range(1, len(lines) + 1) if covered[i] > 1]
            if missing:
                problems.append(f"[{lang}] {rel}: lines not explained: {compress(missing)}")
            if twice:
                problems.append(f"[{lang}] {rel}: lines shown twice: {compress(twice)}")
        print(f"[{lang}] {len(coverage)} code files covered")
    top = SRC / "README.md"
    if top.exists():
        md = top.read_text(encoding="utf-8")
        (OUT / "README.md").write_text(md, encoding="utf-8")
        check_links(md, OUT / "README.md", problems)
    print("\n".join(problems) if problems else "all checks passed")
    return 1 if problems else 0


def compress(nums):
    out, start = [], None
    for i, n in enumerate(nums):
        if start is None:
            start = n
        if i + 1 == len(nums) or nums[i + 1] != n + 1:
            out.append(f"{start}" if start == n else f"{start}-{n}")
            start = None
    return ", ".join(out)


if __name__ == "__main__":
    sys.exit(main())
