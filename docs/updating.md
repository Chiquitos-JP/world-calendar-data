# Keeping the data up to date

Every country file says how it is kept up to date, so that a person or a program can do it without asking.

| Field | What it answers |
| --- | --- |
| `watch` | Where to look, for what, and when |
| `upkeep` | What the dates rest on, whether a machine can read the source, and what may change late |
| `publishers` | Who stands behind each address in `sources` |
| `issues` | What is still open or weak, and the day to look again |
| `not_included` | What the file leaves out, and could hold later |

## Where, what and when

```bash
python3 scripts/check.py --agenda       # this month: where to look, and for what
python3 scripts/check.py --fresh        # what is overdue, and differences from sources a machine can read
```

`watch.when` is one of:

- `yearly`: the list for the next year comes out in these `months`
- `before_event`: dates are confirmed or moved shortly before the day, in these `months`
- `always`: no fixed time. Look at it now and then; `recheck_days` and `issues` say when a look is due

Every Monday `watch.yml` runs `--fresh` and keeps one issue per country that needs a look.

## How far a machine can go

| Case | How to see it in the file | What can be automatic |
| --- | --- | --- |
| A source that a machine can read | `upkeep.machine_source` is set | Comparing every week (now FR, GB, HK and JP). A person confirms the change |
| Fixed by law | `upkeep.basis` is `law` | Working out the next year. Watch for changes to the law |
| A list every year | `upkeep.basis` is `yearly_list` | Noticing that the page changed. The dates still need to be read |
| Announced shortly before the day | `upkeep.basis` is `proclamation`, or `late_changes` is not empty | Reminding. The dates still need to be read |

A machine never rewrites dates on its own (rule 2). It opens an issue or a pull request, and a person confirms.

## Words used in the fields

- `upkeep.late_changes`: `islamic_dates`, `declared_days` (one-off days: elections, mourning, summits), `law_change`,
  `working_day_swaps`
- `publishers.type`: `government`, `law` (an official legal publication), `law_copy` (a copy kept by someone else),
  `public_body`, `news`, `other`
- `issues.kind`: `weak_source`, `source_not_opened`, `missing_day`, `may_change`, `no_shared_date`, `no_yearly_list`,
  `address_changes`. `look_again` is a date, or null when no day is known
- `not_included.kind`: `regional`, `half_day`, `public_employees`, `optional`, `collective_leave`, `weekend_only`,
  `observed` (replacement days), `sector` (banks, some companies)

## Pitfalls

- Some sites refuse automated reading. Do not try to get around it: use another official source.
- Addresses often carry the year or a file number. Start from the page in `watch.where`, not from last year's file.
- A page that still shows last year's list is not proof that nothing changed.
- Official lists that cover many countries (the EU Official Journal in December, the European Medicines Agency in
  July) are a good cross-check, but they also hold office closing days and mistakes (rule 9).
