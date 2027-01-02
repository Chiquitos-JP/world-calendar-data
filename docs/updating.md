# Keeping the data up to date

Every country file says how it is kept up to date, so that a person or a program can do it without asking.

| Field | What it answers |
| --- | --- |
| `watch` | Where to look, for what, and when |
| `pages` | Which pages a machine reads every week, and which lines on them count |
| `upkeep` | What the dates rest on, whether a machine can read the source, and what may change late |
| `publishers` | Who stands behind each address in `sources` |
| `issues` | What is still open or weak, and the day to look again |
| `not_included` | What the file leaves out, and could hold later |
| `outlook` | How many years ahead the country can be known |
| `rules` | The rule behind each day, where every day follows from the law |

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

## Pages that a machine reads

On the same day `scripts/pages.py` reads every page in `pages` and opens an issue (label `page:<CODE>`) with the lines it
has never seen. A person compares the dates, corrects the file if needed and closes the issue.

- `url`: `{year}` and `{next_year}` stand for the running and the next year
- `find`: a regular expression, in the language of the page. Only lines that match count, so keep menus and dates of the day out
- `may_be_empty`: true for news and for a page that is not there yet. Otherwise a page without a matching line counts as
  unreadable, and is reported after four weeks
- `links` (only when needed, always true): adds the address behind a link to its line. Use it where every notice has the same
  title, so that a new one is still seen as new

What it does not see: a line that only disappears, text in a PDF or drawn by a script, and news that came and went
between two Mondays. The lines seen so far are kept as an artifact of the last run, for 90 days. If the weekly run
rests longer than that (GitHub stops it after 60 days without activity in the repository), the next one starts anew.

Try a page before you add it: `python3 scripts/pages.py /tmp/state.json <CODE>`.

## How many years ahead

`python3 scripts/check.py --outlook` lists it for every country: which years of the window the file holds, which are not
out yet, what they wait for and when to look. A year that is not out stays out of the file; it is never guessed.

- `outlook.announced_through`: the last year for which an official body has published dates (null: no such list found,
  the law is enough)
- `outlook.by_rule`: how much of a later year can be worked out now
  - `all`: every day, for any year, until the law changes
  - `most`: nearly all. `waits_for` names the rest
  - `some`: fixed dates only. Wait for the yearly announcement
- `next_year_by`: null where no list of a whole year is ever published (each day is announced on its own). `recheck_days`
  must then be set, and the days to watch stand in `may_move`, `pending` and `issues.look_again`
- `outlook.waits_for`: what nobody can know before the announcement

The further ahead, the more can change: laws change, and one-off days are declared. The files hold the years that the
next two years fall in (rule 12); look up later years only when you need them.

## Settled, provisional or partly open

`state` of a year is `confirmed`, `provisional` or `partial` (see the README). To change it, change what it follows from:

- a day in `may_move` has passed or was confirmed: correct the date if it moved, and take it out of `may_move`
- a day in `pending` was announced: move it to `holidays`, with its source
- a draft was checked: set `checked_on`
- the official list came out for a year that was worked out before it: compare every day, set `status` to `official`, name
  the list in `sources` and raise `outlook.announced_through`

A year without a law, a copy of a law or a page of a public body in `sources` cannot be `confirmed` (rule 22).

`confirmed` does not rule out one-off days that a government adds later; `upkeep.late_changes` says where that happens.

## Drafting a year from the law

```bash
python3 scripts/draft.py 2028             # add 2028 to every country that has rules
python3 scripts/draft.py --show 2035 AT   # only print
```

A rule is `12-25`, `easter-2`, `orthodox-2` (from Orthodox Easter), `first sat from 06-20`, or `first mon from 02-01, but 02-01 on fri`.
Any rule may end in `, except in 2026`, for a year in which the law suspends the day. `check.py` refuses a
file whose rules and dates differ. A year with a one-off day is `official`, with the announcement in `sources`. Write
`(one time only)` after the name of such a day, so that `check.py` can see it. A draft has `checked_on: null` until a person has looked whether the
law changed; `--fresh` asks for that look.

