# world-calendar-data

Public holidays and working-day swaps, one file per country, each with its source and the date it was checked.

世界の祝日と、振替の出勤日のデータです。国ごとに 1 ファイルで、出典と確かめた日を付けています。

```json
{
  "country": "CN",
  "years": {
    "2027": {
      "status": "official",
      "state": "confirmed",
      "checked_on": "2027-01-02",
      "sources": ["https://…"],
      "holidays": [{"date": "2027-01-01", "name": "New Year's Day"}],
      "working_days": ["2027-02-14"],
      "may_move": [],
      "pending": []
    }
  }
}
```

- `status`: `official` (announced), `computed` (fixed by a rule in law) or `estimated` (not announced yet)
- `state`: how settled the year is
  - `confirmed`: every day is announced or fixed by law, and checked
  - `provisional`: every day is listed, but some may still move (`may_move`), nobody has checked the year yet,
    or it was worked out before the official list came out
  - `partial`: some holidays have no date yet (`pending`, with the day they are expected)
- `checked_on`: null when no check has been recorded yet
- `working_days`: weekend days that become working days
- `note`: what the file covers. Regional days are usually not included
- `publishers`: who stands behind each address in `sources`, and what kind of source it is
- `issues`: what is still open or weak, and the day to look again
- `not_included`: what the file leaves out, and could hold later
- A year that is not in `years` is not known yet. It does not mean "no holidays": `outlook.waits_for` says what it waits for
- `outlook`: the last year an official body has published, and how far later years can be known
- `rules`: the rule behind each day, where every day follows from the law
- `watch`, `pages`, `upkeep`: where to look, for what, and when. See [docs/updating.md](docs/updating.md)

Countries and regions: AD, AE, AF, AG, AI, AL, AM, AO, AR, AS, AT, AU, AW, AX, AZ, BA, BB, BD, BE, BF, BG, BH, BI, BJ, BL, BM, BN, BO, BQ, BR, BS, BT, BW, BY, BZ, CA, CC, CD, CF, CG, CH, CI, CK, CL, CM, CN, CO, CR, CU, CV, CW, CX, CY, CZ, DE, DJ, DK, DM, DO, DZ, EC, EE, EG, ER, ES, ET, FI, FJ, FK, FM, FO, FR, GA, GB (England and Wales), GD, GE, GF, GG, GH, GI, GL, GM, GN, GP, GQ, GR, GT, GU, GW, GY, HK, HN, HR, HT, HU, ID, IE, IL, IM, IN, IQ, IR, IS, IT, JE, JM, JO, JP, KE, KG, KH, KI, KM, KN, KP, KR, KW, KY, KZ, LA, LB, LC, LI, LK, LR, LS, LT, LU, LV, LY, MA, MC, MD, ME, MF, MG, MH, MK, ML, MM, MN, MO, MP, MQ, MR, MS, MT, MU, MV, MW, MX, MY, MZ, NA, NC, NE, NF, NG, NI, NL, NO, NP, NR, NU, NZ, OM, PA, PE, PF, PG, PH, PK, PL, PM, PR, PS, PT, PW, PY, QA, RE, RO, RS, RU, RW, SA, SB, SC, SD, SE, SG, SH, SI, SK, SL, SM, SN, SO, SR, SS, ST, SV, SX, SY, SZ, TC, TD, TG, TH, TJ, TK, TL, TM, TN, TO, TR, TT, TV, TW, TZ, UA, UG, US, UY, UZ, VA, VC, VE, VG, VI, VN, VU, WF, WS, XK, YE, YT, ZA, ZM, ZW. Years: 2026 and 2027, and 2028 and 2029 where they are published, or can be worked out fully or partly. The files hold the years that the next two years fall in; `outlook` says how far they are known.

Countries are independent of each other: if one stops, the rest keep working. See [docs/rules.md](docs/rules.md).

```bash
python3 scripts/check.py            # format and consistency
python3 scripts/check.py --fresh    # what needs a new look
python3 scripts/check.py --agenda   # where to look this month, and for what
python3 scripts/check.py --outlook  # how many years ahead each country can be known
python3 scripts/draft.py --show 2035 SE   # dates that follow from the law, for any year
python3 -m unittest discover tests
```

Found a wrong date? Please open an issue with a link to the official announcement.

This is not an official calendar. Please confirm important dates with the source.
