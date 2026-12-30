"""Unit checks use invented rows. The included snapshot supports offline integration tests."""

import json
import unittest
from datetime import date, timedelta
from types import SimpleNamespace

from aggregate import ROOT, COLUMNS, WINDOW, aggregate, age_group, hospitals, read_sheet, staff


class TransformTests(unittest.TestCase):
    def test_validation(self):
        for ids in [[('A',), ('A',)], [(None, 'extra')]]:
            sheet = SimpleNamespace(values=iter([('vaccination_id',), *ids]))
            with self.assertRaisesRegex(ValueError, 'primary key'):
                list(read_sheet({'Vaccinations': sheet}, 'Vaccinations'))
        with self.assertRaisesRegex(ValueError, 'headers'):
            list(read_sheet({'Patients': SimpleNamespace(values=iter([('id',)]))}, 'Patients'))

    def test_window_inclusive_and_deaths_do_not_duplicate_patients(self):
        first, last = WINDOW
        rows = {
            'Patients': [('A', first, 17, 'Mild', 'Unknown'), ('B', last, 45, 'Severe', 'Deceased'),
                         ('C', first - timedelta(days=1), 999, 'Critical', 'Private free text')],
            'Deaths': [('D1', 'A'), ('D2', 'A'), ('D3', 'X')],
            'Tests': [('T', 'Positive', 'PCR')], 'Vaccinations': [('V',)],
            'Staff': [('S', date(2020, 4, 2), 42)], 'Hospitals': [('H', 100, 50, 3)],
        }
        book = {k: SimpleNamespace(values=iter([COLUMNS[k], *v])) for k, v in rows.items()}
        data = aggregate(book)
        self.assertEqual(data['overview']['patients'], 2)
        self.assertEqual(data['overview']['death_records'], 2)
        self.assertEqual(data['overview']['patients_with_record'], 1)
        self.assertEqual(data['full']['age']['Unknown / invalid'], 1)
        self.assertNotIn('Private free text', json.dumps(data))

    def test_age_limits(self):
        self.assertEqual([age_group(n) for n in (0, 18, 30, 45, 60, 121, None)],
                         ['0–17', '18–29', '30–44', '45–59', '60+', 'Unknown / invalid', 'Unknown / invalid'])

    def test_occupancy_excludes_both_sides_of_invalid_pairs(self):
        h = hospitals([('A', 10, -1, 2), ('B', 20, 21, 3), ('C', 30, 0, 4), ('D', 5, 5, 1)])
        self.assertEqual((h['excluded'], h['beds'], h['occupied'], h['icu_beds']), (2, 35, 5, 10))

    def test_missing_staff_hours(self):
        self.assertIsNone(staff([('A', None, None)])['mean_hours'])
        self.assertEqual(staff([('A', None, None), ('B', None, 41)])['mean_hours'], 41)
        with self.assertRaises(ValueError):
            staff([('A', None, 169)])

    def test_offline_html_matches_the_snapshot(self):
        from render import percent, render
        data = json.loads((ROOT / 'summary.json').read_text(encoding='utf-8'))
        html = render(data)
        self.assertEqual(html, (ROOT / 'dashboard.html').read_text(encoding='utf-8'))
        self.assertEqual(percent(0, 0), 'N/A')
        for tag in ('<script', '<iframe', 'http://', 'https://', 'PAT_', 'STAFF_'):
            self.assertNotIn(tag, html)

    def test_snapshot_reconciliation(self):
        data = json.loads((ROOT / 'summary.json').read_text(encoding='utf-8'))
        for snapshot in (data['overview'], data['full']):
            for group in ('months', 'severity', 'outcome', 'age'):
                self.assertEqual(sum(snapshot[group].values()), snapshot['patients'])
            self.assertLessEqual(snapshot['patients_with_record'], snapshot['death_records'])
        self.assertEqual(sum(data['tests'].values()), sum(data['test_types'].values()))
        w = data['workforce']
        self.assertEqual(sum(w['bands'].values()), w['with_hours'])
        self.assertLessEqual(w['dated'], w['staff'])


if __name__ == '__main__':
    unittest.main()