## How far a machine can go

| Case | How to see it in the file | What can be automatic |
| --- | --- | --- |
| A source that a machine can read | `upkeep.machine_source` is set | Comparing every week (now FR, GB, HK, JP and TW), and noticing that the next year is out. A person confirms the change |
| Fixed by law | `upkeep.basis` is `law` | Drafting any year (`scripts/draft.py`). Watch for changes to the law |
| A list every year | `upkeep.basis` is `yearly_list` | Noticing that the page changed (`pages`, every week). The dates still need to be read |
| Announced shortly before the day | `upkeep.basis` is `proclamation`, or `late_changes` is not empty | Reminding. The dates still need to be read |

A machine never rewrites dates on its own (rule 2). It opens an issue or a pull request, and a person confirms.

## Words used in the fields

- `upkeep.late_changes`: `islamic_dates`, `declared_days` (one-off days: elections, mourning, summits), `law_change`,
  `working_day_swaps`
- `publishers.type`: `government`, `law` (an official legal publication), `law_copy` (a copy kept by someone else),
  `public_body`, `news`, `other`
- `issues.kind`: `weak_source`, `source_not_opened`, `missing_day`, `may_change`, `no_shared_date`, `no_yearly_list`,
  `address_changes`, `watch_by_hand` (no page that a machine can read, or not reliably), `suspended` (holidays that are not days off for now; only then may a year have none). `look_again` is a date, or null when no day is known
- `not_included.kind`: `regional`, `half_day`, `public_employees`, `optional`, `collective_leave`, `weekend_only`,
  `observed` (replacement days), `sector` (banks, some companies)

## Pitfalls

- Some sites refuse automated reading. Do not try to get around it: use another official source.
  A labour inspectorate, a state gazette or the agenda of the cabinet often holds the same text. Say how old that text is.
- Before settling for the press, search once more in the language of the country. Ministries often give the same notice out
  again through the state news agency, an archive of documents or the civil service commission.
- A search result may lead to "page not found" because a folder of the site was renamed. Look at the links on the home page,
  and try the same last part of the address under the new folder.
- A page that only a browser shows may be cited after someone has read it there. Say so in `issues`, and keep it out of `pages`.
- Addresses often carry the year or a file number. Start from the page in `watch.where`, not from last year's file.
- Before adding a page to `pages`, look at the lines that `find` catches: a page that prints today's date would be news every
  week. Where the official notices are drawn by script, a topic page of a newspaper lists the same notices.
- Calendars that cover the whole world may leave a holiday on its original date although the law moves it (Argentina,
  June 17, 2027). When they differ from the law, read the article on moving days again, then follow the law.
- A second notice may move a day that the first one set (Jordan moved New Year 2027 to December 31, 2026 nine days later). Lists
  made in between stay wrong: look for the latest notice at the source, and check both sides of the turn of the year.
- A list of orders on a ministry's site often has a search box that a web address can use (`?search=`). Search for the word
  "holiday" in the country's language before settling for the press: Bangladesh's later notices were all there.
- A yearly list on the site of a ministry may be a scan. Turn the page into a picture and read it; then look for the later
  notices, which win over the list (Pakistan 2026: all four Islamic holidays differ from the list of January).
- When a ministry's site does not answer, another arm of the state may hold the same thing: the search page of the official
  gazette lists every decree that gives a day off, and the ministry in charge of tourism may print a calendar for years ahead (Ecuador).
- A law may hold a holiday that comes only once in some years, which yearly lists do not warn of (Panama: the day a president
  takes office, next on July 1, 2029). Read the article to its end.
- A country may count its year from another month. Nepal's list runs from mid-April to mid-April, so one of our years needs two
  lists, and a calendar made from only one of them misses days (January to March).
- A decree that gives extra days may cover public bodies only (Georgia, January). Read whom it names before adding the days.
- A law may be rewritten while news reports still tell of an earlier draft (Armenia, July 2026: days of remembrance that were said
  to become days off). Read the text that was signed, and give the address of its newest version.
