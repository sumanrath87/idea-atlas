# New data sources: spec (researched 30 November 2026)

Scope: three federal sources to add to the district pages. All join on the 7-digit NCES LEAID, using
`leaid()` in `clean/build_districts.py`. Rates use the existing `rate()` helper: rates per 100, hidden
when the denominator is under `minimum_group` (10).

Confidence key: **CONFIRMED** = checked against the file itself or an official page during this research.
**UNCONFIRMED** = not verifiable from this container (ed.gov and ED Data Express pages are blocked here or
render only in a browser). Verify these on the first GitHub Actions discovery run.

---

## 1. CRDC course access for students with disabilities (IDEA): AP, gifted and talented, Algebra I, advanced math

Status: **CONFIRMED, ready to build.** No new download is needed.

### Source and year
- Already downloaded: `fetch/raw/crdc__2023-24-crdc-data.zip`, from
  `https://civilrightsdata.ed.gov/assets/ocr/docs/2023-24-crdc-data.zip` (listed in `config/confirmed.yml`).
- 2023-24 is the newest CRDC. ED published it quietly in late August or early September 2026, more than
  eight months late (Education Week, Sept 2026). ED did not release the nonbinary counts or the
  gender-identity harassment items. In the file, every `_X` column is `-10`.
- The 2021-22 CRDC is older. Use it only for a trend line.

### Files in the ZIP (school level; 97,094 rows each; every row has a 7-digit `LEAID` and a `COMBOKEY`)
| ZIP member | Size | Indicator column | Students with disabilities (IDEA) | All students |
|---|---|---|---|---|
| `SCH/Advanced Placement.csv` | 62 MB | `SCH_APENR_IND` (Yes / -9 / -5) | `SCH_APENR_IDEA_M`, `SCH_APENR_IDEA_F` (in at least one AP course) | `TOT_APENR_M`, `TOT_APENR_F` |
| same file, by subject | | `SCH_APMATHENR_IND`, `SCH_APSCIENR_IND`, `SCH_APCOMPENR_IND`, `SCH_APOTHENR_IND` | `SCH_APMATHENR_IDEA_*`, `SCH_APSCIENR_IDEA_*`, `SCH_APCOMPENR_IDEA_*`, `SCH_APOTHENR_IDEA_*` | `TOT_AP{MATH,SCI,COMP,OTH}ENR_*` |
| `SCH/Gifted and Talented.csv` | 20 MB | `SCH_GT_IND` (Yes / No) | `SCH_GTENR_IDEA_M`, `SCH_GTENR_IDEA_F` | `TOT_GTENR_M`, `TOT_GTENR_F` |
| `SCH/Algebra I.csv` | 69 MB | `SCH_ALGENR_G07_IND`, `SCH_ALGENR_G08_IND` | Enrolled: `SCH_ALGENR_G0708_IDEA_*` (grades 7-8), `SCH_ALGENR_GS0910_IDEA_*` (grades 9-10), `SCH_ALGENR_GS1112_IDEA_*` (grades 11-12). Passed: `SCH_ALGPASS_G0708_IDEA_*`, `SCH_ALGPASS_GS0910_IDEA_*`, `SCH_ALGPASS_GS1112_IDEA_*` | `TOT_ALGENR_*`, `TOT_ALGPASS_*` |
| `SCH/Advanced Mathematics.csv` | 20 MB | none | `SCH_MATHENR_ADVM_IDEA_M`, `SCH_MATHENR_ADVM_IDEA_F` | `TOT_MATHENR_ADVM_M`, `TOT_MATHENR_ADVM_F` |
| `SCH/Calculus.csv` | 20 MB | none | `SCH_MATHENR_CALC_IDEA_M`, `SCH_MATHENR_CALC_IDEA_F` | `TOT_MATHENR_CALC_*` |
| `SCH/Enrollment.csv` (denominator) | 50 MB | none | `TOT_IDEAENR_M`, `TOT_IDEAENR_F` (already used as `enr_idea`) | `TOT_ENR_M`, `TOT_ENR_F` |

Also present, with the same `_IDEA_M` / `_IDEA_F` pattern: `SCH/Dual Enrollment.csv` (`SCH_DUALENR_IDEA_*`)
and `SCH/International Baccalaureate.csv` (`SCH_IBENR_IDEA_*`).

Note on names: the course counts use `SCH_..._IDEA_M` / `_F`, but the totals use `TOT_..._M` / `_F`. Do not
look for `TOT_APENR_IDEA`; it does not exist.

### Reserve codes found in these columns (full-file counts, 2023-24)
- `-9` (not applicable or skipped): the school does not offer the course or program, or has no such
  grades. Treat it as **not offered** at that school, not as zero in the denominator. See the formulas below.
