import type { Job } from '@/types'

export function isRemote(job: Job): boolean {
  return (job.location ?? '').toLowerCase().includes('remote')
}

function postedDate(job: Job): Date | null {
  const date = new Date(`${job.posted_date}T00:00:00`)
  return Number.isNaN(date.getTime()) ? null : date
}

export function postedWithinDays(job: Job, days: number): boolean {
  const date = postedDate(job)
  return date !== null && Date.now() - date.getTime() <= days * 86_400_000
}

export function formatPosted(job: Job): string {
  const date = postedDate(job)
  if (!date) return 'date unknown'
  const days = Math.floor((Date.now() - date.getTime()) / 86_400_000)
  if (days <= 0) return 'today'
  if (days === 1) return 'yesterday'
  if (days < 7) return `${days} days ago`
  const sameYear = date.getFullYear() === new Date().getFullYear()
  return date.toLocaleDateString(undefined, { month: 'short', day: 'numeric', year: sameYear ? undefined : 'numeric' })
}

// The pipeline runs daily at 9am; an hour of slack covers the run itself.
const STALE_AFTER_HOURS = 25

export function describeUpdated(iso: string): { label: string; stale: boolean } {
  const updated = new Date(iso)
  const now = new Date()
  const yesterday = new Date(now)
  yesterday.setDate(now.getDate() - 1)
  const time = updated.toLocaleTimeString(undefined, { hour: 'numeric', minute: '2-digit' })

  let label = updated.toLocaleDateString(undefined, { month: 'short', day: 'numeric' })
  if (updated.toDateString() === now.toDateString()) label = `today at ${time}`
  else if (updated.toDateString() === yesterday.toDateString()) label = `yesterday at ${time}`

  return { label, stale: (now.getTime() - updated.getTime()) / 3_600_000 > STALE_AFTER_HOURS }
}

export function resumeLabel(fileName: string): string {
  return fileName.replace(/\.(md|txt|pdf|docx?)$/i, '').replace(/_/g, ' ')
}

const COMPANY_COLORS = [
  'bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300',
  'bg-violet-100 text-violet-800 dark:bg-violet-950 dark:text-violet-300',
  'bg-orange-100 text-orange-800 dark:bg-orange-950 dark:text-orange-300',
  'bg-sky-100 text-sky-800 dark:bg-sky-950 dark:text-sky-300',
  'bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300',
  'bg-amber-100 text-amber-800 dark:bg-amber-950 dark:text-amber-300',
]

export function companyColor(company: string): string {
  let hash = 0
  for (const char of company) hash = (hash * 31 + char.charCodeAt(0)) >>> 0
  return COMPANY_COLORS[hash % COMPANY_COLORS.length]
}
