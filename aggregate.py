"""Build aggregate-only data for the Virulatics report."""

import argparse
import json
from collections import Counter
from datetime import date, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WINDOW = (date(2021, 6, 8), date(2023, 1, 13))
COLUMNS = {
    'Patients': ('patient_id', 'admission_date', 'age', 'severity', 'outcome'),
    'Deaths': ('death_id', 'patient_id'),
    'Staff': ('staff_id', 'infected_date', 'hours_worked_weekly'),
    'Hospitals': ('hospital_id', 'total_beds', 'occupied_beds', 'icu_beds'),
    'Tests': ('test_id', 'result', 'test_type'),
    'Vaccinations': ('vaccination_id',),
}


def read_sheet(book, name):
    rows = book[name].values
    headers = next(rows, ())
    fields = COLUMNS[name]
    if any(headers.count(f) != 1 for f in fields):
        raise ValueError(f'{name} has missing or ambiguous headers. Expected {fields}.')
    indices = [headers.index(f) for f in fields]
    seen = set()
    for row_number, row in enumerate(rows, 2):
        if not any(v is not None for v in row):
            continue
        values = tuple(row[i] for i in indices)
        if not values[0] or values[0] in seen:
            raise ValueError(f'{name} has an empty or duplicate primary key at row {row_number}.')
        seen.add(values[0])
        yield values
    if not seen:
        raise ValueError(f'{name} contains no records.')


def day(value):
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    raise ValueError('Expected an Excel date in a date column.')


def age_group(age):
    if type(age) not in (int, float) or not 0 <= age <= 120:
        return 'Unknown / invalid'
    for maximum, label in [(18, '0–17'), (30, '18–29'), (45, '30–44'), (60, '45–59')]:
        if age < maximum:
            return label
    return '60+'


def counts(values, labels):
    # Never export unexpected text, even if a source cell contains personal data.
    dist = Counter(v if v in labels else 'Unknown' for v in values)
    return {k: dist[k] for k in (*labels, 'Unknown') if dist[k]}


def patients(rows, death_counts):
    if not rows:
        raise ValueError('No admissions fall within the requested dates.')
    ages = Counter(age_group(r[2]) for r in rows)
    months = Counter(day(r[1]).strftime('%Y-%m') for r in rows)
    return {
        'patients': len(rows),
        'months': dict(sorted(months.items())),
        'age': {label: ages[label] for label in ('0–17', '18–29', '30–44', '45–59', '60+', 'Unknown / invalid')},
        'severity': counts((r[3] for r in rows), ('Asymptomatic', 'Mild', 'Moderate', 'Severe', 'Critical')),
        'outcome': counts((r[4] for r in rows), ('Recovered', 'Deceased', 'Still Admitted', 'Transferred')),
        'death_records': sum(death_counts[r[0]] for r in rows),
        'patients_with_record': sum(r[0] in death_counts for r in rows),
    }


def staff(rows):
    groups = [(40, 'Under 40 h'), (50, '40–49 h'), (60, '50–59 h'), (70, '60–69 h'), (169, '70+ h')]
    bands = {label: 0 for _, label in groups}
    dated = 0
    hours = []
    for _, infected, h in rows:
        if h is not None:
            if type(h) not in (int, float) or not 0 <= h <= 168:
                raise ValueError('Weekly working hours must be between 0 and 168.')
            hours.append(h)
            bands[next(label for edge, label in groups if h < edge)] += 1
        if infected is not None:
            day(infected)
            dated += 1
    return {
        'staff': len(rows), 'dated': dated,
        'mean_hours': round(sum(hours) / len(hours), 2) if hours else None,
        'with_hours': len(hours),
        'bands': bands,
    }


def hospitals(rows):
    valid = [(beds, used) for _, beds, used, _ in rows
             if beds is not None and used is not None and beds > 0 and 0 <= used <= beds]
    return {
        'hospitals': len(rows), 'excluded': len(rows) - len(valid),
        'beds': sum(beds for beds, _ in valid), 'occupied': sum(used for _, used in valid),
        'icu_beds': sum(icu for _, _, _, icu in rows if icu is not None and icu >= 0),
    }


def aggregate(book):
    admissions = list(read_sheet(book, 'Patients'))
    filtered = [r for r in admissions if WINDOW[0] <= day(r[1]) <= WINDOW[1]]
    deaths = list(read_sheet(book, 'Deaths'))
    death_counts = Counter(r[1] for r in deaths)
    tests = list(read_sheet(book, 'Tests'))
    return {
        'window': [str(d) for d in WINDOW],
        'overview': patients(filtered, death_counts),
        'full': patients(admissions, death_counts),
        'death_rows': len(deaths),
        'workforce': staff(list(read_sheet(book, 'Staff'))),
        'capacity': hospitals(list(read_sheet(book, 'Hospitals'))),
        'tests': counts((row[1] for row in tests), ('Positive', 'Negative', 'Pending', 'Inconclusive')),
        'test_types': counts((row[2] for row in tests), ('PCR', 'Rapid Antigen', 'Antibody', 'LAMP', 'CRISPR')),
        'vaccination_records': sum(1 for _ in read_sheet(book, 'Vaccinations')),
    }


def main():
    from openpyxl import load_workbook
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('workbook', type=Path, help='Local copy of COVID19_Fully_Cleaned.xlsx')
    parser.add_argument('--out', type=Path, default=ROOT / 'summary.json')
    args = parser.parse_args()
    if args.out.suffix.lower() != '.json':
        parser.error('Use a .json filename for the aggregate export.')
    book = load_workbook(args.workbook, read_only=True, data_only=True)
    try:
        data = aggregate(book)
    finally:
        book.close()
    args.out.write_text(json.dumps(data, indent=2, ensure_ascii=False) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
