"""Uses made-up calendars only, so a mistake in one country never fails the tests of the others."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'scripts'))
import check  # noqa: E402

DAY = dt.date


def country(code='AA', status='official', checked='2027-01-02', recheck=None):
    return {'country': code, 'name': 'Somewhere', 'authority': 'x', 'note': '', 'next_year_by': 11,
            'recheck_days': recheck,
            'upkeep': {'basis': 'law', 'machine_source': None, 'late_changes': ['law_change']},
            'watch': [{'when': 'yearly', 'months': [11], 'where': 'https://example.org/next', 'what': 'the list'},
                      {'when': 'always', 'months': [], 'where': 'https://example.org', 'what': 'changes'}],
            'publishers': {'example.org': {'name': 'Somewhere', 'type': 'government'}},
            'issues': [{'kind': 'may_change', 'text': 'a day may move', 'look_again': '2027-06-01'}],
            'not_included': [{'kind': 'regional', 'text': 'local days'}], 'years': {'2027': {
                'status': status, 'checked_on': checked, 'sources': ['https://example.org'],
                'holidays': [{'date': '2027-01-01', 'name': 'New Year'}, {'date': '2027-02-05', 'name': 'Spring'}],
                'working_days': ['2027-02-14']}}}


def down(c, today):
    raise OSError('source is down')


class Format(unittest.TestCase):
    def test_good(self):
        self.assertEqual(check.problems('AA', country()), [])

    def test_broken_data_is_found(self):
        def broken(change):
            c = country()
            change(c['years']['2027'])
            return check.problems('AA', c)
        self.assertTrue(broken(lambda y: y['holidays'].reverse()))
        self.assertTrue(broken(lambda y: y['holidays'][0].update(date='2026-01-01')))
        self.assertTrue(broken(lambda y: y['working_days'].append('2027-12-01')))
        self.assertTrue(broken(lambda y: y['holidays'].append({'date': '2027-02-14', 'name': 'x'})))
        self.assertTrue(broken(lambda y: y.update(sources=[])))
        self.assertTrue(broken(lambda y: y.update(status='maybe')))
        self.assertTrue(check.problems('BB', country('AA')))


class Upkeep(unittest.TestCase):
    """Rule 10: where, what and when to look is part of the data."""

    def test_unclear_entries_are_found(self):
        def broken(change):
            c = country()
            change(c)
            return check.problems('AA', c)
        self.assertTrue(broken(lambda c: c['publishers'].clear()))
        self.assertTrue(broken(lambda c: c['publishers'].update({'other.org': {'name': 'x', 'type': 'news'}})))
        self.assertTrue(broken(lambda c: c.update(watch=[])))
        self.assertTrue(broken(lambda c: c['watch'][0].update(months=[])))
        self.assertTrue(broken(lambda c: c['watch'][0].update(months=[13])))
        self.assertTrue(broken(lambda c: c['watch'][0].update(where='somewhere')))
        self.assertTrue(broken(lambda c: c['issues'][0].update(kind='hmm')))
        self.assertTrue(broken(lambda c: c['upkeep'].update(basis='guess')))
        self.assertTrue(broken(lambda c: c['not_included'][0].update(text=' ')))

    def test_an_issue_is_reported_when_its_day_comes(self):
        self.assertEqual(check.due_issues('AA', country(), DAY(2027, 5, 31)), [])
        self.assertIn('a day may move', check.due_issues('AA', country(), DAY(2027, 6, 1))[0])

    def test_agenda(self):
        self.assertEqual(check.agenda('AA', country(), DAY(2027, 4, 1)), [])
        self.assertIn('/next', check.agenda('AA', country(), DAY(2027, 11, 1))[0])
        self.assertIn('2027-06-01', check.agenda('AA', country(), DAY(2027, 5, 10))[0])

    def test_feeds(self):
        gb = check.parse_gb('{"england-and-wales": {"events": [{"date": "2027-01-01"}]}}')
        hk = check.parse_hk('{"vcalendar": [{"vevent": [{"dtstart": ["20270101", {}]}]}]}')
        self.assertEqual((gb, hk, check.parse_fr('{"2027-01-01": "x"}')), ({'2027-01-01'},) * 3)
        c = country()
        self.assertEqual(len(check.feed_diff(gb, c, DAY(2027, 1, 4))), 1)
        self.assertEqual(check.feed_diff(gb | {'2027-02-05'}, c, DAY(2027, 1, 4)), [])
        self.assertEqual(len(check.feed_diff(set(), c, DAY(2027, 1, 4))), 1)
        self.assertEqual(check.feed_diff(set(), c, DAY(2026, 1, 4)), [])


class Isolation(unittest.TestCase):
    """Rule 1: one calendar stopping must not affect the others."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = pathlib.Path(tmp.name)
        for code in ('AA', 'BB', 'CC', 'DD'):
            self.put(code, json.dumps(country(code)))

    def put(self, code, text):
        (self.dir / f'{code}.json').write_text(text)

    def run_one(self, code, live):
        return check.check_country(code, self.dir, DAY(2027, 1, 4), live)

    def test_one_broken_country_does_not_stop_the_others(self):
        self.put('AA', '{ broken')
        self.put('BB', '{"country": "BB"}')
        got = {c: self.run_one(c, {'CC': down}) for c in ('AA', 'BB', 'CC', 'DD')}
        self.assertIn('could not check', got['AA'][0])
        self.assertTrue(got['BB'])
        self.assertIn('source is down', got['CC'][0])
        self.assertEqual(got['DD'], [])

    def test_a_source_is_read_only_for_its_own_country(self):
        asked = []
        live = {'CC': lambda c, today: asked.append(c['country']) or []}
        self.run_one('AA', live)
        self.assertEqual(asked, [])
        self.run_one('CC', live)
        self.assertEqual(asked, ['CC'])

    def test_a_dead_source_does_not_hide_what_is_already_known(self):
        self.put('CC', json.dumps(country('CC', status='estimated')))
        self.assertEqual(len(self.run_one('CC', {'CC': down})), 2)


class Fresh(unittest.TestCase):
    def test_next_year_is_due_after_the_announcement_month(self):
        self.assertEqual(check.stale('AA', country(), DAY(2027, 11, 30)), [])
        self.assertIn('2028: missing', check.stale('AA', country(), DAY(2027, 12, 1))[0])

    def test_estimate_and_recheck(self):
        self.assertIn('estimate', check.stale('AA', country(status='estimated'), DAY(2027, 1, 4))[0])
        self.assertEqual(check.stale('AA', country(recheck=120), DAY(2027, 4, 1)), [])
        self.assertIn('again', check.stale('AA', country(recheck=120), DAY(2027, 6, 1))[0])
        self.assertIn('never', check.stale('AA', country(checked=None, recheck=120), DAY(2027, 1, 4))[0])

    def test_japan(self):
        csv = 'date,name\n' + '\n'.join(f'2027/{m}/{d},x' for m in range(1, 9) for d in (1, 2))
        live = check.parse_jp(csv)
        c = {'years': {'2027': {'holidays': [{'date': d} for d in live]}}}
        self.assertEqual(check.jp_diff(live, c, DAY(2027, 1, 4)), [])
        self.assertEqual(len(check.jp_diff(live | {'2027-12-30'}, c, DAY(2027, 1, 4))), 1)
        for bad in ('<html>', csv + '\nbroken'):
            with self.assertRaises(ValueError):
                check.parse_jp(bad)


if __name__ == '__main__':
    unittest.main()
