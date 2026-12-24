import { describe, expect, it } from 'vitest';
import { createFormat } from './format';
import { readCents, writeCents } from './money';

describe('amounts as typed', () => {
  it.each([
    ['1234', 123400],
    ['1.234', 123400],
    ['1,234', 123400],
    ['1.234,56', 123456],
    ['1,234.56', 123456],
    ['39,9', 3990],
    ['39.90', 3990],
    ['0,05', 5],
    [' 12 €', 1200],
    ['-20', -2000],
    ['−20,50 €', -2050],
    ['1 234 567,89', 123456789],
    ['0', 0],
  ])('reads %s', (text, cents) => expect(readCents(text)).toBe(cents));

  it.each(['', '-', 'zwölf', '1,2345', '12,', '1.23.45', '1e5', '99999999999999'])('refuses "%s"', (text) =>
    expect(readCents(text)).toBeNull());

  it('reads back what it writes', () => {
    for (const lang of ['de', 'en'] as const) {
      for (const cents of [0, 5, 90, 12345, 100000, -2050, 123456789]) expect(readCents(writeCents(cents, lang))).toBe(cents);
    }
    expect(writeCents(123456, 'de')).toBe('1234,56');
    expect(writeCents(-2000, 'en')).toBe('-20');
  });
});

describe('amounts as shown', () => {
  it('has a real minus sign and the euro sign where the language puts it', () => {
    expect(createFormat('de').amount(-6435)).toBe('−64,35\u00a0€');
    expect(createFormat('de').euros(-6451)).toBe('−65\u00a0€');
    expect(createFormat('en').amount(-6435)).toBe('−€64.35');
    expect(createFormat('en').euros(111900)).toBe('€1,119');
  });

  it('has no minus before a zero', () => {
    expect(createFormat('de').euros(-20)).toBe('0\u00a0€');
    expect(createFormat('de').amount(0)).toBe('0,00\u00a0€');
  });
});
