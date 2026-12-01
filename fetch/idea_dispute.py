"""Download the IDEA Part B Dispute Resolution state-level data file (Section 618): written signed complaints,
mediation requests and agreements, due process complaints, resolution meetings, and hearings, one row per state.

Saves fetch/raw/idea_dispute__<year>.csv. Run: python fetch/idea_dispute.py
"""
from __future__ import annotations

import sys

from edgov_find import download, find_newest

NAME = "idea_dispute"
DS = "https://data.ed.gov/dataset/19666ae7-6e53-4cb7-8b86-31795955de11/resource/"
# Known addresses, newest first (from catalog.data.gov, checked 2026-12). The catalog search runs first and finds newer years
# (2023-24 is an .xlsx data file, bdispres2023-24.xlsx; the static tables 2324-bdispres-1.xlsx to -4.xlsx are not used).
KNOWN = [
    ("2023-24", DS + "3af450f2-c3fa-421a-87ae-7d172349e1d9/download/bdispres2023-24.xlsx"),   # also used by fetch/history/download_state.py
    ("2022-23", DS + "ff09e22d-fc88-404b-9527-8e5e6766d12f/download/bdispres2022-23.csv"),
    ("2021-22", DS + "57827762-f1d5-4d74-a356-2091b4c1aa67/download/bdispres2021-22.csv"),
]


def main() -> int:
    print("IDEA Part B Dispute Resolution state file")
    found = find_newest(r"^bdispres(20\d\d)-\d\d\.(csv|xlsx|zip)$", ["bdispres", "Part B Dispute Resolution"])
    cands = list(dict.fromkeys(found + KNOWN))
    return 0 if download(NAME, cands) else 1


if __name__ == "__main__":
    sys.exit(main())
