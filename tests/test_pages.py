"""Tests for scripts/pages.py. Made-up pages only."""
import contextlib
import datetime as dt
import io
import json
import pathlib
import sys
import tempfile
import unittest
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / 'scripts'))
import pages  # noqa: E402

DAY = dt.date(2027, 1, 4)
WEEK = dt.timedelta(7)


def page(url='https://example.org/a', find='holiday', may_be_empty=False):
    return {'url': url, 'find': find, 'may_be_empty': may_be_empty}


def html(*lines):
    return ''.join(f'<p>{x}</p>' for x in lines).encode(), 'text/html', 'utf-8'


class Read(unittest.TestCase):
    def test_visible_lines(self):
        raw = b'<script>holiday = 1</script><td>May <b>1</b></td><td>a\n  holiday<br>next</td>'
        self.assertEqual(pages.lines(raw), ['May 1', 'a holiday', 'next'])

    def test_notices_with_the_same_title_differ_by_their_address(self):
        raw = b'<h3><a href="/n-1"><span>Public Holiday</span></a></h3><h3><a href="/n-2">Public Holiday</a></h3>'
        self.assertEqual(pages.lines(raw), ['Public Holiday', 'Public Holiday'])
        self.assertEqual(pages.lines(raw, links=True), ['Public Holiday [/n-1]', 'Public Holiday [/n-2]'])
        self.assertEqual(pages.read({**page(find='Public'), 'links': True}, DAY, lambda url: (raw, 'text/html', 'utf-8')),
                         ['Public Holiday [/n-1]', 'Public Holiday [/n-2]'])

    def test_charset_comes_from_the_page(self):
        self.assertEqual(pages.lines('<meta charset="iso-8859-1"><p>é</p>'.encode('latin-1')), ['é'])
        self.assertEqual(pages.lines(b'<meta charset="no-such"><p>e</p>'), ['e'])

    def test_json_and_unreadable_kinds(self):
        self.assertIn('"id": "DU/1"', pages.lines(b'{"id": "DU/1"}', 'application/json'))
        with self.assertRaises(ValueError):
            pages.lines(b'%PDF', 'application/pdf')

    def test_only_matching_lines_count(self):
        got = html('A Holiday', 'news', 'A Holiday', 'Holiday shop © 2027')
        self.assertEqual(pages.read(page(), DAY, lambda url: got), ['A Holiday'])

    def test_an_empty_page_is_an_error_unless_it_may_be_empty(self):
        for got in (html('please log in'), None):
            with self.assertRaises(ValueError):
                pages.read(page(), DAY, lambda url: got)
            self.assertEqual(pages.read(page(may_be_empty=True), DAY, lambda url: got), [])

    def test_a_bad_line_gets_one_more_try_but_a_refusal_does_not(self):
        for error, tries in ((TimeoutError(), 2), (urllib.error.HTTPError('u', 403, 'no', {}, None), 1)):
            calls = []

            def fetch(url):
                calls.append(url)
                raise error
            with self.assertRaises(OSError):
                pages.patient('u', fetch)
            self.assertEqual(len(calls), tries)

    def test_the_year_in_an_address(self):
        self.assertEqual(pages.address(page('https://e.org/{year}/{next_year}'), DAY), 'https://e.org/2027/2028')


class Compare(unittest.TestCase):
    def test_first_reading_is_only_remembered(self):
        new, news = pages.compare(None, ['a'], DAY)
        self.assertEqual((new, news), ({'seen': {'a': '2027-01-04'}}, []))
        self.assertEqual(pages.compare(new, ['b', 'a'], DAY + WEEK)[1], ['b'])

    def test_a_page_that_was_empty_has_news_when_it_appears(self):
        new, _ = pages.compare(None, [], DAY)
        self.assertEqual(pages.compare(new, ['a'], DAY)[1], ['a'])

    def test_a_line_that_comes_back_is_not_news_until_it_is_forgotten(self):
        new, _ = pages.compare(None, ['a'], DAY)
        new, _ = pages.compare(new, ['b'], DAY + WEEK)
        self.assertEqual(pages.compare(new, ['a'], DAY + 2 * WEEK)[1], [])
        new, _ = pages.compare(new, ['b'], DAY + dt.timedelta(pages.FORGET + 1))
        self.assertEqual(pages.compare(new, ['a'], DAY + dt.timedelta(pages.FORGET + 8))[1], ['a'])

    def test_failures_keep_what_was_seen_and_are_reported_in_the_end(self):
        new, _ = pages.compare(None, ['a'], DAY)
        told = []
        for _ in range(pages.FAILS * 2):
            new, news = pages.compare(new, OSError('down'), DAY)
            told.append(bool(news))
        self.assertEqual(told, ([False] * (pages.FAILS - 1) + [True]) * 2)
        new, news = pages.compare(new, ['a', 'b'], DAY)
        self.assertEqual((news, 'failed' in new), (['b'], False))

    def test_a_page_that_never_worked_is_reported_and_then_remembered(self):
        new = None
        for _ in range(pages.FAILS):
            new, news = pages.compare(new, OSError('down'), DAY)
        self.assertTrue(news)
        self.assertEqual(pages.compare(new, ['a'], DAY)[1], [])


