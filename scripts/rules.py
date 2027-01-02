"""Work out holidays that follow from a rule in law. No dependencies.

A rule is one of (docs/updating.md):
  "12-25"                                 the same date every year
  "easter-2"                              days from Easter Sunday (Western)
  "orthodox-2"                            days from Easter Sunday (Orthodox)
  "first sat from 06-20"                  the first such weekday on or after the date
  "first mon from 02-01, but 02-01 on fri"   the same, except in years when that date is that weekday

Any of them may end in ", except in 2026": a year in which the law suspends the day.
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


def orthodox_easter(year):
    """Easter Sunday of the Orthodox churches (Meeus, Julian calendar), as a Gregorian date. Good for 1900 to 2099."""
    d = (19 * (year % 19) + 15) % 30
    e = (2 * (year % 4) + 4 * (year % 7) - d + 34) % 7
    month, day = divmod(d + e + 114, 31)
    return dt.date(year, month, day + 1) + dt.timedelta(days=13)


def resolve(rule, year):
    """The date of a rule in a year, or None in a year that the rule leaves out."""
    if m := re.fullmatch(r'(.+), except in (\d{4})', rule):
        day = resolve(m[1], year)
        return None if year == int(m[2]) else day
    if m := re.fullmatch(DAY, rule):
        return dt.date(year, int(m[1]), int(m[2]))
    if m := re.fullmatch(r'easter([+-]\d+)?', rule):
        return easter(year) + dt.timedelta(days=int(m[1] or 0))
    if m := re.fullmatch(r'orthodox([+-]\d+)?', rule):
        return orthodox_easter(year) + dt.timedelta(days=int(m[1] or 0))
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
        if day := resolve(r['day'], year):
            got.setdefault(day.isoformat(), []).append(r['name'])
    return [{'date': d, 'name': '; '.join(got[d])} for d in sorted(got)]
