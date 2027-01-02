# Rules

Each rule has a number, the reason, and how it is kept.

1. **One calendar never affects another.** One country is one file. Nothing is merged into a shared file, every
   country is checked on its own, a source is read only for its own country, and each country has its own issue.
   *Why:* a closed site or a typo in one country must not freeze the rest.
   *Kept by:* `tests/test_check.py` (`Isolation`), `check.yml` (only changed countries can block a change).
2. **Dates come from the announcement, read by a person or checked against the source.** A machine reports that
   something is due. It does not rewrite dates.
   *Why:* a misread page would reach everyone who uses the data.
3. **Say how sure we are.** `official` (an announcement), `computed` (fixed by a rule in law), `estimated` (not
   announced yet). `checked_on` is null when nobody recorded the check.
   *Why:* an estimate that looks official stays wrong for months.
4. **"Could not check" is a finding.** It is never reported as fine.
5. **The layout is stable.** Fields are added, not renamed or removed. A change that breaks readers gets a new folder.
6. **A yearly list beats a fixed date.** Where a government publishes a list for the year, use that list even for days
   that never move.
   *Why:* Spain leaves some national days out of the shared list when they fall on a Sunday; the fixed dates were wrong.
   *Kept by:* the person who checks; `sources` links the list of that year.
7. **"Shared by all regions" is worked out, not assumed.** Where a file holds only shared days, take the date each region
   observes in that year and keep only dates that appear in every one. A holiday with no common date is left out and
   named in `note`.
   *Why:* in Australia, Anzac Day 2027 is April 25 in some states and April 26 in others.
   *Kept by:* the person who checks; `sources` links a page for each region, or one that covers them all.
8. **Look again after the days have passed.** A yearly list is a plan. Search once more for days that were added, moved
   or cancelled during the year, above all Islamic dates, elections and mourning days.
   *Why:* in 2026, Korea added two holidays in April, Thailand one in November, and India added two days and moved Bakrid by a day.
   *Kept by:* `recheck_days`, and the person who checks.
9. **No single collection is enough.** A list that covers many countries is a cross-check. The country's own law or
   announcement decides.
   *Why:* the 2027 list of the European Medicines Agency puts Swedish Midsummer a week too early.
   *Kept by:* the person who checks; `sources` names the law or announcement as well.
10. **How to keep a country up to date is part of its file.** Where to look, for what and when (`watch`), who publishes
    the source (`publishers`), what is open (`issues`) and what is left out (`not_included`).
    *Why:* knowledge that only the last checker has is lost, and no program can act on it. In 2026, two closures in India
    were missed because nobody had written down where such notices appear.
    *Kept by:* `scripts/check.py` refuses a file without them; `--agenda` and `--fresh` read them. Words: `updating.md`.
11. **A rule is proved by the years we already have.** Dates worked out from the law must equal every year in the file,
    and an official list for a later year where there is one.
    *Why:* rules have exceptions. In Ireland, February 1 itself is the holiday when it is a Friday.
    *Kept by:* `scripts/check.py` (`rules` against `years`).
12. **Hold the years that the next two years fall in, no further.** In 2027 these are 2027, 2028 and 2029. Later years
    stay out, even where they are published. `outlook` says how far they are known, and
    `scripts/draft.py --show` prints them where they follow from the law. A year in the window that is not out yet is
    left out, never guessed.
    *Why:* the further ahead, the more changes (laws, one-off days), and every extra year has to be looked after.
    *Kept by:* `scripts/draft.py` refuses to write them, `--fresh` reports them.
13. **Settled, provisional and open are told apart.** Each year has a `state`. A day that may still move is in `may_move`; a
    holiday without a date is in `pending` and never in `holidays`.
    *Why:* `status` only says where the dates come from. An announced date can still move: in 2026 India moved Bakrid five
    days before.
    *Kept by:* `scripts/check.py` works out `state` again and compares; `--fresh` asks once such a day has passed. A year
    worked out before the official list is never `confirmed`, and `--fresh` asks to compare it when the list is due.