- `-10`: every `_X` (nonbinary) column. Ignore it.
- `-5` (action plan): 1 school in the AP file. `-3` (skip-logic failure): a few rows in the Algebra and
  Enrollment files. Treat both as `not_reported` for that school, which makes the district `ok_partial`,
  as the existing CRDC loop already does.
- **There are no privacy-suppression codes** (`-12`, `-6`, `-11`) in any of these IDEA columns.
  CRDC protects privacy by **perturbation**, not suppression. The 2021-22 User's Manual (section 5.2.1)
  says counts were adjusted by adding or subtracting one case and by random data swapping, applied to all
  student counts, and that the method has **no threshold for aggregation at the LEA level**. It also says
  that for outcome data such as Algebra passing, zeros were included in the perturbation. The manual lists
  `-12` = suppressed for privacy and `-6` = force certified. **UNCONFIRMED for 2023-24:** no 2023-24 User's
  Manual was found online. The existing code comment in `build_districts.py` ("-6 and -11 = withheld for
  privacy") may be outdated. Check it against the 2023-24 manual when it appears.
- Display consequence: very small counts (1 or 2) can be noise. Apply the minimum group of 10 to the
  denominator, as now. Consider adding a page note that civil rights counts carry small random
  adjustments.

### District formulas (sum schools to LEAID, then use `rate()`)
Sum male and female values for each school. Values below 0 count as 0 in sums. Then group by `leaid(LEAID)`.

1. **AP participation, students with IEPs**
   `ap_idea_rate = 100 * Σ(SCH_APENR_IDEA_M + _F) / Σ(TOT_IDEAENR_M + _F over schools where SCH_APENR_IND == "Yes")`
   Comparison: `ap_all_rate = 100 * Σ(TOT_APENR_M + _F) / Σ(TOT_ENR_M + _F over the same AP schools)`.
   Join Enrollment to AP on `COMBOKEY`. Status: if no school in the district has `SCH_APENR_IND == "Yes"`,
   use the new status `not_offered`, not `none`.
   Caveat: CRDC has no IDEA enrollment by grade, so the denominator is all grades in schools that offer AP.
   OCR's own denominator for its published AP tables was not checked. Say "in schools that offer AP".
2. **Gifted and talented, students with IEPs**
   `gt_idea_rate = 100 * Σ(SCH_GTENR_IDEA_M + _F) / Σ(TOT_IDEAENR_M + _F where SCH_GT_IND == "Yes")`
   Comparison: `gt_all_rate = 100 * Σ(TOT_GTENR_*) / Σ(TOT_ENR_* where SCH_GT_IND == "Yes")`.
   A ratio of the two is a useful "representation ratio".
3. **Algebra I passing, grades 9-10, students with IEPs**
   `alg_pass_idea = 100 * Σ(SCH_ALGPASS_GS0910_IDEA_*) / Σ(SCH_ALGENR_GS0910_IDEA_*)`
   Use this as the main Algebra figure because it has a correct IDEA denominator.
   Optional early-Algebra measure: `alg78_idea_count = Σ(SCH_ALGENR_G0708_IDEA_*)`. Show it as a count only.
   There is no IDEA grade-8 enrollment, so a rate would need the all-grade IDEA count.
4. **Advanced math and calculus, students with IEPs**
   `advm_idea_share = 100 * Σ(SCH_MATHENR_ADVM_IDEA_*) / Σ(TOT_MATHENR_ADVM_*)`. This is the share of
   advanced-math students who have IEPs. Compare it with the district's IDEA share of enrollment
   (`enr_idea / enr_total`, already computed).

### Implementation
Add entries to the `groups` dict in section 6 of `build_districts.py`, for example
`"ap_idea": ("SCH/Advanced Placement.csv", ["SCH_APENR_IDEA"])` and `"ap_all": (..., ["TOT_APENR"])`.
The loop already appends `_M` / `_F` / `_X`.

The loop cannot apply the "only schools that offer it" denominator. Add a small step: read the
indicator column, mask `TOT_IDEAENR` by `IND == "Yes"`, and group-sum by LEAID.

### Prototype numbers (2023-24, computed in this session; repo not changed)
- 17,591 LEAs in the CRDC.
- **AP:** 7,849 LEAs have an AP school, and 7,720 of them have at least 10 IDEA students in AP schools.
  Nationally, 4.1% of IDEA students in AP schools take AP, compared with 21.7% of all students.
- **Gifted and talented:** 8,356 LEAs have a GT school, and 8,213 of them have at least 10 IDEA students.
  Nationally, 2.9% of IDEA students in GT schools are in GT, compared with 10.4% of all students.
- **Algebra I:** 78.1% of IDEA students in grades 9-10 Algebra I passed.

### Citation
U.S. Department of Education, Office for Civil Rights, Civil Rights Data Collection, 2023-24. The CRDC
is public domain. The manual says reproduction is authorized without permission.

---

## 2. EDFacts Adjusted Cohort Graduation Rate (ACGR), LEA level, children with disabilities

Status: **Year CONFIRMED. Exact file URL and column layout UNCONFIRMED.**

### Year
- **Latest: SY 2022-23.** ED Data Express homepage, Data Spotlight dated 12/11/2024: 2022-2023
  graduation rate data is "available for download at the SEA, LEA, and school levels".
- No 2023-24 ACGR release was found (searched Nov 2026). A March 2026 ED fact sheet still cites SY 2021-22
  ACGR, retrieved from eddataexpress.ed.gov on 20 Feb 2026.
- EDFacts file specs: FS150 / DG695 (four-year ACGR) and FS151 / DG696 (cohort count).

### Where to get it
- Landing page: `https://eddataexpress.ed.gov/download/data-library`. Alternatively, use the Data
  Download Tool (`https://eddataexpress.ed.gov/download/data-builder/data-download-tool`) with filters
  School Year 2022-2023, Level LEA, Data Group 695, Subgroup Children with disabilities.
- These pages build their file lists in the browser, so this container could not read the ZIP/CSV
  links. **Action:** add `eddataexpress.ed.gov/download/data-library` to `config/sources.yml` (`id: acgr`,
  `expected_year: 2022-23`) and let `fetch/discover.py` run on GitHub Actions. If discover gets an empty
  page, open the page in a browser, copy the 2022-23 LEA ACGR ZIP link into `config/confirmed.yml` by hand,
  and record the file size there.
- The old pattern `www2.ed.gov/about/inits/ed/edfacts/data-files/acgr-lea-sy20XX-YY.csv` has been
  retired. Old files now sit under `https://www.ed.gov/sites/ed/files/about/inits/ed/edfacts/data-files/`
  (seen for an assessment file from 2009-10). That pattern goes only to SY 2020-21, which is too old.

### Columns (UNCONFIRMED; verify on download)
- **ED Data Express long format (expected for 2021-22 onward):** `School Year`, `State`,
  `NCES LEA ID`, `LEA`, `School`, `NCES SCH ID`, `Data Group`, `Data Description`, `Value`,
  `Denominator`, `Numerator`, `Population`, `Subgroup`, `Characteristics`, `Age/Grade`,
  `Academic Subject`, `Outcome`, `Program Type`. The IDEA 618 files already in the repo use the same
  `School Year` / `NCES LEA ID` style.
  - LEAID column: `NCES LEA ID`.
  - Disability subgroup: `Subgroup == "Children with disabilities"`. Keep `Subgroup == "All Students"`
    for comparison.
  - Graduation rate in `Value`. Cohort size might be in `Denominator`, or in a separate DG696 row.
- **Legacy ed.gov format (through SY 2020-21), as a fallback:** `STNAM`, `FIPST`, `LEAID`, `LEANM`,
  `CATEGORY` (`ALL`, `CWD`, `ECD`, `LEP`, …), `COHORT`, `RATE`. Older wide files used `CWD_COHORT_YYYY` /
  `CWD_RATE_YYYY`.

### Suppression and range coding (format CONFIRMED in general, exact cut-points UNCONFIRMED)
- ED reports LEA percentages as **ranges, not exact values**. ED Data Express FAQ: "ED provides a range
  of values rather than an actual, precise value". An `S` marks a value suppressed for small size, data
  quality or missing data.
- The legacy files use `PS` (privacy suppressed, very small cohorts) and two-way blur such as `GE50` /
  `LT50` for small cohorts. Ranges such as `GE90`, `LE10`, `80-84`, `90-94` narrow as the cohort grows.
  The exact cohort-size cut-points could not be read here; the documentation .docx files are blocked.
- **Parser (robust to either scheme):** turn each `Value` into `(low, high, mid, status)`:
  - `^\d+(\.\d+)?$` → exact value.
  - `^(\d+)-(\d+)$` → range.
  - `GE` x → (x, 100). `GT` x → (x, 100).
  - `LE` x → (0, x). `LT` x → (0, x).
  - `PS` or `S` → `hidden`.
  - `.`, empty, `n/a`, `NA` → `not_reported`.
  - Treat a range wider than 10 points as "approximate". Show it as a range, never as a midpoint.

### District figure
- `grad_acgr_cwd = Value` for the CWD row, shown as the range ("85-89%"), with `status = ok_range` when
  it is not exact.
- Gap figure, only when both are exact or narrow: `grad_gap = mid(All) - mid(CWD)`.
- Show the cohort size if available. Cohorts under 10 are already `PS`/`S`.
- Add a methods note: ACGR differs from the IDEA exiting graduation measure already on the site. ACGR
  follows a cohort of first-time 9th graders for four years. IDEA exiting counts students aged 14-21 who
  left school. Expect differences.

### Citation
U.S. Department of Education, EDFacts, FS150/FS151 Adjusted-Cohort Graduation Rate, SY 2022-23, via ED Data
Express (eddataexpress.ed.gov). This is a federal work in the public domain.

---

## 3. EDFacts LEA assessment: participation and proficiency, reading/language arts and math, CWD

Status: **Latest year UNCONFIRMED. Treat 2021-22 as the newest confirmed public LEA file.**

### Year
- The Education Data Center's EDFacts archive, built because ED pages might be taken down, holds the
  assessment proficiency and participation files **through Spring 2022 (SY 2021-22)**. The archive
  says the data are "still available" from `eddataexpress.ed.gov/download`.
- **No public ED release of SY 2022-23 or 2023-24 LEA assessment data was found.** The ED Data Express
  homepage spotlight (latest 12/11/2024) lists 2022-23 graduation, absenteeism, Title I and
  McKinney-Vento data, but no assessment data.
- Urban Institute's Education Data Portal API (`school-districts/edfacts/assessments`, with a
  special-populations subtopic) covers only 2009-2018 and 2020. It is not useful for current data.
