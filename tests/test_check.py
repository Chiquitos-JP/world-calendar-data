"""Uses made-up calendars only, so a mistake in one country never fails the tests of the others."""
import datetime as dt
import json
import pathlib
import sys
import tempfile
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'scripts'))
import check  # noqa: E402
import draft  # noqa: E402
import rules  # noqa: E402

DAY = dt.date


def country(code='AA', status='official', checked='2027-01-02', recheck=None):
    return {'country': code, 'name': 'Somewhere', 'authority': 'x', 'note': '', 'next_year_by': 11,
            'recheck_days': recheck,
            'upkeep': {'basis': 'law', 'machine_source': None, 'late_changes': ['law_change']},
            'watch': [{'when': 'yearly', 'months': [11], 'where': 'https://example.org/next', 'what': 'the list'},
                      {'when': 'always', 'months': [], 'where': 'https://example.org', 'what': 'changes'}],
            'pages': [{'url': 'https://example.org/next', 'find': 'holiday', 'may_be_empty': False}],
            'publishers': {'example.org': {'name': 'Somewhere', 'type': 'government'}},
            'issues': [{'kind': 'may_change', 'text': 'a day may move', 'look_again': '2027-06-01'}],
            'outlook': {'announced_through': 2027, 'by_rule': 'some', 'waits_for': 'the list'}, 'rules': [],
            'not_included': [{'kind': 'regional', 'text': 'local days'}], 'years': {'2027': {
                'status': status, 'state': 'confirmed' if checked and status != 'estimated' else 'provisional',
                'may_move': [], 'pending': [], 'checked_on': checked, 'sources': ['https://example.org'],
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


class Suspended(unittest.TestCase):
    def test_a_year_without_holidays_needs_a_reason(self):
        c = country()
        c['years']['2027']['holidays'] = []
        self.assertEqual(check.problems('AA', c), ['AA: 2027 has no holidays'])
        c['issues'][0]['kind'] = 'suspended'
        self.assertEqual(check.problems('AA', c), [])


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

    def test_pages_must_be_clear(self):
        def broken(change):
            c = country()
            change(c)
            return check.problems('AA', c)
        self.assertTrue(broken(lambda c: c['pages'][0].update(find='(')))
        self.assertTrue(broken(lambda c: c['pages'][0].update(find='a|')))
        self.assertTrue(broken(lambda c: c['pages'][0].update(url='http://example.org')))
        self.assertTrue(broken(lambda c: c['pages'][0].update(may_be_empty='no')))
        self.assertTrue(broken(lambda c: c['pages'].clear()))
        by_hand = {'kind': 'watch_by_hand', 'text': 'x', 'look_again': None}
        self.assertEqual(broken(lambda c: (c['pages'].clear(), c['issues'].append(by_hand))), [])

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
        both = gb | {'2027-02-05', '2028-01-01'}
        self.assertIn('published', check.feed_diff(both, c, DAY(2027, 1, 4))[0])


class State(unittest.TestCase):
    """Rule 13: confirmed, provisional and partly open years are told apart."""

    def test_state_follows_from_the_year(self):
        def state(**change):
            return check.state({**country()['years']['2027'], **change})
        self.assertEqual(state(), 'confirmed')
        self.assertEqual(state(checked_on=None), 'provisional')
        self.assertEqual(state(status='estimated'), 'provisional')
        self.assertEqual(state(may_move=[{'date': '2027-02-05', 'name': 'Spring'}]), 'provisional')
        self.assertEqual(state(pending=[{'name': 'Feast', 'expected': None}]), 'partial')

    def early(self):
        """A country that waits for a yearly list, with the next year worked out before that list."""
        c = country()
        c['years']['2028'] = {**c['years']['2027'], 'status': 'computed', 'state': 'provisional', 'working_days': [],
                              'holidays': [{'date': '2028-01-01', 'name': 'New Year'}]}
        return c

    def test_a_year_before_the_official_list_is_not_confirmed(self):
        c = self.early()
        self.assertEqual(check.problems('AA', c), [])
        c['years']['2028']['state'] = 'confirmed'
        self.assertTrue(check.problems('AA', c))
        c['outlook']['announced_through'] = 2028
        self.assertEqual(check.problems('AA', c), [])

    def test_a_year_before_the_official_list_is_reported_when_due(self):
        c = self.early()
        self.assertEqual(check.stale('AA', c, DAY(2027, 11, 4)), [])
        self.assertIn('Compare it with', check.stale('AA', c, DAY(2027, 12, 4))[0])
        self.assertIn('waits for', check.outlook('AA', c, DAY(2027, 1, 4))[1])
        live = {h['date'] for h in c['years']['2027']['holidays']}
        self.assertEqual(check.feed_diff(live, c, DAY(2027, 1, 4)), [])
        same = check.feed_diff(live | {'2028-01-01'}, c, DAY(2027, 1, 4))
        self.assertTrue('published, confirm' in same[0] and 'differs' not in same[0])
        # Still open once the year has begun: the reminders go on.
        self.assertIn('2028: worked out before', ' '.join(check.stale('AA', c, DAY(2028, 1, 2))))
        self.assertIn('published, confirm', check.feed_diff({'2028-01-01'}, c, DAY(2028, 1, 2))[0])
        self.assertIn('differs on 2028-02-01', check.feed_diff(live | {'2028-01-01', '2028-02-01'}, c, DAY(2027, 1, 4))[0])

    def test_wrong_entries_are_found(self):
        for change in ({'state': 'provisional'},
                       {'state': 'provisional', 'may_move': [{'date': '2027-02-06', 'name': 'Spring'}]},
                       {'state': 'partial', 'pending': [{'name': 'Spring', 'expected': None}]},
                       {'state': 'partial', 'pending': [{'name': 'Feast', 'expected': '2028-01-01'}]}):
            c = country()
            c['years']['2027'].update(change)
            self.assertTrue(check.problems('AA', c), change)
        c = country()
        c['years']['2027'].update(state='partial', may_move=[{'date': '2027-02-05', 'name': 'Spring'}],
                                  pending=[{'name': 'Feast', 'expected': '2027-03-01'}])
        self.assertEqual(check.problems('AA', c), [])
        self.assertEqual(check.stale('AA', c, DAY(2027, 2, 5)), [])
        self.assertEqual(len(check.stale('AA', c, DAY(2027, 3, 2))), 2)


class Rules(unittest.TestCase):
    def test_easter(self):
        known = {2000: (4, 23), 2008: (3, 23), 2019: (4, 21), 2024: (3, 31), 2026: (4, 5), 2027: (3, 28), 2038: (4, 25)}
        for year, day in known.items():
            self.assertEqual(rules.easter(year), DAY(year, *day))

    def test_orthodox_easter(self):
        known = {2000: (4, 30), 2010: (4, 4), 2016: (5, 1), 2021: (5, 2), 2024: (5, 5), 2025: (4, 20), 2026: (4, 12), 2027: (5, 2)}
        for year, day in known.items():
            self.assertEqual(rules.orthodox_easter(year), DAY(year, *day))
        self.assertEqual(rules.resolve('orthodox-48', 2027), DAY(2027, 3, 15))

    def test_a_year_that_the_law_leaves_out(self):
        rule = {'day': '05-08, except in 2026', 'name': 'A'}
        self.assertEqual(rules.holidays([rule], 2026), [])
        self.assertEqual(rules.holidays([rule], 2027), [{'date': '2027-05-08', 'name': 'A'}])
        with self.assertRaises(ValueError):
            rules.resolve('someday, except in 2026', 2026)

    def test_every_kind_of_rule(self):
        self.assertEqual(rules.resolve('12-25', 2028), DAY(2028, 12, 25))
        self.assertEqual(rules.resolve('easter', 2027), DAY(2027, 3, 28))
        self.assertEqual(rules.resolve('easter+39', 2027), DAY(2027, 5, 6))
        self.assertEqual(rules.resolve('first sat from 06-20', 2026), DAY(2026, 6, 20))
        self.assertEqual(rules.resolve('first sat from 06-20', 2027), DAY(2027, 6, 26))
        odd = 'first mon from 02-01, but 02-01 on fri'
        self.assertEqual(rules.resolve(odd, 2027), DAY(2027, 2, 1))
        self.assertEqual(rules.resolve(odd, 2028), DAY(2028, 2, 7))
        self.assertEqual(rules.resolve(odd, 2030), DAY(2030, 2, 1))
        for bad in ('someday', 'first xyz from 02-01', '13-01', 'easter-2 '):
            with self.assertRaises(ValueError):
                rules.resolve(bad, 2027)

    def test_two_holidays_on_one_day(self):
        got = rules.holidays([{'day': '05-17', 'name': 'A'}, {'day': 'easter+50', 'name': 'B'}], 2027)
        self.assertEqual(got, [{'date': '2027-05-17', 'name': 'A; B'}])

    def by_rule(self):
        c = country(status='computed')
        c['outlook'] = {'announced_through': None, 'by_rule': 'all', 'waits_for': ''}
        c['rules'] = [{'day': '01-01', 'name': 'New Year'}, {'day': '02-05', 'name': 'Spring'}]
        c['years']['2027']['working_days'] = []
        return c

    def test_the_file_must_hold_what_the_rules_give(self):
        c = self.by_rule()
        self.assertEqual(check.problems('AA', c), [])
        c['years']['2027']['holidays'][1]['date'] = '2027-02-06'
        self.assertIn('2027-02-05', check.problems('AA', c)[0])

    def test_a_missing_rule_is_found_but_a_one_off_day_may_be_announced(self):
        c = self.by_rule()
        c['rules'].pop()
        self.assertIn('no rule gives 2027-02-05', check.problems('AA', c)[0])
        c['years']['2027']['status'], c['outlook']['announced_through'] = 'official', 2027
        self.assertEqual(check.problems('AA', c), [])

    def test_a_year_with_a_one_off_day_is_official(self):
        c = self.by_rule()
        for x in (c['rules'][1], c['years']['2027']['holidays'][1]):
            x['name'] = 'Election (one time only)'
        self.assertIn('2027 must be official', check.problems('AA', c)[0])
        c['years']['2027']['status'], c['outlook']['announced_through'] = 'official', 2027
        self.assertEqual(check.problems('AA', c), [])

    def test_outlook_must_be_clear(self):
        for change in ({'by_rule': 'maybe'}, {'waits_for': ''}, {'announced_through': 2026}):
            c = country()
            c['outlook'].update(change)
            self.assertTrue(check.problems('AA', c), change)

    def test_outlook_says_which_years_are_not_out_yet(self):
        got = check.outlook('AA', country(), DAY(2027, 1, 4))
        self.assertIn('2027 confirmed\t2028 not yet\t2029 not yet', got[0])
        self.assertIn('the list (look in month 11)', got[1])
        self.assertIn('2027 provisional', check.outlook('AA', country(checked=None), DAY(2027, 1, 4))[0])

    def test_draft_adds_one_year_and_keeps_the_rest(self):
        text = json.dumps(self.by_rule(), indent=2) + '\n'
        new = draft.add_year(text, 2028)
        self.assertTrue(new.startswith(text[:-len('\n    }\n  }\n}\n')]))
        c = json.loads(new)
        self.assertEqual(check.problems('AA', c), [])
        self.assertEqual([h['date'] for h in c['years']['2028']['holidays']], ['2028-01-01', '2028-02-05'])
        self.assertIsNone(c['years']['2028']['checked_on'])
        for year in (2026, 2027):
            with self.assertRaises(ValueError):
                draft.add_year(text, year)
        with self.assertRaises(ValueError):
            draft.add_year(json.dumps(country(), indent=2) + '\n', 2028)


class Taiwan(unittest.TestCase):
    CSV = '西元日期,星期,是否放假,備註\n' + '\n'.join(
        f"{d:%Y%m%d},x,{2 if d.weekday() > 4 and d != DAY(2027, 2, 14) or d in (DAY(2027, 1, 1), DAY(2027, 2, 5)) else 0},"
        for d in (DAY(2027, 1, 1) + dt.timedelta(n) for n in range(365)))

    def catalogue(self, *items):
        return json.dumps({'result': {'distribution': [
            {'resourceDescription': n, 'resourceDownloadUrl': u} for n, u in items]}})

    def test_newest_file_of_each_year(self):
        base = 'https://www.dgpa.gov.tw/'
        got = check.tw_lists(self.catalogue(('116年a', base + 'old'), ('116年a(更新)', base + 'new'),
                                            ('116年a_Google', base + 'g')))
        self.assertEqual(got, {2027: base + 'new'})
        with self.assertRaises(ValueError):
            check.tw_lists(self.catalogue(('116年a', 'https://example.org/x')))

    def test_compare(self):
        c = country('TW')
        c['upkeep']['machine_source'] = 'list'
        pages = {'list': self.catalogue(('116年a', 'https://www.dgpa.gov.tw/x')).encode(),
                 'https://www.dgpa.gov.tw/x': self.CSV.encode('cp950')}
        self.assertEqual(check.tw_diff(c, DAY(2027, 1, 4), pages.get), [])
        c['years']['2027']['working_days'] = []
        self.assertIn('2027-02-14', check.tw_diff(c, DAY(2027, 1, 4), pages.get)[0])
        for bad in (b'<html>', b'a,b,c,d', self.CSV[:900].encode()):
            with self.assertRaises(ValueError):
                check.parse_tw(bad)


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

    def test_a_year_on_press_alone_is_not_confirmed(self):
        c = country()
        self.assertFalse(check.unfounded(c, '2027'))
        c['publishers']['example.org']['type'] = 'news'
        self.assertTrue(check.unfounded(c, '2027'))
        self.assertTrue(any('state must be provisional' in p for p in check.problems('AA', c)))

    def test_a_year_too_far_ahead_is_reported(self):
        self.assertEqual([x for x in check.stale('AA', country(), DAY(2025, 1, 4)) if 'too far' in x], [])
        self.assertIn('too far ahead', check.stale('AA', country(), DAY(2024, 12, 31))[0])

    def test_a_country_without_a_yearly_list_is_asked_about_day_by_day(self):
        c = country(status='computed', recheck=60)
        c['next_year_by'], c['outlook']['announced_through'] = None, 2026
        y = c['years']['2027']
        y['may_move'] = [dict(y['holidays'][1])]
        y['pending'] = [{'name': 'Moon day', 'expected': '2027-03-01'}]
        self.assertEqual(check.stale('AA', c, DAY(2027, 2, 5)), [])
        self.assertIn('confirm whether they moved: Spring', check.stale('AA', c, DAY(2027, 2, 6))[0])
        self.assertIn('without a date: Moon day', check.stale('AA', c, DAY(2027, 3, 2))[1])
        self.assertIn('check again', check.stale('AA', c, DAY(2027, 3, 4))[0])
        c['recheck_days'] = None
        self.assertIn('nothing says when to look', ' '.join(check.problems('AA', c)))

    def test_estimate_and_recheck(self):
        self.assertIn('estimate', check.stale('AA', country(status='estimated'), DAY(2027, 1, 4))[0])
        self.assertEqual(check.stale('AA', country(recheck=120), DAY(2027, 4, 1)), [])
        self.assertIn('again', check.stale('AA', country(recheck=120), DAY(2027, 6, 1))[0])
        self.assertIn('never', check.stale('AA', country(checked=None, recheck=120), DAY(2027, 1, 4))[0])
        self.assertIn('never', check.stale('AA', country(checked=None), DAY(2027, 1, 4))[0])

    def test_japan(self):
        csv = 'date,name\n' + '\n'.join(f'2027/{m}/{d},x' for m in range(1, 9) for d in (1, 2))
        live = check.parse_jp(csv)
        c = country()
        c['years']['2027']['holidays'] = [{'date': d, 'name': 'x'} for d in live]
        self.assertEqual(check.feed_diff(live, c, DAY(2027, 1, 4)), [])
        self.assertEqual(len(check.feed_diff(live | {'2027-12-30'}, c, DAY(2027, 1, 4))), 1)
        for bad in ('<html>', csv + '\nbroken'):
            with self.assertRaises(ValueError):
                check.parse_jp(bad)


if __name__ == '__main__':
    unittest.main()
