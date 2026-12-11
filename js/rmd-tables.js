/**
 * IRS life expectancy tables for required minimum distributions (RMDs). No dependencies.
 *
 * Works in any browser or runtime: pass in the parsed contents of data/rmd-tables.json.
 * In Node, import ./node.js instead, which loads the file for you.
 *
 * Ages are the ages reached on the birthday in the distribution year. Pass spouseAge only when the spouse is the
 * sole beneficiary of the account for the whole year. Covers account owners and distribution years from 2022 on; it
 * does not cover the rules for inherited accounts. Not tax advice.
 */
const TOP_AGE = 120; // the tables end at "120 and over"

function wholeAge(value, name) {
  if (!Number.isInteger(value) || value < 0) throw new RangeError(`${name} must be a whole number of years, 0 or more`);
  return Math.min(value, TOP_AGE);
}

export function createRmd(tables) {
  /** Single Life Table, 26 CFR 1.401(a)(9)-9(b). */
  const singleLife = (age) => tables.single_life[wholeAge(age, 'age')];

  /** Uniform Lifetime Table, 26 CFR 1.401(a)(9)-9(c). It starts at age 72. */
  function uniformLifetime(age) {
    const a = wholeAge(age, 'age');
    if (a < 72) throw new RangeError('the Uniform Lifetime Table starts at age 72');
    return tables.uniform_lifetime[a];
  }

  /**
   * Joint and Last Survivor Table, 26 CFR 1.401(a)(9)-9(d), in either order. Read from the row of the older person:
   * that half of the printed table has no blank or misprinted cell.
   */
  function jointAndLastSurvivor(age1, age2) {
    const a = wholeAge(age1, 'age1'), b = wholeAge(age2, 'age2');
    return tables.joint_and_last_survivor[Math.max(a, b)][Math.min(a, b)];
  }

  /** The number an owner divides by, 26 CFR 1.401(a)(9)-5(c). */
  function applicableDenominator(ownerAge, spouseAge) {
    const uniform = uniformLifetime(ownerAge);
    if (spouseAge !== undefined && spouseAge !== null) {
      wholeAge(spouseAge, 'spouseAge');
      if (ownerAge - spouseAge > 10) return jointAndLastSurvivor(ownerAge, spouseAge);
    }
    return uniform;
  }

  /** RMD in dollars, rounded to the cent. balance is the account balance on December 31 of the year before. */
  function rmd(balance, ownerAge, spouseAge) {
    if (typeof balance !== 'number' || !Number.isFinite(balance) || balance < 0) throw new RangeError('balance must be 0 or more');
    // Whole cents over whole tenths, so a half cent is never lost to binary fractions.
    const cents = Math.round(balance * 100), tenths = Math.round(applicableDenominator(ownerAge, spouseAge) * 10);
    return Math.floor((2 * cents * 10 + tenths) / (2 * tenths)) / 100;
  }

  /**
   * The age that starts RMDs, 26 CFR 1.401(a)(9)-2(b)(2), for people born in 1951 or later. The final regulation
   * reserves the line for people born in 1959; 73 is the age in the proposed regulation (REG-103529-23).
   */
  function applicableAge(birthYear) {
    if (!Number.isInteger(birthYear) || birthYear < 1951) {
      throw new RangeError('covers people born in 1951 or later; earlier birth years started under older rules');
    }
    return birthYear >= 1960 ? 75 : 73;
  }

  return { singleLife, uniformLifetime, jointAndLastSurvivor, applicableDenominator, rmd, applicableAge };
}
