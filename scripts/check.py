#!/usr/bin/env python3
"""Check the calendars. No dependencies, Python 3.10+.

  python3 scripts/check.py             format and consistency of every country (offline)
  python3 scripts/check.py JP CN       only these countries
  python3 scripts/check.py --fresh     also report years that are missing, estimated or due for a re-check,
                                       open issues whose day has come, and differences from machine-readable sources
  python3 scripts/check.py --outlook   how many years ahead each country can be known
  python3 scripts/check.py --agenda    where to look this month, for what (always exits 0)

Every country is checked on its own. A broken file or an unreachable source is reported for that
country, and the others are still checked (docs/rules.md, rule 1).

One finding per line, "CODE<tab>text". Exit code 0: nothing found, 1: something found.
"""
import csv
import datetime as dt
import json
import pathlib
import re
import sys
import time
import urllib.request
from urllib.parse import quote, urlsplit

import rules

DATA = pathlib.Path(__file__).resolve().parent.parent / 'data'
JP_URL = 'https://www8.cao.go.jp/chosei/shukujitsu/syukujitsu.csv'
STATUS = {'official', 'computed', 'estimated'}
KEYS = {'country', 'name', 'authority', 'note', 'next_year_by', 'recheck_days', 'years',
        'upkeep', 'watch', 'pages', 'publishers', 'issues', 'not_included', 'outlook', 'rules'}
# What the words mean: docs/updating.md
BASIS = {'yearly_list', 'law', 'proclamation'}
BY_RULE = {'all', 'most', 'some'}
LATE = {'islamic_dates', 'declared_days', 'law_change', 'working_day_swaps'}
WHEN = {'yearly', 'before_event', 'always'}
PUBLISHER = {'government', 'law', 'law_copy', 'public_body', 'news', 'other'}
ISSUE = {'weak_source', 'source_not_opened', 'missing_day', 'may_change', 'no_shared_date', 'no_yearly_list',
         'address_changes', 'watch_by_hand', 'suspended'}
LEFT_OUT = {'regional', 'half_day', 'public_employees', 'optional', 'collective_leave', 'weekend_only', 'observed',
            'sector'}
YEARS_AHEAD = 2  # the files hold the years that the next two years fall in (docs/rules.md, rule 12)
# state: confirmed, provisional or partial, see state()
YEAR_KEYS = {'state', 'may_move', 'pending', 'status', 'checked_on', 'sources', 'holidays', 'working_days'}


def read(code, folder=DATA):
    return json.loads((folder / f'{code}.json').read_text(encoding='utf-8'))


def upkeep_problems(c):
    """The fields that tell a person or a program how to keep the country up to date."""
    out = []
    shape = lambda item, keys, label: item.keys() == keys or out.append(f'{label} keys differ: {sorted(item)}')
    u = c['upkeep']
    if shape(u, {'basis', 'machine_source', 'late_changes'}, 'upkeep') is True:
        if u['basis'] not in BASIS or set(u['late_changes']) - LATE:
            out.append('upkeep has an unknown word')
    if not c['watch']:
        out.append('watch is empty: say where to look')
    for w in c['watch']:
        if shape(w, {'when', 'months', 'where', 'what'}, 'watch') is True:
            if w['when'] not in WHEN or not w['where'].startswith('https://') or not w['what'].strip():
                out.append(f"watch is unclear: {w['what']}")
            if any(m not in range(1, 13) for m in w['months']) or (w['when'] == 'always') == bool(w['months']):
                out.append(f"watch months are wrong: {w['what']}")
    for p in c['pages']:
        if shape(p, {'url', 'find', 'may_be_empty'} | ({'links'} & set(p)), 'pages') is True:
            try:
                unclear = not p['find'] or re.search(p['find'], '') or not p['url'].startswith('https://')
            except re.error:
                unclear = True
            if unclear or type(p['may_be_empty']) is not bool or p.get('links', True) is not True:
                out.append(f"page is unclear: {p['url']}")
    if not c['pages'] and not u.get('machine_source') and all(i.get('kind') != 'watch_by_hand' for i in c['issues']):
        out.append('no page is read by machine: add one to pages, or say why in an issue (watch_by_hand)')
    used = {urlsplit(s).netloc for y in c['years'].values() for s in y.get('sources', [])}
    if used != c['publishers'].keys():
        out.append(f"publishers must name every source and no other: {sorted(used ^ c['publishers'].keys())}")
    for host, p in c['publishers'].items():
        if p.keys() != {'name', 'type'} or p['type'] not in PUBLISHER or not p['name'].strip():
            out.append(f'publisher {host} is unclear')
    for i in c['issues']:
        if shape(i, {'kind', 'text', 'look_again'}, 'issues') is True:
            if i['kind'] not in ISSUE or not i['text'].strip():
                out.append(f"issue is unclear: {i['text']}")
            if i['look_again']:
                dt.date.fromisoformat(i['look_again'])
    for n in c['not_included']:
        if shape(n, {'kind', 'text'}, 'not_included') is True and (n['kind'] not in LEFT_OUT or not n['text'].strip()):
            out.append(f"not_included is unclear: {n['text']}")
    return out


