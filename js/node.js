import { readFileSync } from 'node:fs';
import { createRmd } from './rmd-tables.js';

export const tables = JSON.parse(readFileSync(new URL('../data/rmd-tables.json', import.meta.url), 'utf8'));
export const { singleLife, uniformLifetime, jointAndLastSurvivor, applicableDenominator, rmd, applicableAge } = createRmd(tables);
export { createRmd };