class Post(unittest.TestCase):
    def test_text_from_a_page_stays_in_its_block(self):
        body = pages.report([('https://example.org', ['``` @someone'] + [str(i) for i in range(20)])])
        self.assertEqual(body.count('```'), 2)
        self.assertIn("''' @someone", body)
        self.assertIn(f'... and {21 - pages.SHOW} more', body)

    def test_a_change_at_the_end_of_a_long_line_is_news(self):
        long = 'holiday ' * pages.WIDTH
        first, second = (pages.read(page(), DAY, lambda url: html(long + end)) for end in ('May 1', 'May 2'))
        news = pages.compare(pages.compare(None, first, DAY)[0], second, DAY)[1]
        self.assertEqual(news, [long + 'May 2'])
        self.assertIn('further on', pages.report([('https://example.org', news)]))

    def test_an_open_issue_is_extended(self):
        for number, expected in (('7', ['list', 'comment']), ('', ['list', 'create', 'create'])):
            calls = []
            pages.post('AA', 'x', lambda *a: calls.append(a[1]) or number)
            self.assertEqual(calls, expected)

    def test_a_new_issue_is_assigned(self):
        calls = []
        pages.post('AA', 'x', lambda *a: calls.append(a) or '')
        self.assertIn('--assignee', calls[-1])


class Main(unittest.TestCase):
    def run_main(self, site, *args, send=None):
        out = io.StringIO()
        sent = []
        with contextlib.redirect_stdout(out):
            code = pages.main([str(self.state), *args], self.folder, DAY, lambda url: site[url],
                              send or (lambda c, body: sent.append(c)))
        return code, sent, out.getvalue()

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = pathlib.Path(tmp.name) / 'data'
        self.folder.mkdir()
        self.state = pathlib.Path(tmp.name) / 'state.json'
        for code in ('AA', 'BB'):
            data = {'pages': [page(f'https://example.org/{code}')]}
            (self.folder / f'{code}.json').write_text(json.dumps(data), encoding='utf-8')
        self.site = {'https://example.org/AA': html('old holiday'), 'https://example.org/BB': html('old holiday')}

    def test_news_is_posted_once(self):
        self.assertEqual(self.run_main(self.site, '--post')[:2], (0, []))
        self.site['https://example.org/AA'] = html('new holiday')
        self.assertEqual(self.run_main(self.site, '--post')[:2], (0, ['AA']))
        self.assertEqual(self.run_main(self.site, '--post')[:2], (0, []))

    def test_news_that_could_not_be_posted_is_told_again(self):
        self.run_main(self.site)
        self.site = dict.fromkeys(self.site, html('new holiday'))

        def broken(code, body):
            if code == 'AA':
                raise OSError('no network')
        self.assertEqual(self.run_main(self.site, '--post', send=broken)[0], 1)
        self.assertEqual(self.run_main(self.site, '--post')[:2], (0, ['AA']))

    def test_a_broken_file_or_page_does_not_stop_the_others(self):
        self.run_main(self.site)
        (self.folder / 'AA.json').write_text('{', encoding='utf-8')
        self.site['https://example.org/BB'] = html('new holiday')
        self.assertEqual(self.run_main(self.site, '--post')[:2], (1, ['BB']))
        self.assertIn('AA', json.loads(self.state.read_text(encoding='utf-8')))

    def test_one_country_keeps_the_state_of_the_rest(self):
        self.run_main(self.site)
        self.run_main(self.site, 'AA')
        self.assertEqual(set(json.loads(self.state.read_text(encoding='utf-8'))), {'AA', 'BB'})


if __name__ == '__main__':
    unittest.main()
