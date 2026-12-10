import { ChevronDownIcon, ExternalLinkIcon, FileTextIcon, SparklesIcon } from 'lucide-react'
import { toast } from 'sonner'

import { CompanyMark } from '@/components/CompanyMark'
import { RankBreakdown } from '@/components/RankBreakdown'
import { Badge } from '@/components/ui/badge'
import { Button } from '@/components/ui/button'
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuTrigger,
} from '@/components/ui/dropdown-menu'
import { formatPosted, resumeLabel } from '@/lib/jobs'
import type { Job } from '@/types'

async function copyRequest(text: string) {
  try {
    await navigator.clipboard.writeText(text)
    toast.success('Copied. Paste it into Claude.')
  } catch {
    toast.error("Couldn't copy. Your browser blocked clipboard access.")
  }
}

export function JobDetail({ job }: { job: Job }) {
  const facts = [
    job.department && ['Team', job.department],
    job.best_resume && ['Best resume', resumeLabel(job.best_resume)],
    job.age_days !== null && ['First seen', job.age_days === 0 ? 'today' : `${job.age_days} days ago`],
    job.repost_count ? ['Reposted', `${job.repost_count} times`] : null,
  ].filter(Boolean) as [string, string][]

  return (
    <article key={job.id} className="animate-in fade-in-0 slide-in-from-bottom-1 duration-300">
      <header className="flex items-start gap-3">
        <CompanyMark company={job.company} className="size-11 text-base" />
        <div className="min-w-0">
          <h2 className="text-xl leading-tight font-medium">{job.title}</h2>
          <p className="mt-1 text-sm text-muted-foreground">
            {job.company} · {job.location ?? 'location unknown'} · posted {formatPosted(job)}
          </p>
        </div>
      </header>

      <div className="mt-5 flex gap-2">
        <Button asChild>
          <a href={job.url} target="_blank" rel="noreferrer">
            Open posting <ExternalLinkIcon data-icon="inline-end" />
          </a>
        </Button>
        <DropdownMenu>
          <DropdownMenuTrigger asChild>
            <Button variant="outline">
              <SparklesIcon data-icon="inline-start" /> Ask Claude <ChevronDownIcon data-icon="inline-end" />
            </Button>
          </DropdownMenuTrigger>
          <DropdownMenuContent align="start" className="w-64">
            <DropdownMenuItem
              onSelect={() =>
                copyRequest(`Please give a Job Score for "${job.title}" at ${job.company} (pending job ${job.id}).`)
              }
            >
              Copy request to score this job
            </DropdownMenuItem>
            <DropdownMenuItem
              onSelect={() =>
                copyRequest(`Help me tailor my resume for "${job.title}" at ${job.company} (pending job ${job.id}).`)
              }
            >
              Copy request to tailor my resume
            </DropdownMenuItem>
          </DropdownMenuContent>
        </DropdownMenu>
      </div>

      {job.score && (
        <section className="mt-8 rounded-xl border p-4">
          <div className="flex items-center justify-between">
            <h3 className="text-sm font-medium">Job Score</h3>
            <Badge variant={job.score.recommendation === 'Strong' ? 'default' : 'secondary'}>
              {job.score.recommendation}
            </Badge>
          </div>
          <p className="mt-2 text-3xl font-medium tabular-nums">{job.score.job_score ?? '—'}</p>
          {job.score.notes && job.score.notes.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-4 text-sm text-muted-foreground">
              {job.score.notes.map((note) => (
                <li key={note}>{note}</li>
              ))}
            </ul>
          )}
        </section>
      )}

      <section className="mt-8">
        <div className="mb-3 flex items-baseline justify-between">
          <h3 className="text-sm font-medium">Why it ranked</h3>
          <span className="text-2xl font-medium tabular-nums">
            {job.funnel_rank === null ? '—' : Math.round(job.funnel_rank * 10) / 10}
          </span>
        </div>
        <RankBreakdown parts={job.rank_parts} total={job.funnel_rank} />
        {!job.score && (
          <p className="mt-3 text-xs text-muted-foreground">
            A free, code-only ranking. It hasn't been checked against your pay floor or must-haves; that's what a Job
            Score does.
          </p>
        )}
      </section>

      {facts.length > 0 && (
        <dl className="mt-8 grid grid-cols-[auto_1fr] gap-x-6 gap-y-2 text-sm">
          {facts.map(([label, value]) => (
            <div key={label} className="contents">
              <dt className="text-muted-foreground">{label}</dt>
              <dd className="flex items-center gap-1.5">
                {label === 'Best resume' && <FileTextIcon className="size-3.5 text-muted-foreground" />}
                {value}
              </dd>
            </div>
          ))}
        </dl>
      )}
    </article>
  )
}
