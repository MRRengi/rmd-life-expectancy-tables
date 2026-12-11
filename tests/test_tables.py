"""Run: python -m unittest discover -s tests -v

The build reads the regulation with regular expressions. These tests read the saved sources again with a separate
parser (html.parser) and compare every cell, then check the tables against each other and against the mortality rates
the regulation says they were calculated from.
"""
import csv
import hashlib
import json
import math
import pathlib
import sys
import unittest
from decimal import Decimal
from html.parser import HTMLParser

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
import rmd_tables as R  # noqa: E402

SOURCE = json.loads((ROOT / "source/source.json").read_text(encoding="utf-8"))
AGES = range(121)


def read(name):
    with (ROOT / "data" / name).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


class Tables(HTMLParser):
    """Collects every table as a list of rows of cell texts. Names differ between the two sources."""

    def __init__(self, table, row, cells):
        super().__init__()
        self.names = table, row, cells
        self.out, self.cell = [], None

    def handle_starttag(self, tag, attrs):
        table, row, cells = self.names
        if tag == table:
            self.out.append([[]])
        elif self.out and tag == row:
            self.out[-1].append([])
        if self.out and tag in cells:
            self.close_cell()
            self.cell = ""

    def handle_startendtag(self, tag, attrs):
        if self.out and tag in self.names[2]:
            self.close_cell()
            self.out[-1][-1].append("")

    def handle_data(self, data):
        if self.cell is not None:
            self.cell += data

    def close_cell(self):
        if self.cell is not None:
            self.out[-1][-1].append(self.cell.strip())
            self.cell = None

    def handle_endtag(self, tag):
        if tag in self.names[2]:
            self.close_cell()


def number(text):
    return int(text.rstrip("+"))


def parse(path, names):
    """Returns the four tables of the section: single, uniform, joint, mortality."""
    parser = Tables(*names)
    parser.feed((ROOT / path).read_text(encoding="utf-8"))
    single, uniform, joint, mortality = {}, {}, {}, {}
    for table in parser.out:
        body = [r for r in table if r]
        if not body:
            continue
        head = body[0]
        if head[0] == "Ages":
            for r in body[1:]:
                for column, value in zip(head[1:], r[1:]):
                    if column:
                        joint[number(r[0]), number(column)] = value
            continue
        target = {"Life expectancy": single, "Distribution period": uniform,
                  "Applicable denominator": uniform, "Probability of death": mortality}.get(head[1])
        if target is None:
            continue
        for r in body[1:]:
            for a, value in zip(r[0::2], r[1::2]):
                if a:
                    target[number(a)] = value
    return single, uniform, joint, mortality


ECFR = parse(SOURCE["regulation"]["file"], ("table", "tr", ("td", "th")))
FEDREG = parse(SOURCE["federal_register"]["file"], ("gpotable", "row", ("ent", "ched")))
SINGLE = {int(r["age"]): r["life_expectancy"] for r in read("single-life.csv")}
UNIFORM = {int(r["age"]): r["applicable_denominator"] for r in read("uniform-lifetime.csv")}
JOINT = {(int(r["row_age"]), int(r["column_age"])): r["life_expectancy"] for r in read("joint-and-last-survivor.csv")}
MORTALITY = {int(r["age"]): r["probability_of_death"] for r in read("mortality-rates.csv")}
EXCEPTIONS = {(int(r["row_age"]), int(r["column_age"])): r for r in read("exceptions.csv")}


class EveryCell(unittest.TestCase):
    def test_saved_sources_match_their_hashes(self):
        for part in SOURCE.values():
            self.assertEqual(hashlib.sha256((ROOT / part["file"]).read_bytes()).hexdigest(), part["sha256"], part["file"])

    def test_every_cell_equals_the_regulation(self):
        for ours, theirs in zip((SINGLE, UNIFORM, JOINT, MORTALITY), ECFR):
            self.assertEqual(ours, theirs)
        self.assertEqual((len(SINGLE), len(UNIFORM), len(JOINT), len(MORTALITY)), (121, 49, 121 * 121, 121))

    def test_every_cell_equals_the_federal_register(self):
        single, uniform, joint, mortality = FEDREG
        self.assertEqual((SINGLE, UNIFORM, MORTALITY), (single, uniform, mortality))
        self.assertEqual({k: v for k, v in JOINT.items() if v}, {k: v for k, v in joint.items() if v})

    def test_json_and_wide_csv_equal_the_long_csv(self):
        data = json.loads((ROOT / "data/rmd-tables.json").read_text(encoding="utf-8"), parse_float=str)
        self.assertEqual(data["single_life"], {str(a): v for a, v in SINGLE.items()})
        self.assertEqual(data["uniform_lifetime"], {str(a): v for a, v in UNIFORM.items()})
        self.assertEqual(data["mortality_rates"], {str(a): v for a, v in MORTALITY.items()})
        self.assertEqual({(a, b): v or "" for a, row in enumerate(data["joint_and_last_survivor"]) for b, v in enumerate(row)}, JOINT)
        wide = read("joint-and-last-survivor-wide.csv")
        self.assertEqual({(int(r["age"]), b): r[str(b)] for r in wide for b in AGES}, JOINT)
        self.assertEqual(data["meta"]["source_sha256"], SOURCE["regulation"]["sha256"])