- OSEP publishes **no LEA-level** IDEA 618 assessment file. data.ed.gov lists LEA files only for child
  count, educational environments and exiting.
- **Recommendation:** do not add assessments until an ED release of 2022-23 or later appears. A
  2021-22 (spring 2022) figure would be 4-5 years older than the rest of the page. If it is added anyway,
  label it clearly with its year. Add `id: edfacts_assessment` to `sources.yml` with
  `expected_year: 2022-23` so the monthly check flags a release.

### Columns (UNCONFIRMED; verify on download)
- **ED Data Express long format:** same headers as ACGR above.
  - Assessment rows: `Academic Subject` (Mathematics / Reading/Language Arts).
  - `Age/Grade`: use "All Grades" or sum the grades.
  - `Data Group`: DG583 proficiency (FS175 math, FS178 RLA); DG588 / DG589 participation (FS185 / FS188).
    Group codes are from memory; verify them on download.
  - `Subgroup == "Children with disabilities"`.
- **Legacy ed.gov format, SY 2018-19 to 2020-21 (long):**
  - Files: `math-achievement-lea-syYYYY-YY.csv`, `rla-achievement-lea-…`, `math-participation-lea-…`,
    `rla-participation-lea-…`.
  - Columns: `STNAM`, `FIPST`, `LEAID`, `LEANM`, `DATE_CUR`, `SUBJECT`, `GRADE` (`00` = all grades),
    `CATEGORY` (`ALL`, `CWD`, …), `NUMVALID`, `PCTPROF`. Participation files have `NUMPART` / `PCTPART`.
  - Confirmed indirectly: a secondary methods page lists LEAID, grade "00" plus 03-08/HS, num_tested and
    pct_proficient in long format from 2018-19, and range values like "10-14" and "GE50".