def rule_problems(c):
    """How far ahead a country can be known, and whether its rules give the dates in the file."""
    out = []
    o = c['outlook']
    if o.keys() != {'announced_through', 'by_rule', 'waits_for'} or o['by_rule'] not in BY_RULE:
        return ['outlook is unclear']
    if (o['by_rule'] != 'all') != bool(o['waits_for'].strip()):
        out.append('outlook.waits_for must say what is not known from a rule, and only that')
    if o['by_rule'] != 'all' and not c['next_year_by'] and not c['recheck_days']:
        out.append('nothing says when to look: set next_year_by, or recheck_days where no yearly list exists')
    last = max((int(y) for y, v in c['years'].items() if v['status'] == 'official'), default=0)
    if last > (o['announced_through'] or 0):
        out.append(f'outlook.announced_through is before {last}, which is official')
    if c['rules'] and o['by_rule'] != 'all':
        out.append('rules are only for countries where every day follows from a rule')
    for year, y in c['years'].items():
        listed = {h['date']: h['name'] for h in y['holidays']}
        given = {h['date']: h['name'] for h in rules.holidays(c['rules'], int(year))}
        for d in sorted(given):
            if listed.get(d) != given[d]:
                out.append(f'{year}: the rules give {d} {given[d]}')
        # A one-off day comes from an announcement, so a year that has one is `official`, not `computed`.
        if given and y['status'] == 'computed':
            out += [f'{year}: no rule gives {d} {listed[d]}' for d in sorted(listed.keys() - given.keys())]
        if y['status'] != 'official':
            out += [f'{year} must be official: {d} {listed[d]}' for d in sorted(listed) if '(one time' in listed[d]]
    return out


def ahead(c, year):
    """True for a year worked out from rules before the official list, in a country where such a list decides."""
    return (c['years'][year]['status'] == 'computed' and c['outlook']['by_rule'] != 'all'
            and int(year) > (c['outlook']['announced_through'] or 0))


def unfounded(c, year):
    """True for a year that rests only on the press and private lists: no government page, law or copy of a law."""
    kinds = {c['publishers'].get(urlsplit(url).netloc, {}).get('type') for url in c['years'][year]['sources']}
    return not kinds & {'government', 'law', 'law_copy', 'public_body'}


def state(y, early=False):
    """How settled a year is. Stored in the file for readers, and worked out again here so that it cannot go wrong."""
    if y['pending']:
        return 'partial'
    if early or y['may_move'] or not y['checked_on'] or y['status'] == 'estimated':
        return 'provisional'
    return 'confirmed'


def state_problems(c, year, y):
    out, want = [], state(y, ahead(c, year) or unfounded(c, year))
    names = {h['date']: h['name'] for h in y['holidays']}
    for m in y['may_move']:
        if m.keys() != {'date', 'name'} or m['name'] not in names.get(m['date'], '').split('; '):
            out.append(f'{year} may_move must name a listed holiday: {m}')
    for p in y['pending']:
        if p.keys() != {'name', 'expected'} or not p['name'].strip():
            out.append(f'{year} pending is unclear: {p}')
        elif p['expected'] and dt.date.fromisoformat(p['expected']).year != int(year):
            out.append(f"{year} pending has {p['expected']}")
        elif any(p['name'] in n.split('; ') for n in names.values()):
            out.append(f"{year} {p['name']} is both pending and listed")
    if y['state'] != want:
        out.append(f"{year} state must be {want}, not {y['state']}")
    return out