class Structure(unittest.TestCase):
    def test_exceptions_are_exactly_these(self):
        self.assertEqual({k: (r["regulation_prints"], r["other_value"]) for k, r in EXCEPTIONS.items()}, {
            (2, 5): ("88.5", "88.6"), (19, 35): ("", "68.0"),
            (90, 76): ("14.7", "14.8"), (112, 102): ("3.3", "3.2"), (112, 103): ("3.2", "3.1"), (112, 107): ("3.0", "2.9")})

    def test_joint_table_is_symmetric(self):
        off = {tuple(sorted(k)) for k, v in JOINT.items() if v != JOINT[k[::-1]]}
        self.assertEqual(off, {(2, 5), (19, 35)})

    def test_numbers_never_rise_with_age(self):
        for table in (SINGLE, UNIFORM):
            values = [float(v) for _, v in sorted(table.items())]
            self.assertEqual(values, sorted(values, reverse=True))
        for a in AGES:
            row = [float(JOINT[a, b]) for b in AGES if (a, b) not in ((19, 35), (2, 5))]
            self.assertEqual(row, sorted(row, reverse=True), f"row {a}")

    def test_joint_is_never_below_either_single_life(self):
        for (a, b), v in JOINT.items():
            if v:
                self.assertGreaterEqual(float(v), max(float(SINGLE[a]), float(SINGLE[b])), (a, b))

    def test_uniform_equals_joint_with_someone_10_years_younger(self):
        for a, v in UNIFORM.items():
            self.assertEqual(v, JOINT[a, a - 10])

    def test_publication_590b_table_ii(self):
        with (ROOT / SOURCE["publication_590b"]["file"]).open(encoding="utf-8", newline="") as f:
            pub = {(int(r["row_age"]), int(r["column_age"])): r["life_expectancy"] for r in csv.DictReader(f)}
        self.assertEqual(len(pub), 5611)
        off = {k for k, v in pub.items() if v != JOINT[k]}
        self.assertEqual(off, {(90, 76), (112, 102), (112, 103), (112, 107)})


class Recomputed(unittest.TestCase):
    """Rebuild the tables from the mortality rates in paragraph (e).

    Life expectancy here is the sum of the chances of being alive after 1, 2, 3... years, plus a part-year constant,
    cut (not rounded) to one decimal. The regulation does not print the constant. Only values between about 0.50833
    and 0.50834 fit the joint table; 61/120 is in that range and is used here. Death is certain at 120.
    """
    CONSTANT = 61 / 120

    @classmethod
    def setUpClass(cls):
        q = [float(MORTALITY[a]) for a in AGES]
        q[120] = 1.0
        cls.alive = []
        for a in AGES:
            chain = [1.0]
            for x in range(a, 121):
                chain.append(chain[-1] * (1 - q[x]))
            cls.alive.append(chain[1:] + [0.0] * a)

    def tenths(self, a, b):
        total = sum(x + y - x * y for x, y in zip(self.alive[a], self.alive[b]))
        return math.floor((total + self.CONSTANT) * 10)

    def test_joint_table(self):
        off = {k for k, v in JOINT.items() if v and self.tenths(*k) != round(float(v) * 10)}
        # (2, 5) is a misprint in the regulation. At 120 and over the table shows 1.0, the smallest number it uses.
        self.assertEqual(off, {(2, 5), (120, 120)})

    def test_single_life_table(self):
        off = [a for a, v in SINGLE.items() if math.floor((sum(self.alive[a]) + self.CONSTANT) * 10) != round(float(v) * 10)]
        self.assertEqual(off, [120])

    def test_exceptions_are_settled_by_the_recomputed_number(self):
        for key, r in EXCEPTIONS.items():
            right = r["regulation_prints"] if "590-B" in r["kind"] else r["other_value"]
            self.assertEqual(self.tenths(*key), round(float(right) * 10), key)


class Function(unittest.TestCase):
    def test_irs_worked_examples(self):
        # Publication 590-B (2025): $100,000 at the end of 2025, owner turns 75 in 2026.
        self.assertEqual(R.applicable_denominator(75, 69), Decimal("24.6"))
        self.assertEqual(round(R.rmd(100000, 75, 69)), 4065)
        self.assertEqual(R.applicable_denominator(75, 64), Decimal("25.3"))
        self.assertEqual(round(R.rmd(100000, 75, 64)), 3953)

    def test_joint_table_starts_at_11_years(self):
        self.assertEqual(R.applicable_denominator(75, 65), R.uniform_lifetime(75))
        self.assertEqual(R.applicable_denominator(90, 76), Decimal("14.7"))
        self.assertEqual(R.joint_and_last_survivor(2, 5), Decimal("88.6"))
        self.assertEqual(R.joint_and_last_survivor(19, 35), Decimal("68.0"))
        self.assertEqual(R.applicable_denominator(130), Decimal("2.0"))

    def test_applicable_age(self):
        self.assertEqual([R.applicable_age(y) for y in (1951, 1958, 1959, 1960, 1970)], [73, 73, 73, 75, 75])

    def test_bad_input(self):
        for call in (lambda: R.rmd(-1, 75), lambda: R.rmd(float("nan"), 75), lambda: R.rmd(100, 71), lambda: R.rmd(100, 75.5),
                     lambda: R.single_life(-1), lambda: R.applicable_age(1950), lambda: R.rmd(100, 75, -3)):
            self.assertRaises(ValueError, call)


if __name__ == "__main__":
    unittest.main()
