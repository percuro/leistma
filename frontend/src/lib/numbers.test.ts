import { describe, expect, it } from 'vitest';
import { PERCENT, POINT, readScaled, writeScaled } from './numbers';

describe('readScaled', () => {
  it('reads points and percents with a comma or a point', () => {
    expect(readScaled('24,5123', POINT)).toBe(245123);
    expect(readScaled('24.5123', POINT)).toBe(245123);
    expect(readScaled(' 3,5 % ', PERCENT)).toBe(350);
    expect(readScaled('2', PERCENT)).toBe(200);
    expect(readScaled('0', PERCENT)).toBe(0);
  });

  it('refuses what is no such number', () => {
    for (const text of ['', '-1', '1,2,3', 'zwei', '1.234,5']) expect(readScaled(text, PERCENT)).toBeNull();
  });
});

describe('writeScaled', () => {
  it('writes what readScaled reads again', () => {
    expect(writeScaled(245123, POINT, 'de')).toBe('24,5123');
    expect(writeScaled(200, PERCENT, 'de')).toBe('2');
    expect(writeScaled(350, PERCENT, 'en')).toBe('3.5');
    for (const value of [1, 99, 245123, 1_499_999]) expect(readScaled(writeScaled(value, POINT, 'de'), POINT)).toBe(value);
  });
});
