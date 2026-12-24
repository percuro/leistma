import type { CSSProperties } from 'react';
import { seriesStyle, type Series } from './series';

export interface Column {
  key: string;
  /** Below the column: "Dez", "63" */
  axis: string;
  /** The end of a longer word below it, left out where twelve do not fit side by side: "D" + "ez" */
  axisRest?: string;
  /** Above it; left out where it would repeat what the text beside the chart says */
  value?: string;
  /** The running month or year */
  now?: boolean;
  /** The column in words, for screen readers and on hovering: "Dezember 2026: Fixkosten 1.450 €" */
  words: string;
  parts: { value: number; series?: Series; quiet?: boolean }[];
  /** What it was to be: a dashed outline behind the column */
  target?: number;
}

/** Room in the stack for the 2 px between its parts */
const GAPS = '10px';

/**
 * Columns from one baseline, stacked by series. The marks are hidden from screen readers,
 * which get every column as a sentence instead.
 */
export function Columns({ columns, plot = '6rem', label }: { columns: Column[]; plot?: string; label: string }) {
  const max = Math.max(1, ...columns.flatMap((column) => [column.target ?? 0, column.parts.reduce((sum, part) => sum + part.value, 0)]));
  const style = { '--plot': plot, '--unit': `calc((${plot} - ${GAPS}) / ${max})` } as CSSProperties;
  return (
    <figure className="m-0">
      <ol className="columns" style={style} aria-label={label}>
        {columns.map((column) => (
          <li key={column.key} className={column.now ? 'now' : undefined} title={column.words}>
            <span className="sr-only">{column.words}</span>
            <span className="value" aria-hidden="true">{column.value}</span>
            <div className="stack" aria-hidden="true">
              {!!column.target && <i className="target" style={{ '--v': column.target } as CSSProperties} />}
              {column.parts.filter((part) => part.value > 0).map((part, index) => (
                <i
                  key={part.series ?? index}
                  className={part.quiet ? 'quiet' : part.series === 'other' ? 'other' : undefined}
                  style={{ ...(part.series && seriesStyle(part.series)), '--v': part.value } as CSSProperties}
                />
              ))}
            </div>
            <span className="axis" aria-hidden="true">{column.axis}{column.axisRest && <span className="rest">{column.axisRest}</span>}</span>
          </li>
        ))}
      </ol>
    </figure>
  );
}

/** What the colours stand for; the caller names only the series that are in the chart. */
export function Legend({ entries }: { entries: { series: Series; label: string }[] }) {
  return (
    <ul className="legend">
      {entries.map(({ series, label }) => (
        <li key={series}><i className={series === 'other' ? 'other' : undefined} style={seriesStyle(series)} />{label}</li>
      ))}
    </ul>
  );
}
