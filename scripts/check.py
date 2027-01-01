#!/usr/bin/env python3
"""Check the calendars. No dependencies, Python 3.10+.

  python3 scripts/check.py             format and consistency of every country (offline)
  python3 scripts/check.py JP CN       only these countries
  python3 scripts/check.py --fresh     also report years that are missing, estimated or due for a re-check

Every country is checked on its own. A broken file or an unreachable source is reported for that
country, and the others are still checked (docs/rules.md, rule 1).

One finding per line, "CODE<tab>text". Exit code 0: nothing found, 1: something found.
"""
import datetime as dt
import json
import pathlib
import re
import sys
import time
import urllib.request

DATA = pathlib.Path(__file__).resolve().parent.parent / 'data'
JP_URL = 'https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv'
STATUS = {'official', 'computed', 'estimated'}
KEYS = {'country', 'name', 'authority', 'note', 'next_year_by', 'recheck_days', 'years'}
YEAR_KEYS = {'status', 'checked_on', 'sources', 'holidays', 'working_days'}


def read(code, folder=DATA):
    return json.loads((folder / f'{code}.json').read_text(encoding='utf-8'))


def problems(code, c):
    out = []
    bad = lambda text: out.append(f'{code}: {text}')
    if c.keys() != KEYS:
        bad(f'keys differ: {sorted(c.keys() ^ KEYS)}')
        return out
    if c['country'] != code or not re.fullmatch('[A-Z]{2}', code):
        bad('country must match the file name')
    for year, y in c['years'].items():
        if y.keys() != YEAR_KEYS:
            bad(f'{year} keys differ: {sorted(y.keys() ^ YEAR_KEYS)}')
            continue
        if y['status'] not in STATUS:
            bad(f"{year} unknown status {y['status']}")
        if y['checked_on']:
            dt.date.fromisoformat(y['checked_on'])
            if not y['sources']:
                bad(f'{year} has checked_on but no source')
        days = [h['date'] for h in y['holidays']]
        if not days:
            bad(f'{year} has no holidays')
        for label, dates in (('holidays', days), ('working_days', y['working_days'])):
            if dates != sorted(set(dates)):
                bad(f'{year} {label} must be sorted without duplicates')
            for d in dates:
                if dt.date.fromisoformat(d).year != int(year):
                    bad(f'{year} {label} has {d}')
        if any(not h['name'].strip() for h in y['holidays']):
            bad(f'{year} has an empty name')
        if set(days) & set(y['working_days']):
            bad(f'{year} has a day that is both off and working')
        if any(dt.date.fromisoformat(d).weekday() < 5 for d in y['working_days']):
            bad(f'{year} working_days must be weekend days')
    return out


def stale(code, c, today):
    """Years that need a person to look at the announcement."""
    due = [today.year]
    if c['next_year_by'] and today.month > c['next_year_by']:
        due.append(today.year + 1)
    out = []
    for year in due:
        y = c['years'].get(str(year))
        where = f"{code} {year}: "
        if y is None:
            out.append(where + f"missing. See {c['authority']}")
        elif y['status'] == 'estimated':
            out.append(where + f"still an estimate. See {c['authority']}")
        elif c['recheck_days'] and (
                not y['checked_on']
                or (today - dt.date.fromisoformat(y['checked_on'])).days > c['recheck_days']):
            out.append(where + f"check again, days may have been added (last: {y['checked_on'] or 'never'})")
    return out


def parse_jp(text):
    """Cabinet Office CSV -> set of ISO dates. Any unreadable line is an error, not a removed holiday."""
    got = set()
    for n, line in enumerate(text.splitlines()):
        line = line.strip()
        if not line or (n == 0 and not line[0].isdigit()):
            continue
        m = re.match(r'(\d{4})/(\d{1,2})/(\d{1,2}),.+$', line)
        if not m:
            raise ValueError(f'line {n + 1} of the Japanese CSV is unreadable')
        got.add(dt.date(*map(int, m.groups())).isoformat())
    if len(got) < 15:
        raise ValueError('the Japanese CSV is too short')
    return got


def jp_diff(live, c, today):
    out = []
    for year, y in c['years'].items():
        if int(year) < today.year:
            continue
        diff = {d for d in live if d.startswith(year)} ^ {h['date'] for h in y['holidays']}
        if diff:
            out.append(f'JP {year}: differs from the Cabinet Office on {", ".join(sorted(diff))}')
    return out


def read_jp():
    for attempt in range(3):
        try:
            req = urllib.request.Request(JP_URL, headers={'User-Agent': 'world-calendar-data/1.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return parse_jp(r.read().decode('cp932'))
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5)


# Countries with a source a machine can compare with. Each reader is called only for its own country.
LIVE = {'JP': lambda c, today: jp_diff(read_jp(), c, today)}


def check_country(code, folder=DATA, today=None, live=LIVE):
    """All findings of one country. Never raises: one broken country must not stop the others."""
    found = []
    try:
        c = read(code, folder)
        found = problems(code, c)
        if found or today is None:
            return found
        found = stale(code, c, today)
        if code in live:
            found += live[code](c, today)
    except Exception as e:  # noqa: BLE001  "could not check" is a finding, not a pass
        found = found + [f'{code}: could not check ({type(e).__name__}: {e})']
    return found


def main(args):
    today = dt.date.today() if '--fresh' in args else None
    codes = [a for a in args if not a.startswith('--')] or sorted(p.stem for p in DATA.glob('*.json'))
    if not codes:
        print('no data')
        return 1
    found = {code: check_country(code, today=today) for code in codes}
    for code, lines in found.items():
        for line in lines:
            print(f'{code}\t{" ".join(line.split())}')
    return 1 if any(found.values()) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
