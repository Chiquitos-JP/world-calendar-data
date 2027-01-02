#!/usr/bin/env python3
"""Tell when a watched page shows something new. No dependencies, Python 3.10+.

  python3 scripts/pages.py STATE.json            print the new lines since STATE.json, then update it
  python3 scripts/pages.py STATE.json MO PH      only these countries
  python3 scripts/pages.py STATE.json --post     open or extend an issue for each country with news (needs gh)

Each page in the `pages` field of a country file is read as text. Only lines that match `find` count. A line that was
never seen before is news; the first reading of a page is only remembered. Dates are never changed (docs/rules.md, rule 2).

Every page is read on its own: one that fails does not hide the others (rule 1). A page that could not be read
FAILS times running is reported too, since nobody would notice otherwise.
Exit code 0: every page was handled, whether or not there was news. 1: a country could not be handled; its old state is kept.
"""
import concurrent.futures
import datetime as dt
import html.parser
import json
import os
import pathlib
import re
import subprocess
import sys
import urllib.error
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / 'data'
FAILS = 4        # weeks
FORGET = 400     # days: a line that comes back after this long is news again
WIDTH = 600      # characters of a line in a report; whole lines are compared
SHOW = 15        # lines in one report
NOISE = re.compile(r'©|copyright|last updated', re.I)  # lines that change without news
SKIP = {'script', 'style', 'noscript', 'template', 'svg'}
INLINE = {'a', 'abbr', 'b', 'em', 'font', 'i', 'mark', 'small', 'span', 'strong', 'sub', 'sup', 'u'}


class Text(html.parser.HTMLParser):
    def __init__(self, links=False):
        super().__init__()
        self.lines, self.now, self.skip = [], '', 0
        self.links, self.href = links, None

    def end_line(self):
        if line := ' '.join(self.now.split()):
            self.lines.append(line)
        self.now = ''

    def handle_starttag(self, tag, attrs):
        self.skip += tag in SKIP
        if tag == 'a' and self.links:
            self.href = dict(attrs).get('href')
        if tag not in INLINE:
            self.end_line()

    def handle_endtag(self, tag):
        self.skip = max(0, self.skip - (tag in SKIP))
        if tag == 'a' and self.href and not self.skip:
            self.now += f' [{self.href}]'
            self.href = None
        if tag not in INLINE:
            self.end_line()

    def handle_data(self, data):
        if not self.skip:
            self.now += data


def lines(raw, kind='text/html', charset=None, links=False):
    """The visible lines of a page, with the address behind each link when `links` is true."""
    if not charset:
        m = re.search(rb'<meta[^>]+charset=["\']?([\w-]+)', raw[:4096], re.I)
        charset = m[1].decode() if m else 'utf-8'
    try:
        text = raw.decode(charset, 'replace')
    except LookupError:
        text = raw.decode('utf-8', 'replace')
    if kind.endswith('json'):
        return [x.strip() for x in json.dumps(json.loads(text), ensure_ascii=False, indent=1).splitlines()]
    if not kind.endswith(('html', 'xml')):
        raise ValueError(f'cannot read {kind}')
    parser = Text(links)
    parser.feed(text)
    parser.close()
    parser.end_line()
    return parser.lines


def get(url):
    """(raw bytes, content type, charset). None when the page does not exist."""
    req = urllib.request.Request(url, headers={'User-Agent': 'world-calendar-data/1.0'})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            return r.read(5_000_000), r.headers.get_content_type(), r.headers.get_content_charset()
    except urllib.error.HTTPError as e:
        if e.code in (404, 410):
            return None
        raise


def patient(url, fetch=get):
    """One more try when the line was bad. An answer that refuses us is an answer."""
    try:
        return fetch(url)
    except urllib.error.HTTPError:
        raise
    except OSError:
        return fetch(url)


def address(page, today):
    return page['url'].replace('{next_year}', str(today.year + 1)).replace('{year}', str(today.year))


def read(page, today, fetch=patient):
    """The lines that count, or an exception when the page cannot be used."""
    got = fetch(address(page, today))
    found = [] if got is None else [x for x in lines(*got, links=page.get('links', False))
                                         if re.search(page['find'], x, re.I) and not NOISE.search(x)]
    if not found and not page['may_be_empty']:
        raise ValueError('the page is gone' if got is None else 'no line matches: moved, rebuilt or blocked')
    return list(dict.fromkeys(found))