def problems(code, c):
    out = []
    bad = lambda text: out.append(f'{code}: {text}')
    if c.keys() != KEYS:
        bad(f'keys differ: {sorted(c.keys() ^ KEYS)}')
        return out
    if c['country'] != code or not re.fullmatch('[A-Z]{2}', code):
        bad('country must match the file name')
    for text in upkeep_problems(c) + rule_problems(c):
        bad(text)
    for year, y in c['years'].items():
        if y.keys() != YEAR_KEYS:
            bad(f'{year} keys differ: {sorted(y.keys() ^ YEAR_KEYS)}')
            continue
        if y['status'] not in STATUS:
            bad(f"{year} unknown status {y['status']}")
        for text in state_problems(c, year, y):
            bad(text)
        if y['checked_on']:
            dt.date.fromisoformat(y['checked_on'])
            if not y['sources']:
                bad(f'{year} has checked_on but no source')
        days = [h['date'] for h in y['holidays']]
        # Only a country whose holidays are suspended (Ukraine under martial law) may have a year without one.
        if not days and not any(i.get('kind') == 'suspended' for i in c['issues']):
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
    out = [f'{code} {year}: too far ahead, take it out (docs/rules.md, rule 12)' for year in c['years']
           if int(year) > today.year + YEARS_AHEAD]
    for year in due:
        y = c['years'].get(str(year))
        where = f"{code} {year}: "
        if y is None:
            draft = f'. Draft it with: python3 scripts/draft.py {year} {code}' if c['rules'] else ''
            out.append(where + f"missing. See {c['authority']}{draft}")
        elif y['status'] == 'estimated':
            out.append(where + f"still an estimate. See {c['authority']}")
        # Without a yearly list (next_year_by is null) there is nothing to compare: the days below and the issues ask.
        elif ahead(c, str(year)) and c['next_year_by']:
            out.append(where + f"worked out before the official list. Compare it with {c['authority']}")
        elif not y['checked_on'] or (c['recheck_days'] and (
                today - dt.date.fromisoformat(y['checked_on'])).days > c['recheck_days']):
            out.append(where + f"check again, days may have been added (last: {y['checked_on'] or 'never'})")
    for year, y in c['years'].items():
        moved = [f"{m['name']} {m['date']}" for m in y['may_move'] if dt.date.fromisoformat(m['date']) < today]
        if moved:
            out.append(f"{code} {year}: these days have passed, confirm whether they moved: {', '.join(moved)}")
        late = [p['name'] for p in y['pending'] if p['expected'] and dt.date.fromisoformat(p['expected']) < today]
        if late:
            out.append(f"{code} {year}: expected days have passed without a date: {', '.join(late)}")
    return out


def due_issues(code, c, today):
    return [f"{code}: look again ({i['kind']}): {i['text']}" for i in c['issues']
            if i['look_again'] and dt.date.fromisoformat(i['look_again']) <= today]


def agenda(code, c, today):
    """Where to look this month, and issues that come due within 31 days."""
    out = [f"{code}\t{w['when']}\t{w['what']}\t{w['where']}" for w in c['watch'] if today.month in w['months']]
    return out + [f"{code}\tissue {i['look_again']}\t{i['text']}" for i in c['issues']
                  if i['look_again'] and dt.date.fromisoformat(i['look_again']) <= today + dt.timedelta(days=31)]


def outlook(code, c, today):
    """What the file holds for each year of the window, what an open year waits for, and when it may come out."""
    o = c['outlook']
    held, waiting = [], False
    for year in range(today.year, today.year + YEARS_AHEAD + 1):
        y = c['years'].get(str(year))
        waiting = waiting or y is None or ahead(c, str(year))
        held.append(f"{year} {'not yet' if y is None else y['state']}")
    months = sorted({m for w in c['watch'] if w['when'] == 'yearly' for m in w['months']})
    out = ['\t'.join([code, *held, f"known through {o['announced_through'] or 'the law'}", f"by rule: {o['by_rule']}"])]
    if waiting:
        when = f" (look in month {', '.join(map(str, months))})" if months else ''
        out.append(f"\twaits for: {o['waits_for'] or 'the yearly list'}{when}")
    return out


def parse_gb(text):
    return {e['date'] for e in json.loads(text)['england-and-wales']['events']}


def parse_fr(text):
    return set(json.loads(text))


def parse_hk(text):
    days = {e['dtstart'][0] for e in json.loads(text)['vcalendar'][0]['vevent']}
    return {dt.datetime.strptime(d, '%Y%m%d').date().isoformat() for d in days}


def tw_lists(text):
    """Open data catalogue -> {year: address of the newest CSV}. Files made for Google Calendar are skipped."""
    got = {}
    for f in json.loads(text)['result']['distribution']:
        m = re.match(r'(\d{3})年', f['resourceDescription'])
        url = f['resourceDownloadUrl']
        if not m or 'Google' in f['resourceDescription']:
            continue
        if not url.startswith('https://www.dgpa.gov.tw/'):
            raise ValueError(f'unexpected address for the Taiwanese CSV: {url}')
        got[int(m[1]) + 1911] = quote(url, safe=':/?&=%')
    return got


