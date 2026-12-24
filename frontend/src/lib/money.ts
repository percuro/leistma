/** Amounts as people type them. */

const LARGEST = 10 ** 12;

/**
 * "1.234,56", "1,234.56", "39,9" or "-20 €" in cents; null for anything else. The last separator with
 * one or two digits behind it is the decimal one, whatever the language: phones offer only one of them.
 */
export function readCents(text: string): number | null {
  const plain = text.replace(/[\s\u00a0\u202f€'’]/g, '').replace(/^[−–]/, '-');
  const found = /^([-+]?)(\d+(?:[.,]\d{3})*|\d{1,3}(?:[.,]\d{3})+)(?:[.,](\d{1,2}))?$/.exec(plain);
  if (!found) return null;
  const cents = Number(found[2].replace(/[.,]/g, '')) * 100 + Number((found[3] ?? '').padEnd(2, '0'));
  if (cents > LARGEST) return null;
  return found[1] === '-' && cents ? -cents : cents;
}

/** An amount to edit: "1234,56", without separators or a sign for the currency. */
export function writeCents(cents: number, lang: 'de' | 'en'): string {
  const [euros, rest] = [Math.trunc(Math.abs(cents) / 100), Math.abs(cents) % 100];
  const text = rest ? `${euros}${lang === 'de' ? ',' : '.'}${String(rest).padStart(2, '0')}` : String(euros);
  return cents < 0 ? `-${text}` : text;
}