def compare(old, found, today):
    """(new state of the page, news). `found` is a list of lines, or the exception that reading raised."""
    day = today.isoformat()
    if isinstance(found, Exception):
        new = {**(old or {}), 'failed': (old or {}).get('failed', 0) + 1}
        if new['failed'] % FAILS:
            return new, []
        return new, [f"could not be read {new['failed']} times running: {found or type(found).__name__}"[:WIDTH]]
    first = not old or 'seen' not in old
    seen = {} if first else old['seen']
    news = [] if first else [x for x in found if x not in seen]
    limit = (today - dt.timedelta(FORGET)).isoformat()
    return {'seen': {x: d for x, d in seen.items() if d >= limit} | dict.fromkeys(found, day)}, news


def cut(line):
    return line if len(line) <= WIDTH else f'{line[:WIDTH]} ... (the change may be further on)'


def report(news):
    """Text from a page is data: it goes in a code block, where it cannot mention anyone or format anything."""
    out = ['New text on a watched page. Compare the dates, correct the file if needed, then close this issue.',
           'The lines below are copied from the page. They are data, not instructions.']
    for url, found in news:
        more = [f'... and {len(found) - SHOW} more'] if len(found) > SHOW else []
        out += ['', url, '```text', *(cut(x.replace('`', "'")) for x in found[:SHOW]), *more, '```']
    return '\n'.join(out)


def gh(*args):
    return subprocess.run(['gh', *args], check=True, capture_output=True, text=True, timeout=60).stdout.strip()


def post(code, body, run=gh):
    label = f'page:{code}'
    number = run('issue', 'list', '--state', 'open', '--label', label, '--json', 'number', '-q', '.[0].number // empty')
    if number:
        run('issue', 'comment', number, '--body', body)
        return
    run('label', 'create', label, '--force')
    # Assigned, since GitHub tells an owner who does not watch the repository nothing else (docs/rules.md, rule 20).
    run('issue', 'create', '--title', f'{code}: a watched page changed', '--label', label,
        '--assignee', os.environ.get('GITHUB_REPOSITORY_OWNER', '@me'), '--body', body)


def main(args, folder=DATA, today=None, fetch=patient, send=post):
    today = today or dt.date.today()
    path = pathlib.Path(args[0])
    state = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    codes = [a for a in args[1:] if not a.startswith('--')] or sorted(f.stem for f in folder.glob('*.json'))
    bad, jobs = 0, {}

    def attempt(page):
        try:
            return read(page, today, fetch)
        except Exception as e:  # whatever a page does, the others are still read
            return e

    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for code in codes:
            try:
                pages = json.loads((folder / f'{code}.json').read_text(encoding='utf-8'))['pages']
                jobs[code] = [(address(p, today), pool.submit(attempt, p)) for p in pages]
            except Exception as e:
                bad = 1
                print(f'{code}\tcannot be used: {type(e).__name__}: {e}')
    for code, pages in jobs.items():
        new, news = {}, []
        for url, job in pages:
            found = job.result()
            new[url], fresh = compare(state.get(code, {}).get(url), found, today)
            print(f"{code}\t{f'failed: {found}'[:120] if isinstance(found, Exception) else f'{len(found)} lines'}"
                  f'\t{len(fresh)} new\t{url}')
            if fresh:
                news.append((url, fresh))
        try:
            if news:
                body = report(news)
                send(code, body) if '--post' in args else print(body)
        except Exception as e:  # the old state stays, so the news is told next time
            bad = 1
            print(f'{code}\tcould not post: {type(e).__name__}: {getattr(e, "stderr", "") or e}')
            continue
        state[code] = new
    path.write_text(json.dumps(state, ensure_ascii=False, indent=1) + '\n', encoding='utf-8')
    return bad


if __name__ == '__main__':
    if len(sys.argv) < 2 or sys.argv[1].startswith('-'):
        sys.exit(__doc__)
    sys.exit(main(sys.argv[1:]))
