import type { CSSProperties } from 'react';

/**
 * The colour of a part in a chart: --series-1 to -4, always taken in that order; 'other' is hatched
 * (design language, "Diagrammfarben").
 */
export type Series = 1 | 2 | 3 | 4 | 'other';

export const seriesStyle = (series: Series): CSSProperties | undefined =>
  series === 'other' ? undefined : ({ '--c': `var(--series-${series})` } as CSSProperties);
