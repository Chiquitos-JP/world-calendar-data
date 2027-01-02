#!/usr/bin/env python3
"""Draft a year from the rules in law. No dependencies, Python 3.10+.

  python3 scripts/draft.py 2028           add 2028 to every country that has rules and no 2028 yet
  python3 scripts/draft.py 2028 AT SE     only these countries
  python3 scripts/draft.py --show 2035 AT print the dates, write nothing

A draft is `computed` with `checked_on` null: nobody has looked yet whether the law changed. A person looks, adds the
source and sets the date (docs/rules.md, rules 2 and 3).
"""
import datetime as dt
import json
import sys

from check import DATA, YEARS_AHEAD, read
from rules import holidays


def add_year(text, year):
    """The text of a country file with the drafted year added at the end. The rest stays as it is, byte for byte."""
    c = json.loads(text)
    if not c['rules']:
        raise ValueError('no rules: this country needs an announcement')
    if str(year) in c['years'] or year < max(map(int, c['years'])):
        raise ValueError(f'{year} is already there, or is before the last year')
    # An address used for every year so far covers any year, such as the law itself.
    common = set.intersection(*(set(y['sources']) for y in c['years'].values()))
    sources = [s for s in list(c['years'].values())[-1]['sources'] if s in common]
    q = lambda v: json.dumps(v, ensure_ascii=False)
    rows = lambda items: '[\n' + ',\n'.join(f'        {q(i)}' for i in items) + '\n      ]' if items else '[]'
    end = '\n    }\n  }\n}\n'
    if not text.endswith(end):
        raise ValueError('the file does not end as expected')
    new = text[:-len(end)] + (
        f'\n    }},\n    "{year}": {{\n      "status": "computed",\n      "state": "provisional",\n      "checked_on": null,\n'
        f'      "sources": {rows(sources)},\n      "holidays": {rows(holidays(c["rules"], year))},\n'
        f'      "working_days": [],\n      "may_move": [],\n      "pending": []') + end
    json.loads(new)
    return new


def main(args):
    show = '--show' in args
    year, *codes = [a for a in args if a != '--show']
    year, failed = int(year), 0
    if not show and year > dt.date.today().year + YEARS_AHEAD:
        print('Too far ahead for the files (docs/rules.md, rule 12). Use --show to print it.')
        return 1
    for code in codes or sorted(p.stem for p in DATA.glob('*.json')):
        try:
            c = read(code)
            if not codes and (not c['rules'] or (not show and str(year) in c['years'])):
                continue
            if show:
                if not c['rules']:
                    raise ValueError('no rules: this country needs an announcement')
                print(*(f"{code}\t{h['date']}\t{h['name']}" for h in holidays(c['rules'], year)), sep='\n')
            else:
                path = DATA / f'{code}.json'
                path.write_text(add_year(path.read_text(encoding='utf-8'), year), encoding='utf-8')
                print(f'{code}\t{year} drafted')
        except Exception as e:  # noqa: BLE001  one country must not stop the others (rule 1)
            print(f'{code}\t{type(e).__name__}: {e}')
            failed = 1
    return failed


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
