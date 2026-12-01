"""Download the IDEA Part B LEA Maintenance of Effort (MOE) Reduction and Coordinated Early Intervening Services (CEIS)
data file (Section 618). One row per district (LEA/ESA) that received an IDEA subgrant, with whether the district was
required to reserve 15% of its IDEA Part B funds for comprehensive CEIS because the state identified significant
disproportionality, whether it voluntarily used funds for CEIS, and any MOE reduction it took.

Saves fetch/raw/idea_moe_ceis__<year>.csv. Run: python fetch/idea_moe_ceis.py
"""
from __future__ import annotations

import sys

from edgov_find import download, find_newest

NAME = "idea_moe_ceis"
# Known addresses, newest first (from catalog.data.gov, checked 2026-12). The catalog search runs first and finds newer years.
KNOWN = [
    ("2023-24", "https://data.ed.gov/dataset/8b48c377-6361-4c2f-bc38-4afc4e5be46c/resource/42c4d1ae-93ff-49e3-8866-c95b1a5d7235/download/bmaintenancedistrict2023-24.csv"),
]


def main() -> int:
    print("IDEA Part B LEA MOE reduction and CEIS file")
    # bmaintenancedistrict2023-24.csv, not the static tables (2324-bmaintenancedistrict-4.xlsx)
    found = find_newest(r"^bmaintenancedistrict(20\d\d)-\d\d\.(csv|xlsx|zip)$", ["bmaintenancedistrict", "Maintenance of Effort Reduction"])
    cands = list(dict.fromkeys(found + KNOWN))
    return 0 if download(NAME, cands) else 1


if __name__ == "__main__":
    sys.exit(main())
