"""Render a portable, offline HTML report using only the standard library."""

from datetime import date
from html import escape
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def percent(n, d):
    return f'{n / d:.2%}' if d else 'N/A'


def cards(*items):
    result = ''
    for label, value in items:
        value = f'{value:,}' if isinstance(value, int) else str(value)
        result += f'<div><small>{escape(label)}</small><strong>{escape(value)}</strong></div>'
    return f'<div class="cards">{result}</div>'


def bars(title, counts):
    total = sum(counts.values())
    rows = ''
    for label, value in counts.items():
        width = 100 * value / total if total else 0
        rows += (f'<tr><th scope="row">{escape(label)}</th>'
                 f'<td class="track"><span style="width:{width:.2f}%"></span></td>'
                 f'<td>{value:,}</td><td>{percent(value, total)}</td></tr>')
    return f'<table><caption>{escape(title)}</caption><tbody>{rows}</tbody></table>'


def trend(counts):
    peak = max(counts.values())
    keys = list(counts)
    chart = rows = ''
    for key, value in counts.items():
        label = date.fromisoformat(key + '-01').strftime('%b %Y')
        chart += f'<i style="height:{value / peak:.2%}" title="{label} · {value:,}"></i>'
        rows += f'<tr><th scope="row">{label}</th><td>{value:,}</td></tr>'
    return (f'<div class="plot" aria-hidden="true">{chart}</div>'
            f'<div class="axis"><span>{keys[0]}</span><span>Peak · {peak:,}</span><span>{keys[-1]}</span></div>'
            f'<details><summary>Monthly counts</summary><table><tbody>{rows}</tbody></table></details>')


def cohort(c, title, note):
    o = c['outcome']
    return f'''
      <h2>{escape(title)}</h2>
      {cards(('Patients', c['patients']), ('Recovered', o.get('Recovered', 0)),
             ('Still admitted', o.get('Still Admitted', 0)), ('Unknown outcome', o.get('Unknown', 0)))}
      <div class="pair">
        <article><h3>Monthly admissions</h3>{trend(c['months'])}<p>{escape(note)}</p></article>
        <article>{bars('Recorded outcome', o)}</article>
        <article>{bars('Age at admission · years', c['age'])}</article>
        <article>{bars('Reported severity', c['severity'])}</article>
      </div>
      <aside><b>Why do the death counts differ?</b> The patient table lists {o.get('Deceased', 0):,}
      deceased outcomes. The separate deaths table contains {c['death_records']:,} matching rows for
      {c['patients_with_record']:,} distinct people. A patient can have several rows or none.
      These fields disagree, so the report keeps both measures separate.</aside>'''


def render(data):
    start, end = (date.fromisoformat(d).strftime('%d %b %Y') for d in data['window'])
    w, h, t = data['workforce'], data['capacity'], data['tests']
    positives = t.get('Positive', 0)
    final = positives + t.get('Negative', 0)
    avg = f"{w['mean_hours']:.2f}" if w['mean_hours'] is not None else 'N/A'
    css = (ROOT / 'style.css').read_text(encoding='utf-8')
    return f'''<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Virulatics · COVID-19 hospital activity</title><style>{css}</style></head>
<body><header><strong>VIRULATICS</strong><span>Team project &nbsp; / &nbsp; COVID-19</span></header>
<main><h1>Hospital activity</h1>
<p class="lead">Explore admissions, staffing and capacity in a training dataset. Figures describe the source records only.</p>
<fieldset><legend>Patient admission dates</legend>
<input id="window" type="radio" name="period" checked><label for="window">{start} – {end}</label>
<input id="all" type="radio" name="period"><label for="all">All admissions</label>
<section class="focus">{cohort(data['overview'], 'Patients in the selected period', 'The first and last months cover only part of each month.')}</section>
<section class="all">{cohort(data['full'], 'All patient records', 'Each bar represents one calendar month. The scale starts at zero.')}</section>
</fieldset>
<h2>Workforce</h2><p>All staff records, independent of admission dates.</p>
{cards(('Staff', w['staff']), ('Infection date recorded', w['dated']), ('Share with a date', percent(w['dated'], w['staff'])), ('Mean hours per week', avg))}
<div class="pair"><article>{bars('Weekly hours worked', w['bands'])}</article>
<article><h3>How to read these numbers</h3><p>The weekly average and distribution use {w['with_hours']:,} staff records with a work schedule.
The infection share uses all {w['staff']:,} staff records. A missing date leaves infection status uncertain.</p></article></div>
<h2>Hospital operations</h2><p>All hospital, test and vaccination records, independent of admission dates.</p>
{cards(('Hospitals', h['hospitals']), ('ICU beds', h['icu_beds']), ('Bed occupancy', percent(h['occupied'], h['beds'])), ('Vaccination records', data['vaccination_records']))}
<div class="pair"><article>{bars('Test results', t)}</article><article>{bars('Test methods', data['test_types'])}</article></div>
<aside><b>Denominators matter.</b> Positive results account for {percent(positives, final)} of {final:,} positive or negative tests.
The occupancy measure uses {h['occupied']:,} occupied beds out of {h['beds']:,} beds at {h['hospitals']-h['excluded']:,} hospitals.
This excludes {h['excluded']:,} hospitals with missing or inconsistent bed counts. The ICU total covers all hospitals with valid ICU counts.</aside>
<footer>Team Virulatics · Aggregate workbook analysis · Educational use only</footer></main></body></html>
'''


if __name__ == '__main__':
    summary = json.loads((ROOT / 'summary.json').read_text(encoding='utf-8'))
    (ROOT / 'dashboard.html').write_text(render(summary), encoding='utf-8')
