import { TriangleAlertIcon } from 'lucide-react'
import { useEffect } from 'react'

import { CompanyMark } from '@/components/CompanyMark'
import { describeUpdated, formatPosted } from '@/lib/jobs'
import { cn } from '@/lib/utils'
import type { Job } from '@/types'

export type Filter = 'all' | 'remote' | 'week'

const FILTERS: { value: Filter; label: string }[] = [
  { value: 'all', label: 'All' },
  { value: 'remote', label: 'Remote' },
  { value: 'week', label: 'Posted this week' },
]

type Props = {
  jobs: Job[]
  selectedId: string | null
  onSelect: (id: string) => void
  filter: Filter
  onFilterChange: (filter: Filter) => void
  updatedAt: string | null
}

function UpdatedNote({ iso }: { iso: string }) {
  const { label, stale } = describeUpdated(iso)
  if (!stale) return <p className="mt-0.5 text-xs text-muted-foreground">Updated {label}</p>
  return (
    <p className="mt-2 flex items-start gap-1.5 rounded-md bg-amber-100 px-2 py-1.5 text-xs text-amber-900 dark:bg-amber-950 dark:text-amber-200">
      <TriangleAlertIcon className="mt-px size-3.5 shrink-0" />
      <span>
        Last updated {label}. The daily 9am run may have been missed, for example if your Mac was off. Ask Claude to
        run the pipeline.
      </span>
    </p>
  )
}

export function JobList({ jobs, selectedId, onSelect, filter, onFilterChange, updatedAt }: Props) {
  useEffect(() => {
    document.querySelector('[data-job-row][aria-current="true"]')?.scrollIntoView({ block: 'nearest' })
  }, [selectedId])

  return (
    <section className="flex min-h-0 flex-col border-r">
      <div className="border-b px-4 pt-4 pb-3">
        <div className="flex items-baseline justify-between">
          <h1 className="text-base font-medium">Today</h1>
          <span className="text-xs text-muted-foreground tabular-nums">
            {jobs.length} {jobs.length === 1 ? 'match' : 'matches'}
          </span>
        </div>
        {updatedAt && <UpdatedNote iso={updatedAt} />}
        <div className="mt-3 flex gap-1.5" role="group" aria-label="Filter jobs">
          {FILTERS.map(({ value, label }) => (
            <button
              key={value}
              type="button"
              onClick={() => onFilterChange(value)}
              aria-pressed={filter === value}
              className={cn(
                'rounded-md px-2.5 py-1 text-xs transition-colors',
                filter === value
                  ? 'bg-foreground text-background'
                  : 'bg-muted text-muted-foreground hover:text-foreground',
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      <ul className="min-h-0 flex-1 overflow-y-auto">
        {jobs.length === 0 ? (
          <li className="px-4 py-10 text-center text-sm text-muted-foreground">
            No jobs match this filter.
          </li>
        ) : (
          jobs.map((job) => (
            <li key={job.id}>
              <button
                type="button"
                data-job-row
                onClick={() => onSelect(job.id)}
                aria-current={job.id === selectedId}
                className={cn(
                  'flex w-full items-start gap-3 border-b px-4 py-3 text-left transition-colors',
                  job.id === selectedId ? 'bg-accent' : 'hover:bg-accent/50',
                )}
              >
                <CompanyMark company={job.company} />
                <div className="min-w-0 flex-1">
                  <p className="text-sm leading-snug font-medium">{job.title}</p>
                  <p className="mt-0.5 truncate text-xs text-muted-foreground">
                    {job.company} · {formatPosted(job)}
                    {job.change === 'new' && <span className="text-emerald-600 dark:text-emerald-400"> · new</span>}
                  </p>
                </div>
                <span className="pt-0.5 text-xs font-medium text-muted-foreground tabular-nums">
                  {job.funnel_rank === null ? '—' : Math.round(job.funnel_rank)}
                </span>
              </button>
            </li>
          ))
        )}
      </ul>
    </section>
  )
}
