"""Work out holidays that follow from a rule in law. No dependencies.

A rule is one of (docs/updating.md):
  "12-25"                                 the same date every year
  "easter-2"                              days from Easter Sunday (Western)
  "first sat from 06-20"                  the first such weekday on or after the date
  "first mon from 02-01, but 02-01 on fri"   the same, except in years when that date is that weekday
"""
import datetime as dt
import re

WEEKDAYS = ['mon', 'tue', 'wed', 'thu', 'fri', 'sat', 'sun']
DAY = r'(\d\d)-(\d\d)'


def easter(year):
    """Easter Sunday in the Gregorian calendar (Meeus/Jones/Butcher)."""
    a, b, c = year % 19, year // 100, year % 100
    d, e = b // 4, b % 4
    g = (b - (b + 8) // 25 + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    m = (32 + 2 * e + 2 * i - h - k) % 7
    n = (a + 11 * h + 22 * m) // 451
    month, day = divmod(h + m - 7 * n + 114, 31)
    return dt.date(year, month, day + 1)


def resolve(rule, year):
    if m := re.fullmatch(DAY, rule):
        return dt.date(year, int(m[1]), int(m[2]))
    if m := re.fullmatch(r'easter([+-]\d+)?', rule):
        return easter(year) + dt.timedelta(days=int(m[1] or 0))
    if m := re.fullmatch(rf'first (\w+) from {DAY}(?:, but {DAY} on (\w+))?', rule):
        if m[6]:
            other = dt.date(year, int(m[4]), int(m[5]))
            if other.weekday() == WEEKDAYS.index(m[6]):
                return other
        start = dt.date(year, int(m[2]), int(m[3]))
        return start + dt.timedelta(days=(WEEKDAYS.index(m[1]) - start.weekday()) % 7)
    raise ValueError(f'unknown rule: {rule}')


def holidays(rules, year):
    """Sorted list of {'date', 'name'}. Two holidays on one day become one entry with both names."""
    got = {}
    for r in rules:
        got.setdefault(resolve(r['day'], year).isoformat(), []).append(r['name'])
    return [{'date': d, 'name': '; '.join(got[d])} for d in sorted(got)]
