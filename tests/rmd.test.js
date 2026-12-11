// Run: node --test
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { test } from 'node:test';
import { applicableAge, applicableDenominator, jointAndLastSurvivor, rmd, singleLife, uniformLifetime } from '../js/node.js';

const csv = (name) => readFileSync(new URL(`../data/${name}`, import.meta.url), 'utf8').trim().split('\n').slice(1).map((l) => l.split(','));

test('lookups return every number in the CSV files', () => {
  for (const [a, v] of csv('single-life.csv')) assert.equal(singleLife(+a), +v);
  for (const [a, v] of csv('uniform-lifetime.csv')) assert.equal(uniformLifetime(+a), +v);
  let cells = 0;
  for (const [a, b, v] of csv('joint-and-last-survivor.csv')) {
    if (+b > +a) continue;
    assert.equal(jointAndLastSurvivor(+a, +b), +v);
    assert.equal(jointAndLastSurvivor(+b, +a), +v);
    cells += 1;
  }
  assert.equal(cells, 7381);
});

test('worked examples in IRS Publication 590-B (2025)', () => {
  assert.equal(applicableDenominator(75, 69), 24.6);
  assert.equal(Math.round(rmd(100000, 75, 69)), 4065);
  assert.equal(applicableDenominator(75, 64), 25.3);
  assert.equal(Math.round(rmd(100000, 75, 64)), 3953);
});

test('table choice, start ages and rounding', () => {
  assert.equal(applicableDenominator(75, 65), 24.6);
  assert.equal(applicableDenominator(90, 76), 14.7);
  assert.equal(applicableDenominator(130), 2);
  assert.deepEqual([1951, 1958, 1959, 1960].map(applicableAge), [73, 73, 73, 75]);
  assert.equal(rmd(0.05, 120), 0.03); // 2.5 cents rounds up
});

test('bad input throws', () => {
  for (const call of [() => rmd(-1, 75), () => rmd(NaN, 75), () => rmd('100', 75), () => rmd(100, 71), () => rmd(100, 75.5),
    () => applicableAge(1950), () => rmd(100, 75, -3)]) assert.throws(call, RangeError);
});
