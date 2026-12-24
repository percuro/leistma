import type { Language } from './format';

/** Numbers as people type them: "24,5123" or "24.5123" in whole parts of `scale`; null for anything else. */
export function readScaled(text: string, scale: number): number | null {
  const plain = text.replace(/[\s\u00a0\u202f%]/g, '').replace(',', '.');
  if (!/^\d+(\.\d+)?$/.test(plain)) return null;
  const value = Math.round(Number(plain) * scale);
  return Number.isSafeInteger(value) ? value : null;
}

/** To edit: "24,5123", without zeros at the end. */
export const writeScaled = (value: number, scale: number, lang: Language): string => String(value / scale).replace('.', lang === 'de' ? ',' : '.');

/** Hundredths of a percent */
export const PERCENT = 100;
/** Ten-thousandths of a pension point, as the letter names them */
export const POINT = 10_000;
