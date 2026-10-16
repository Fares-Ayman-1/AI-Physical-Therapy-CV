"""One reader per dataset. Each has  read(limit=None, log=None) -> iterator of Recording."""
from . import execheck, irds, keraal, kimore, mobiphysio, qevd, uiprmd

READERS = {
    "uiprmd": uiprmd.read,          # 01
    "irds": irds.read,              # 02
    "keraal": keraal.read,          # 03
    "execheck": execheck.read,      # 04
    "kimore": kimore.read,          # 05
    "mobiphysio": mobiphysio.read,  # 06 (runs MediaPipe on the videos, ~5 min the first time)
    "qevd": qevd.read,              # 07 (runs MediaPipe on 100 long videos: hours; not in the default run)
}
DEFAULT = ["uiprmd", "irds", "keraal", "execheck", "kimore", "mobiphysio"]
# 08 QEVD-FIT-300K: not downloaded.  09 FitAQA: already plain tables (parquet), nothing to read.
