"""IRS life expectancy tables for required minimum distributions (RMDs). Standard library only.

    from rmd_tables import rmd, applicable_denominator
    rmd(100000, 75)                  # Decimal('4065.04'), Uniform Lifetime Table, 24.6
    rmd(100000, 75, spouse_age=64)   # Decimal('3952.57'), Joint and Last Survivor Table, 25.3

Ages are the ages reached on the birthday in the distribution year. Pass spouse_age only when the spouse is the sole
beneficiary of the account for the whole year. Covers account owners and distribution years from 2022 on; it does not
cover the rules for inherited accounts. Not tax advice.
"""
import json
import pathlib
from decimal import ROUND_HALF_UP, Decimal

_FILE = pathlib.Path(__file__).resolve().parent.parent / "data" / "rmd-tables.json"
TABLES = json.loads(_FILE.read_text(encoding="utf-8"), parse_float=Decimal)
TOP_AGE = 120   # the tables end at "120 and over"


def _age(value, name):
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise ValueError(f"{name} must be a whole number of years, 0 or more")
    return min(value, TOP_AGE)


def single_life(age):
    """Single Life Table, 26 CFR 1.401(a)(9)-9(b)."""
    return TABLES["single_life"][str(_age(age, "age"))]


def uniform_lifetime(age):
    """Uniform Lifetime Table, 26 CFR 1.401(a)(9)-9(c). It starts at age 72."""
    age = _age(age, "age")
    if age < 72:
        raise ValueError("the Uniform Lifetime Table starts at age 72")
    return TABLES["uniform_lifetime"][str(age)]


def joint_and_last_survivor(age_1, age_2):
    """Joint and Last Survivor Table, 26 CFR 1.401(a)(9)-9(d), in either order.

    Read from the row of the older person. That half of the printed table has no blank or misprinted cell.
    """
    older, younger = sorted((_age(age_1, "age_1"), _age(age_2, "age_2")), reverse=True)
    return TABLES["joint_and_last_survivor"][older][younger]


def applicable_denominator(owner_age, spouse_age=None):
    """The number an owner divides by, 26 CFR 1.401(a)(9)-5(c).

    The joint table applies when the spouse is the sole beneficiary and more than 10 years younger.
    """
    uniform = uniform_lifetime(owner_age)
    if spouse_age is not None:
        _age(spouse_age, "spouse_age")
        if owner_age - spouse_age > 10:
            return joint_and_last_survivor(owner_age, spouse_age)
    return uniform


def rmd(balance, owner_age, spouse_age=None):
    """RMD in dollars, rounded to the cent. balance is the account balance on December 31 of the year before."""
    balance = Decimal(str(balance))
    if not balance.is_finite() or balance < 0:
        raise ValueError("balance must be 0 or more")
    return (balance / applicable_denominator(owner_age, spouse_age)).quantize(Decimal("0.01"), ROUND_HALF_UP)


def applicable_age(birth_year):
    """The age that starts RMDs, 26 CFR 1.401(a)(9)-2(b)(2), for people born in 1951 or later.

    The final regulation reserves the line for people born in 1959; 73 is the age in the proposed regulation
    (REG-103529-23, 89 FR 58644, July 19, 2024).
    """
    if isinstance(birth_year, bool) or not isinstance(birth_year, int) or birth_year < 1951:
        raise ValueError("covers people born in 1951 or later; earlier birth years started under older rules")
    return 75 if birth_year >= 1960 else 73