def parse_tw(raw):
    """Office calendar CSV -> (days off worth listing, weekend days that are worked)."""
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        text = raw.decode('cp950')
    rows = list(csv.reader(text.splitlines()))
    if rows[0][:4] != ['西元日期', '星期', '是否放假', '備註']:
        raise ValueError('the Taiwanese CSV has other columns')
    off, working = set(), set()
    for day, _, flag, note, *_ in (r for r in rows[1:] if r and r[0]):
        if flag not in ('0', '2'):
            raise ValueError(f'the Taiwanese CSV has an unknown mark on {day}')
        d = dt.datetime.strptime(day, '%Y%m%d').date()
        weekend = d.weekday() > 4
        if flag == '2' and (not weekend or note.strip()):
            off.add(d.isoformat())
        if flag == '0' and weekend:
            working.add(d.isoformat())
    if len(rows) < 366:
        raise ValueError('the Taiwanese CSV is too short')
    return off, working


def tw_diff(c, today, fetch):
    lists, live, working = tw_lists(fetch(c['upkeep']['machine_source']).decode('utf-8-sig')), set(), set()
    if today.year not in lists:
        raise ValueError(f'the Taiwanese catalogue has no list for {today.year}')
    for year in (today.year, today.year + 1):
        if year in lists:
            off, work = parse_tw(fetch(lists[year]))
            live |= off
            working |= work
    out = feed_diff(live, c, today)
    for year, y in c['years'].items():
        diff = {d for d in working if d.startswith(year)} ^ set(y['working_days'])
        if int(year) in lists and int(year) >= today.year and diff:
            out.append(f"TW {year}: working days differ on {', '.join(sorted(diff))}")
    return out


def feed_diff(live, c, today):
    """Compare the years from this one on. A year that the feed does not hold yet is skipped, except this year."""
    out = []
    after = str(today.year + 1)
    if after not in c['years'] and any(d.startswith(after) for d in live):
        out.append(f"{c['country']} {after}: published, add it from {c['upkeep']['machine_source']}")
    for year, y in c['years'].items():
        days = {d for d in live if d.startswith(year)}
        if int(year) < today.year or (not days and int(year) > today.year):
            continue
        diff = days ^ {h['date'] for h in y['holidays']}
        if ahead(c, year):
            out.append(f"{c['country']} {year}: published, confirm it with {c['upkeep']['machine_source']}"
                       + (f" (differs on {', '.join(sorted(diff))})" if diff else ''))
        elif diff:
            out.append(f"{c['country']} {year}: differs from {c['upkeep']['machine_source']} on {', '.join(sorted(diff))}")
    return out


def feed(parse):
    return lambda c, today: feed_diff(parse(fetch(c['upkeep']['machine_source']).decode('utf-8-sig')), c, today)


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


def fetch(url):
    for attempt in range(3):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'world-calendar-data/1.0'})
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.read()
        except OSError:
            if attempt == 2:
                raise
            time.sleep(5)


# Countries with a source a machine can compare with. Each reader is called only for its own country.
LIVE = {'JP': lambda c, today: feed_diff(parse_jp(fetch(JP_URL).decode('cp932')), c, today),
        'TW': lambda c, today: tw_diff(c, today, fetch),
        'GB': feed(parse_gb), 'FR': feed(parse_fr), 'HK': feed(parse_hk)}


def check_country(code, folder=DATA, today=None, live=LIVE):
    """All findings of one country. Never raises: one broken country must not stop the others."""
    found = []
    try:
        c = read(code, folder)
        found = problems(code, c)
        if found or today is None:
            return found
        found = stale(code, c, today) + due_issues(code, c, today)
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
    report = agenda if '--agenda' in args else outlook if '--outlook' in args else None
    if report:
        for code in codes:
            try:
                lines = report(code, read(code), dt.date.today())
            except Exception as e:  # noqa: BLE001 - one broken file must not hide the others
                lines = [f'{code}\tcould not read: {type(e).__name__}: {e}']
            print(*lines, sep='\n', end='\n' if lines else '')
        return 0
    found = {code: check_country(code, today=today) for code in codes}
    for code, lines in found.items():
        for line in lines:
            print(f'{code}\t{" ".join(line.split())}')
    return 1 if any(found.values()) else 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