14. **A lunar date belongs to a country.** Take it from that country's own table, never from a neighbour's.
    *Why:* the same new moon can fall on two dates in two time zones. In 2028 the Lunar New Year is January 26 in Hong Kong
    and January 27 in Korea.
    *Kept by:* the source of the year: HK, MO, SG and TW use the table of the Hong Kong Observatory (same time zone), KR the
    table of its own observatory. Where that table is not out yet (KR 2029), the lunar days stay in `pending`, with the
    date that the new moon gives in that time zone.
15. **When a holiday and its replacement day meet another holiday, the replacement moves on.** Work the chain out by hand.
    *Why:* in 2027 Awal Muharram (Sunday, June 6) is followed by the King's birthday, so Malaysia replaces it on Tuesday,
    June 8. Our file had left that day out.
    *Kept by:* a person, when a holiday falls on a Sunday and the next day is a holiday too.
16. **A silent watcher is not proof that nothing changed.** Say when a page could not be read, and name the countries
    that no machine reads.
    *Why:* a page that moved, was rebuilt or blocks machines looks the same as a page without news. Of the 46 addresses in
    `watch`, all answered, but several showed a machine nothing about holidays.
    *Kept by:* `scripts/pages.py` reports a page that failed four weeks running; `scripts/check.py` refuses a country
    without `pages` unless a machine compares it or an issue says `watch_by_hand`.
17. **Never trust the order of a list you did not sort.** Pick the newest by its date.
    *Why:* GitHub returned the saved states of `watch.yml` by number. The newest one, by five minutes, came third of four.
    *Kept by:* `max_by(.created_at)` in `watch.yml`; a person, when a program takes the first of a list.
18. **A holiday in name is not always a day off.** Read whether the law makes it a day of rest in that year.
    *Why:* in 2026 May 8 and September 15 stay holidays in Slovakia, with extra pay, but are working days. The list of the
    European Medicines Agency shows them, and still shows November 17, which stopped being a day of rest in 2025.
    In Ukraine no holiday is a day off while martial law lasts, though most calendars list them.
    *Kept by:* `scripts/check.py`, which accepts a year without holidays only with an issue of kind `suspended`; a person,
    who reads the law and not only a list; `, except in 2026` in a rule keeps the reason visible.

19. **Years that fit do not prove a case they never had.** Before adding a year, list the holidays that fall on a weekend
    in it, and read the source for each weekday that no earlier year had.
    *Why:* Canada Day is July 2 when July 1 is a Sunday. The calculation fitted 2026 to 2028, where that never happens, and
    was wrong for 2029.
    *Kept by:* a person, who reads the exceptions in the source and not only the comparison.
20. **An issue that nobody is told about is not a notice.** Assign each issue that a machine opens to the owner.
    *Why:* GitHub tells an owner who does not watch the repository only about what they take part in. An issue opened by
    the weekly run would have waited unseen.
    *Kept by:* `--assignee` in `scripts/report.sh` and `scripts/pages.py`; a test for the second.
21. **A reminder that nobody can settle hides the real ones.** Ask only for what a person can do: where a country has no
    yearly list, remind of each day, not of a list that will never come.
    *Why:* the United Arab Emirates and Egypt announce each holiday on its own. "Compare it with the official list" would have
    stayed open all year, over the reminders that matter.
    *Kept by:* `next_year_by: null` with `recheck_days`, and dates in `may_move`, `pending` and `look_again`; a test.

22. **A private list or the press alone does not settle a year.** Cite the law, a copy of it, or a page of a public body, or the
    year stays `provisional`. `scripts/check.py` works this out from the types in `publishers`. (Found in review, 2027-01-02:
    Senegal 2026 was `confirmed` on payroll sites and news.)

23. **An open question about a day keeps its year open.** When something points to a day off but no notice confirms it, put the
    day in `pending` and set `look_again`. A line in `issues` alone does not reach those who read only `state`.
    *Why:* the year said `confirmed` while its own notes said a day might be missing. (Found in review, 2027-01-03: American
    Samoa 2026 and the U.S. Virgin Islands 2027.)

## For readers of the data

Fetch only the countries you need, one file each. If a file cannot be fetched or parsed, keep your last good copy of
that country and go on with the others.
