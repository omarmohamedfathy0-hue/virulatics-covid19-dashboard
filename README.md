# Virulatics | COVID-19 hospital activity

Team Virulatics built a Power BI report on hospital admissions, staff, testing and capacity. This repository pairs the original report previews with a portable dashboard and a Python pipeline that checks the underlying training data.

**[Download dashboard.html](dashboard.html)** and open the file in a browser. Switch between the original admission window and the full dataset, then expand **Monthly counts** to inspect exact values. The report works offline without Power BI, libraries or a local server.

![Original Power BI executive overview, filtered to the selected admission dates](previews/overview.jpg)

[Patient analysis](previews/patients.jpg) · [Staff and infection analysis](previews/staff.jpg) · [Aggregate data](summary.json)

## Why the counts differ

The original overview shows 787 deaths. In the same window, the patient outcomes chart shows 28.84% deceased. Those figures refer to different fields, and the source tables disagree.

| Measure | 8 June 2021 through 13 January 2023 | All admissions |
| --- | ---: | ---: |
| Patients | 5,115 | 11,950 |
| Patients marked recovered | 1,415 | 3,297 |
| Patients marked deceased | 1,475 | 3,486 |
| Matching rows in the deaths table | 861 | 2,000 |
| Distinct patients with a matching death record | 787 | 1,833 |

The date filter applies to admission dates, including both endpoints. The pipeline counts death records by patient ID before matching them to admissions. This preserves one admission per patient in the supplied workbook. The report displays both counts and leaves the discrepancy visible. It makes no clinical inference from the training data.

## How the report handles data quality

- **Age** — Out-of-range ages, including 999, go into an unknown group. The full sample contains 65 such records. No age group loses records silently.
- **Capacity** — Of 500 hospitals, 137 have missing or inconsistent bed counts. The occupancy calculation uses 186,450 occupied beds out of 357,502 beds across 363 eligible hospitals. ICU capacity uses a separate count across all hospitals.
- **Staff** — 700 of 1,500 staff records include an infection date. The weekly average uses 1,497 rows with reported hours. Missing infection dates leave status uncertain.
- **Testing** — Of 10,000 tests, 5,738 have a positive or negative result. The report uses those 5,738 tests as the denominator for positivity and displays pending, inconclusive and unknown results separately.

Workforce and operations figures cover their entire source tables. The admission selector affects only the patient section. The Power BI images document the original views. The offline dashboard recalculates metrics from the workbook using the rules above, so some values differ.

## Reproduce the report

From this directory, use Python 3.10 or later. Rendering and tests use the standard library and the included aggregate snapshot.

~~~sh
python render.py
python -m unittest -v
~~~

To refresh the snapshot with an authorized copy of the cleaned workbook, install the Excel reader and run the following commands.

~~~sh
python -m pip install -r requirements.txt
python aggregate.py /path/to/COVID19_Fully_Cleaned.xlsx
python render.py
python -m unittest -v
~~~

The importer reads Patients, Deaths, Staff, Hospitals, Tests and Vaccinations. The COLUMNS mapping in [aggregate.py](aggregate.py) specifies the required headers. It rejects blank or duplicate primary keys and ambiguous headers. Unexpected category labels map to Unknown. The tests use invented example records and reconcile the included snapshot.

## Data handling

The Excel workbooks contain person-level fields, and the Power BI files include embedded data models. Both stay outside this repository. The shared report uses fixed categories and aggregate counts only. Review any replacement dataset and its output for sensitive small groups before sharing a refreshed report.
