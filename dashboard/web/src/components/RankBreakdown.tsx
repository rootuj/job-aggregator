import type { RankParts } from '@/types'

const PARTS = [
  { key: 'fit_quotient', label: 'Resume word match (Fit Quotient)', color: 'bg-emerald-500' },
  { key: 'title_match', label: 'Title match, words in a row × 15', color: 'bg-violet-500' },
  { key: 'location', label: 'Location preference bonus', color: 'bg-amber-400' },
] as const

export function RankBreakdown({ parts, total }: { parts: RankParts | null; total: number | null }) {
  if (!parts || !total) {
    return (
      <p className="text-sm text-muted-foreground">
        The breakdown appears after the next pipeline run.
      </p>
    )
  }

  return (
    <div>
      <div className="flex h-2 gap-0.5 overflow-hidden rounded-full">
        {PARTS.map(({ key, color }) =>
          parts[key] > 0 ? (
            <div
              key={key}
              className={`${color} transition-[width] duration-500`}
              style={{ width: `${(parts[key] / total) * 100}%` }}
            />
          ) : null,
        )}
      </div>
      <dl className="mt-3 grid grid-cols-[auto_1fr_auto] items-center gap-x-2 gap-y-1.5 text-sm">
        {PARTS.map(({ key, label, color }) => (
          <div key={key} className="contents">
            <span className={`size-2 rounded-full ${color}`} />
            <dt className="text-muted-foreground">{label}</dt>
            <dd className="text-right tabular-nums">{Math.round(parts[key] * 10) / 10}</dd>
          </div>
        ))}
      </dl>
    </div>
  )
}