### Suppression and range coding
Same scheme as ACGR. `PCTPROF` / `PCTPART` are exact or blurred ranges (`GE50`, `LT50`, `10-14`,
`GE90`, `LE5`, …), and `PS` / `S` mark suppressed values. `NUMVALID` (number tested) is given as an exact
count. Use the same parser as in section 2.

### District figure (if added)
- `prof_math_cwd = PCTPROF` for `CATEGORY == CWD`, `GRADE == 00`, `SUBJECT == MTH`. Do the same for RLA.
  Show it as a range.
- `part_math_cwd = PCTPART`, same filters. The federal participation expectation is 95%.
- Proficiency gap: `mid(ALL) - mid(CWD)`, only when both ranges are 10 points wide or narrower.
- Do not compare proficiency across states. Each state uses its own test and cut scores.

---

## Things not confirmed (do these on the first GitHub Actions run)
1. The exact download URL, size and headers of the 2022-23 LEA ACGR file from the ED Data Express data
   library. The pages render in the browser, and this container cannot reach ed.gov.
2. Whether any 2022-23 or later LEA assessment file has been published.
3. The exact EDFacts cohort-size and number-tested cut-points for range widths, from the
   `acgr-*-public-file-documentation.docx` and `assessments-*-public-file-documentation.docx` files.
   Mirrors exist on storage.googleapis.com/edc-education-exports/edfacts/, but that host is blocked here.
4. The 2023-24 CRDC User's Manual (reserve-code list and privacy method). The 2021-22 manual describes
   perturbation, and `-12` = privacy suppressed. The 2023-24 IDEA course columns contain no `-12`, `-6`
   or `-11` values.