- Most calendars list the holidays of Ukraine, but under martial law none of them is a day off. Check after every prolongation.
- A page drawn by a script looks empty to a program (Myanmar). Open it in a browser before calling it empty.
- An official calendar may print the number of working days in the year. Count ours and compare: it catches a missing day off that
  other calendars also miss (Azerbaijan 2026: five days off in place of weekends, 241 working days).
- A rule for holidays on a weekend may depend on which days the law calls working days. In Bolivia a Saturday is one, so only a
  Sunday holiday gives a Monday.
- Some calendar sites forbid programs to fetch their pages (timeanddate.com says so at the top of each page). Do not fetch them with
  a script, not even for a cross-check: use another list, or look by hand.
- A law may print dates of the Western calendar that hold only in an ordinary year. In Ethiopia the New Year and Meskel come a day
  later in the year before a leap year (2027), and Epiphany a day later in the leap year.
- A holiday may be added the evening before (Paraguay, June 30, 2026, after a football match). A weekly look comes too late for that.
- A yearly holiday may be ended days before it (Zambia ended October 18 on October 9, 2026). Calendar sites keep the old day for
  months: look for the newest notice, not for the longest list.
- Where no law gives days off (Greenland, and July 29 in the Faroe Islands), compare several collective agreements and list only
  the days they share.
- Two holidays can share one day off. In Kosovo in 2027, May 1 is a Saturday and Orthodox Easter the Sunday after it: both Monday
  and Tuesday are free.
- A ministry may publish its list as a picture that no search finds. Bug reports of open-source holiday libraries often link to it.
- An official list for an earlier year with the same weekdays tests a weekend rule (2021 for 2027). It also shows a day that was
  given only by order: Jamaica, December 27, 2021.
- After an election, search the site of parliament or the gazette for "holiday proclamation". Grenada's November 6, 2026 was in no
  calendar.
- A calendar that prints only the working hours of each month still shows the days in lieu: divide by 8 and compare with the
  weekdays (Turkmenistan 2027).
- The text of a law on a government site can be older than its newest change. Compare it with the last notice before that holiday
  (Montenegro, Njegoš Day).
- A calendar printed as a picture in a news article can have moved days that the article leaves out. Check the picture against the
  yearly total (Tajikistan).
- Read the register of decrees or executive orders itself. Puerto Rico's showed two days off (July 3 and 24, 2026) that the yearly
  lists and the press did not mention.
- Check every date of an official list against the calendar. Dominica's list for 2027 kept the Easter Monday of 2026.
- Read the act before using a general "Sunday gives Monday" rule. In Antigua, Christmas on a Saturday gives Monday and Tuesday.
- A day that needs a new proclamation each year goes to `pending` with its usual date in `expected`, also when the pattern looks
  stable (Antigua's day of prayer, Good Friday in Cuba). `may_move` is for days that are certain to come.
- Do not write a year into an address in `pages`: use `{year}` and `{next_year}`, or the watch stays on an old list for ever.
- A law can be replaced in the first days of a year (Burkina Faso, January 9, 2026). Check the holidays before that day against
  the old law and the rest of the year against the new one.
- When the site of a ministry is down or needs a browser, look for the state newspaper or news agency. Le Sahel (Niger) prints
  every notice and AMI (Mauritania) reports the decrees.
- For an election, check whether earlier election days were made a holiday. If they were and no notice is found for this one,
  write a `missing_day` issue and do not list the day.
- When a holiday on a Saturday moves to the Friday before, New Year's Day can put a day off in the file of the year before (São
  Tomé and Príncipe: December 31, 2027 for January 1, 2028).
- A government can decide to bring holidays back weeks before the decree is out (Guinea-Bissau, December 2026). Apply it from the
  next year, keep the old list for the past year, and say that the decree is missing.
- A law and the practice of a ministry can disagree. The decree of DR Congo gives the day before a Sunday holiday, but the notices
  of 2026 gave the next Monday. List the legal date and leave the replacement in `pending` until a notice is found.
