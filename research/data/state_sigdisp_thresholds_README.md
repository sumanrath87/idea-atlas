# State significant-disproportionality methodologies (34 CFR 300.647)

`state_sigdisp_thresholds.csv` records, state by state, the parameters each state
says it uses to identify LEAs with significant disproportionality under the 2016
"Equity in IDEA" rule (81 FR 92376, Dec. 19, 2016; compliance date July 1, 2018,
restored after *COPAA v. DeVos*, 365 F. Supp. 3d 28 (D.D.C. 2019)).

Compiled December 2026 from public state education agency documents found by web
search. Each value is copied from its source. Where the source is silent, the cell
is blank. Nothing is inferred or filled from other states.

## Columns

| column | meaning |
|---|---|
| state | two-letter postal code |
| school_year_effective | the year or cycle that the source says the parameters apply to. Blank when the source gives none. Most sources describe the current method and do not say when it took effect. |
| category | `identification`, `identification_by_disability_category`, `placement`, `discipline`. NY's discipline thresholds differ by removal type, so NY has one row for each type. |
| threshold_risk_ratio | risk ratio (or alternate risk ratio) threshold as stated. "must exceed" is noted where the source says ">" |
| min_cell | minimum cell size (numerator) |
| min_n | minimum n-size (denominator) |
| years_averaged | **number of years of data used**, nearly always "N consecutive" years above the threshold. No source describes averaging risk ratios across years. The column keeps the requested name, but read it as "years required". |
| reasonable_progress | whether the state uses the 300.647(d)(2) reasonable-progress option, with its definition when the source gives one |
| source_url | the document the row was taken from |
| notes | short quotes, document dates and caveats |

## Coverage

There are 102 rows for 24 states.

**Target states with usable sources (13 of 16):** CA (years only), TX, FL (proposed
values only), NY, PA, OH, IL, MI, GA, NC, NJ, WI, MN (partial), MA.

**Other states added:** TN, WV, AZ, KY, MT, WA, KS, OR (partial), ID, AR.

**Target states with no public source found:** MS and VA. VDOE's CCEIS page lists
the divisions it notified but gives no methodology. No MDE (Mississippi) methodology
document came up in search. CA's CDE pages do not publish the threshold, cell size
or n-size. They say only that identification requires three consecutive years and
point to SigDisp@cde.ca.gov.

## Caveats

1. **Values change over time, and most rows describe only the method in force when
   the document was written.** Two examples:
   - Texas used 2.5 (TEA crosswalk, January 2024) and moves to 3.0 in the 2027 RDA
     cycle. Both are recorded.
   - Massachusetts raised its cell size from 6 to 10 starting with the 2026-27
     identifications.

   A panel analysis needs a year-by-year history, and this file is not one.
2. **Florida's values are proposals.** They are the Bureau's recommendations to the
   State Advisory Committee from July 2017. The final Florida document was not
   found. FLDOE's Annual State Applications (FFY 2025/2026) refer to a separate
   Significant Disproportionality Reporting Form that is not posted with them.
3. **Georgia's values are for FY2020.** They come from data-conference slides.
   Reasonable progress was "N/A for FY20".
4. **Michigan's source says two years.** It describes a two-consecutive-year rule
   and a two-year reasonable-progress test. This is recorded as stated, but it is
   unusual and should be checked against MDE's Section V.B form.
5. **The source documents were read through a fetch tool that summarises pages.**
   Thresholds, cell sizes and n-sizes were checked against quoted text, and the Texas
   2027 change was confirmed verbatim. Before publishing, check each value against
   the PDF.
6. **There is a better source than this file.** ED's Annual State Application
   (Section V.B, *Significant Disproportionality Reporting Form*, OMB 1820-0030)
   collects every state's n-size, cell size, 14 thresholds, years of data and
   reasonable-progress standard. It is the authoritative source. States had to submit
   it in FFY 2020 and resubmit only after a change. It is not posted centrally. A
   records request to OSEP, or each state's posted application, would complete and
   verify this table.
7. **Only CDE was searched for California.** A useful next step is the SPP-TAP
   (spptap.org) technical materials or a request to CDE.
