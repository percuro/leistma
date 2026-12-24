import { describe, expect, it } from 'vitest';
import { isWorthSaying, percents, roughly } from './rounding';

describe('rounding', () => {
  it('rounds an estimate to ten euros', () => {
    expect(roughly(123_456)).toBe(123_000);
    expect(roughly(-1_500)).toBe(-1_000);
  });

  it('gives shares that add up to 100', () => {
    expect(percents([142_500, 109_600])).toEqual([57, 43]);
    expect(percents([1, 1, 1])).toEqual([34, 33, 33]);
    expect(percents([50, 50])).toEqual([50, 50]);
    expect(percents([0, 0])).toEqual([0, 0]);
  });

  it('does not name an amount that would read as zero euros', () => {
    expect([null, 0, 49, -49].some(isWorthSaying)).toBe(false);
    expect([50, -50, 1_200].every(isWorthSaying)).toBe(true);
  });
});