- When a weekend rule covers Islamic holidays, the day in lieu moves with the moon too: put it in `may_move` or `pending` as well.
- A government page of holidays can be wrong: Rwanda's shows Good Friday 2027 on April 3. Check Easter before trusting a list.
- When a list leaves out a day that other sites have, search the official gazette itself before leaving it out. An old decree may
  still be the law (Djibouti: Christmas, added in 1977), and the gazette's own search finds later one-off days too.
- Official sites often use a regular file name per year. Madagascar's decree for 2026 was in no search result, but opened at the
  address of the decree for 2025 with the year and the number changed.
- Where a law site refuses programs, look for an international body with its seat in the country. It may publish the holidays of
  its host (COMESA in Lilongwe, for Malawi).
- A law on bridge days can reach back over New Year: in Angola, December 31, 2029 is off because January 1, 2030 is a Tuesday.
- A post of a private person on a social network is not a source. Write the day as a `missing_day` issue (Lesotho, October 5, 2026).
- A news agency's report that a feast was celebrated on a day confirms the date (Eritrea: Meskel on September 28 in some years),
  but does not prove that it was a day off.
- A blog or calendar may link to the government's own notices. Follow the link and cite the notice (all those of Sudan for 2026).
- Two language versions of one official page can differ (Saba's Carnival Monday 2027: July 28 in English, August 2 in Dutch). Open both.
- Never copy the King's Birthday from a neighbouring territory. In 2026 it was June 12, 13, 15 or 22, or in November.
- A holiday at the end of a year can give a day off in the next: in Montserrat, Sunday, December 31, 2028 gives January 2, 2029.
- A yearly order can leave one day "to be confirmed" and fill it in months later by an amending order, while the press release keeps
  the old text. Read the list of legal notices too (Gibraltar: King's Birthday 2027, set on December 10, 2026).
- Test a watched page once or twice, not on every run: gov.im answered at first and then showed a browser check.
- A national service can be wrong for a territory. The French API gives New Caledonia, French Polynesia and Wallis and Futuna only
  the 11 days of metropolitan France. Where a territory has its own labour code or order, use that.
- The Islamic year is shorter than ours, so a feast can fall twice in a year: Miradji in January and December 2027 (Mayotte).
- A yearly official list can carry a typing error in the year (Bhutan and Timor-Leste for 2027 print 2026 in places). Compare the
  weekday, or the calendar pages behind the list, before trusting or rejecting a date.
- "Government holiday" and "public holiday" can be two things in one country (Maldives). Read which offices the notice names.
- On a law site, look for the amending acts as well as the act. Tuvalu's new holiday (March 9, from 2027) was in no calendar or
  news item; only the line "amended by" showed it.
- A weekend rule can be repealed while brochures and calendars still apply it (Vanuatu, 2025). Read the newest text of the law.
- The gazette and the ministry's own notice for one year can differ (Solomon Islands 2026). Open both.
- A country on the solar Hijri calendar has no fixed dates in ours: Nowruz is March 21 in 2026 and 2027, but March 20 in 2028 and
  2029. Iran's days are written out year by year. Its year runs from March to March, so `{year}` cannot stand in the address.
- A page can look empty to a program and open normally in a browser (the law on the site of the Iraqi cabinet). Try a browser once
  before writing that there is no official source.
- The Australian register of legislation has an open interface with a name filter. It lists the yearly holiday notices of Christmas
  Island and the Cocos Islands and works as an address in `pages`.
- When a governor's site refuses programs, a small public body may repost the notices (the nursing board of the Northern Mariana
  Islands), and a court may list the executive orders (Guam).
- The federal offices of the United States can get one more day by executive order in December (December 24, 2026).
- A page that still shows last year's list is not proof that nothing changed.
- Official lists that cover many countries (the EU Official Journal in December, the European Medicines Agency in
  July) are a good cross-check, but they also hold office closing days and mistakes (rule 9).
