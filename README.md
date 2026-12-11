# IRS life expectancy tables for RMDs, as CSV and JSON

The tables that set required minimum distributions (RMDs) from US retirement accounts, copied cell by cell from the
regulation that defines them, 26 CFR 1.401(a)(9)-9. They apply to distribution years from 2022 on.

| Table | Used for | Cells |
|---|---|---|
| Uniform Lifetime | most account owners | ages 72 to 120+ |
| Joint and Last Survivor | owners whose spouse is the sole beneficiary and more than 10 years younger | 121 × 121 |
| Single Life | many people who inherited an account | ages 0 to 120+ |
| Mortality rates | the rates the three tables were calculated from | ages 0 to 120 |

There is also a small lookup and RMD function in Python and in JavaScript, with no dependencies.

## Quick start

Take the file you need from [`data/`](data). Nothing has to be installed.

Python, from a copy of this repository:

```python
import sys; sys.path.insert(0, "python")
from rmd_tables import rmd, applicable_denominator

rmd(100000, 75)                  # 4065.04, Uniform Lifetime Table, 24.6
rmd(100000, 75, spouse_age=64)   # 3952.57, Joint and Last Survivor Table, 25.3
```

JavaScript in Node:

```js
import { rmd } from './js/node.js';

rmd(100000, 75);      // 4065.04
rmd(100000, 75, 64);  // 3952.57
```

In a browser, import `createRmd` from `js/rmd-tables.js` and pass it the parsed `data/rmd-tables.json`.

The first argument is the balance on December 31 of the year before. Ages are the ages reached on the birthday in the
distribution year. Give the spouse's age only if the spouse is the sole beneficiary for the whole year. Both dollar
amounts above are the IRS's own examples in Publication 590-B (2025), which rounds them to $4,065 and $3,953.

For the same arithmetic as a web page, with birth years and deadlines, see the
[RMD table and calculator for 2027](https://retirekept.com/rmd-table-2027/) built on these tables.

## Files

| File | Columns |
|---|---|
| `data/uniform-lifetime.csv` | `age`, `applicable_denominator` |
| `data/single-life.csv` | `age`, `life_expectancy` |
| `data/joint-and-last-survivor.csv` | `row_age`, `column_age`, `life_expectancy`, one line per cell |
| `data/joint-and-last-survivor-wide.csv` | `age`, then one column per age 0 to 120 |
| `data/mortality-rates.csv` | `age`, `probability_of_death` |
| `data/exceptions.csv` | cells where the printed sources disagree |
| `data/rmd-tables.json` | all four tables and the source details in one file |

Age 120 means 120 and over. Values are the printed decimals, in years. In the JSON file the joint table is an array of
rows, `joint_and_last_survivor[row_age][column_age]`.

## Where the printed sources disagree

The data files keep what the regulation prints. These six cells are listed in `data/exceptions.csv`.

| Ages (row, column) | Regulation | Other value | What is going on |
|---|---|---|---|
| 90, 76 | 14.7 | 14.8 | IRS Publication 590-B (2025), Table II, differs |
| 112, 102 | 3.3 | 3.2 | same |
| 112, 103 | 3.2 | 3.1 | same |
| 112, 107 | 3.0 | 2.9 | same |
| 2, 5 | 88.5 | 88.6 | the regulation prints 88.6 in the mirror cell 5, 2 |
| 19, 35 | blank | 68.0 | the regulation prints 68.0 in the mirror cell 35, 19 |

Only the first one is likely to affect a real RMD: an owner of 90 with a spouse of 76. The functions read the joint
table from the row of the older person, which has neither the blank nor the 88.5.

The regulation also prints the mortality rates behind the tables, so the cells can be worked out again. Doing that
gives the regulation's number in all four Publication 590-B cells, 88.6 for ages 2 and 5, and 68.0 for ages 19 and 35.
It also gives every other printed cell of the joint table except 120 and 120, which the table sets at 1.0. One caveat:
the calculation adds a constant for the part of a year lived in the year of death, and the regulation does not state it.
The tests use 61/120. Only values between about 0.50833 and 0.50834 fit the table.

## Source and checks

- Source: eCFR text as of December 9, 2026, saved unchanged in `source/`. The address, date and SHA-256 hash are in
  `source/source.json`. The eCFR is kept current by the government, but the official legal edition is the printed CFR.
- `python scripts/build.py` writes everything in `data/` from that file. No number is typed by hand.
- The tests read the saved regulation again with a different parser and compare every cell. They repeat this with the
  Federal Register text of the 2020 rule (T.D. 9930, 85 FR 72472) and with Table II of Publication 590-B.
- They also check that the joint table is symmetric, that numbers never rise with age, that the Uniform Lifetime number
  equals the joint number for someone 10 years younger, and the recalculation described above.

```
python -m unittest discover -s tests
node --test
```

The numbers change only when the IRS amends the regulation. The current ones have applied since 2022. `python
scripts/fetch_source.py --check` compares the saved text with the live one. After a change, run the same script without
`--check`, then the build and the tests.

## Limits

- Not for distribution years before 2022, which used older tables.
- The functions are for account owners. Inherited accounts have their own rules (26 CFR 1.401(a)(9)-3 and -5), and the
  Single Life Table alone does not tell you which rule applies.
- `applicable_age` returns 73 for people born in 1959. The final regulation reserves that line; 73 is in the proposed
  regulation (REG-103529-23, 89 FR 58644).
- People still working may be able to delay RMDs from their current employer's plan. The functions do not know that.
- This is data, not tax or financial advice. The author is a software developer.

## Similar work

[rmd-uniform-lifetime](https://github.com/moshejs/rmd-uniform-lifetime) is a TypeScript package on npm with the same
three tables and more date logic. It documents the four Publication 590-B cells too, and its joint table matches this
one. Use it if you want an npm package. This repository is for people who want the numbers as files, in any language,
with the source text next to them.

## Licence

Code: [MIT](LICENSE). Data: the numbers are from a US federal regulation and are in the public domain in the United
States; anything added here is under [CC0 1.0](LICENSE-DATA).

Found a wrong number? Please open an issue with the cell and the source you compared it with.
