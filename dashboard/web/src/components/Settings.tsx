import { ArrowDownIcon, ArrowUpIcon, LockIcon, PlusIcon, XIcon } from 'lucide-react'
import { type ReactNode, useEffect, useState } from 'react'
import { toast } from 'sonner'

import { Button } from '@/components/ui/button'
import { Input } from '@/components/ui/input'
import { Label } from '@/components/ui/label'
import { Switch } from '@/components/ui/switch'
import type { Profile } from '@/types'

const RANKING = 'Shapes the free ranking on the next pipeline run, and the Job Score.'
const SCORE_ONLY = 'Used when Claude calculates a Job Score.'

/** "$180K", "180,000" and "180000" all mean 180000; blank means not set. */
function parseSalary(text: string): number | null | 'invalid' {
  if (!text.trim()) return null
  // Commas only as thousands separators, so "120,000$185k" can't become 120 billion.
  const match = text.trim().match(/^\$?\s*(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?\s*(k?)$/i)
  if (!match) return 'invalid'
  const amount = Number(match[1].replace(/,/g, '') + (match[2] ?? ''))
  return Math.round(amount * (match[3] ? 1000 : 1))
}

function ListEditor({
  id,
  items,
  onChange,
  placeholder,
  ordered = false,
}: {
  id: string
  items: string[]
  onChange: (items: string[]) => void
  placeholder: string
  ordered?: boolean
}) {
  const [draft, setDraft] = useState('')

  const add = () => {
    if (!draft.trim()) return
    onChange([...items, draft.trim()])
    setDraft('')
  }
  const move = (from: number, to: number) => {
    const next = [...items]
    next.splice(to, 0, next.splice(from, 1)[0])
    onChange(next)
  }

  return (
    <div className="flex flex-col gap-1.5">
      {items.map((item, index) => (
        <div key={index} className="group flex items-center gap-1.5">
          {ordered && (
            <span className="w-5 shrink-0 text-right text-xs text-muted-foreground tabular-nums">{index + 1}.</span>
          )}
          <Input
            value={item}
            aria-label={`${placeholder} ${index + 1}`}
            onChange={(event) => onChange(items.map((old, i) => (i === index ? event.target.value : old)))}
          />
          {ordered && (
            <>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label="Move up"
                disabled={index === 0}
                onClick={() => move(index, index - 1)}
              >
                <ArrowUpIcon />
              </Button>
              <Button
                variant="ghost"
                size="icon-sm"
                aria-label="Move down"
                disabled={index === items.length - 1}
                onClick={() => move(index, index + 1)}
              >
                <ArrowDownIcon />
              </Button>
            </>
          )}
          <Button
            variant="ghost"
            size="icon-sm"
            aria-label={`Remove ${item || 'this entry'}`}
            onClick={() => onChange(items.filter((_, i) => i !== index))}
          >
            <XIcon />
          </Button>
        </div>
      ))}
      <div className="flex items-center gap-1.5">
        {ordered && <span className="w-5 shrink-0" />}
        <Input
          id={id}
          value={draft}
          placeholder={`Add ${placeholder.toLowerCase()}…`}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === 'Enter') {
              event.preventDefault()
              add()
            }
          }}
        />
        <Button variant="outline" size="sm" onClick={add} disabled={!draft.trim()}>
          <PlusIcon /> Add
        </Button>
      </div>
    </div>
  )
}

function SalaryInput({ value, onChange }: { value: number | null; onChange: (value: number | null) => void }) {
  const format = (amount: number | null) => (amount === null ? '' : amount.toLocaleString('en-US'))
  const [text, setText] = useState(format(value))
  const [editing, setEditing] = useState(false)
  const parsed = parseSalary(text)

  // Follow outside changes (loading, Discard) unless you're mid-edit.
  useEffect(() => {
    if (!editing) setText(format(value))
  }, [value, editing])

  return (
    <div>
      <div className="relative max-w-48">
        <span className="pointer-events-none absolute top-1/2 left-2.5 -translate-y-1/2 text-sm text-muted-foreground">
          $
        </span>
        <Input
          id="comp_floor_usd"
          inputMode="numeric"
          className="pl-6 tabular-nums"
          placeholder="180,000"
          value={text}
          aria-invalid={parsed === 'invalid'}
          onFocus={() => setEditing(true)}
          onBlur={() => setEditing(false)}
          onChange={(event) => {
            setText(event.target.value)
            const next = parseSalary(event.target.value)
            if (next !== 'invalid') onChange(next)
          }}
        />
      </div>
      {typeof parsed === 'number' && parsed > 0 && parsed < 1000 && (
        <p className="mt-1.5 text-xs text-amber-700 dark:text-amber-400">
          That's ${parsed} a year. Did you mean {parsed}K?
        </p>
      )}
      {parsed === 'invalid' && (
        <p className="mt-1.5 text-xs text-destructive">Type a yearly amount like 180000 or 180K. This isn't saved until it's a number.</p>
      )}
    </div>
  )
}

function Field({ label, htmlFor, hint, children }: { label: string; htmlFor: string; hint: string; children: ReactNode }) {
  return (
    <div className="grid gap-x-8 gap-y-2 py-5 sm:grid-cols-[220px_1fr]">
      <div>
        <Label htmlFor={htmlFor}>{label}</Label>
        <p className="mt-1.5 text-xs leading-relaxed text-muted-foreground">{hint}</p>
      </div>
      <div>{children}</div>
    </div>
  )
}

function Section({ title, children }: { title: string; children: ReactNode }) {
  return (
    <section className="mt-8">
      <h2 className="text-xs font-medium tracking-wide text-muted-foreground uppercase">{title}</h2>
      <div className="mt-1 divide-y border-y">{children}</div>
    </section>
  )
}

export function Settings() {
  const [saved, setSaved] = useState<Profile | null>(null)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [loadFailed, setLoadFailed] = useState(false)
  const [saving, setSaving] = useState(false)

  useEffect(() => {
    fetch('/api/profile')
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        return response.json()
      })
      .then((data: Profile) => {
        setSaved(data)
        setProfile(data)
      })
      .catch(() => setLoadFailed(true))
  }, [])

  const dirty = profile !== null && JSON.stringify(profile) !== JSON.stringify(saved)

  useEffect(() => {
    if (!dirty) return
    const warn = (event: BeforeUnloadEvent) => event.preventDefault()
    window.addEventListener('beforeunload', warn)
    return () => window.removeEventListener('beforeunload', warn)
  }, [dirty])

  if (loadFailed) return <p className="text-sm text-muted-foreground">Couldn't load your preferences. Is the server running?</p>
  if (!profile) return <p className="text-sm text-muted-foreground">Loading your preferences…</p>

  const set = <K extends keyof Profile>(key: K, value: Profile[K]) => setProfile({ ...profile, [key]: value })
  const setLocations = (key: 'ranked' | 'exclude', value: string[]) =>
    setProfile({ ...profile, locations: { ...profile.locations, [key]: value } })

  const save = async () => {
    setSaving(true)
    try {
      const response = await fetch('/api/profile', {
        method: 'PUT',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(profile),
      })
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      const stored: Profile = await response.json()
      setSaved(stored)
      setProfile(stored)
      toast.success('Preferences saved')
    } catch {
      toast.error("Couldn't save. Your changes are still here; try again.")
    } finally {
      setSaving(false)
    }
  }

  return (
    <div className="pb-24">
      <div className="flex items-start justify-between gap-4">
        <div>
          <h1 className="text-xl font-semibold">Settings</h1>
          <p className="mt-1 flex items-center gap-1.5 text-sm text-muted-foreground">
            <LockIcon className="size-3.5" />
            Saved in profile.yaml on this Mac. It's private and never committed to git.
          </p>
        </div>
      </div>

      <Section title="About you">
        <Field label="Your name" htmlFor="name" hint="Used when Claude helps with applications.">
          <Input id="name" value={profile.name} onChange={(event) => set('name', event.target.value)} />
        </Field>
      </Section>

      <Section title="The work you want">
        <Field label="Job titles" htmlFor="target_titles" hint={`${RANKING} Titles sharing more words in a row rank higher.`}>
          <ListEditor
            id="target_titles"
            items={profile.target_titles}
            onChange={(items) => set('target_titles', items)}
            placeholder="Job title"
          />
        </Field>
        <Field label="Seniority levels" htmlFor="seniority_levels" hint={SCORE_ONLY}>
          <ListEditor
            id="seniority_levels"
            items={profile.seniority_levels}
            onChange={(items) => set('seniority_levels', items)}
            placeholder="Level"
          />
        </Field>
        <Field label="Industries or areas" htmlFor="industries_or_lanes" hint={SCORE_ONLY}>
          <ListEditor
            id="industries_or_lanes"
            items={profile.industries_or_lanes}
            onChange={(items) => set('industries_or_lanes', items)}
            placeholder="Industry or area"
          />
        </Field>
      </Section>

      <Section title="Where">
        <Field
          label="Locations, best first"
          htmlFor="locations_ranked"
          hint={`${RANKING} Earlier entries earn more location points. A job matching none still appears.`}
        >
          <ListEditor
            id="locations_ranked"
            items={profile.locations.ranked}
            onChange={(items) => setLocations('ranked', items)}
            placeholder="Location"
            ordered
          />
        </Field>
        <Field
          label="Never consider"
          htmlFor="locations_exclude"
          hint="When Claude scores jobs, ones matching these are hidden instead of scored. Keep this list short."
        >
          <ListEditor
            id="locations_exclude"
            items={profile.locations.exclude}
            onChange={(items) => setLocations('exclude', items)}
            placeholder="Situation"
          />
        </Field>
      </Section>

      <Section title="Pay and requirements">
        <Field label="Lowest yearly salary" htmlFor="comp_floor_usd" hint={`${SCORE_ONLY} US dollars. Leave blank if you're not sure.`}>
          <SalaryInput value={profile.comp_floor_usd} onChange={(value) => set('comp_floor_usd', value)} />
        </Field>
        <Field
          label="Visa sponsorship"
          htmlFor="needs_visa_sponsorship"
          hint="When on, jobs that say they don't sponsor visas are marked Skip."
        >
          <div className="flex items-center gap-2.5">
            <Switch
              id="needs_visa_sponsorship"
              checked={profile.needs_visa_sponsorship}
              onCheckedChange={(checked) => set('needs_visa_sponsorship', checked)}
            />
            <Label htmlFor="needs_visa_sponsorship" className="font-normal">
              I need an employer to sponsor my work visa
            </Label>
          </div>
        </Field>
        <Field label="Must-haves" htmlFor="must_haves" hint={SCORE_ONLY}>
          <ListEditor
            id="must_haves"
            items={profile.must_haves}
            onChange={(items) => set('must_haves', items)}
            placeholder="Must-have"
          />
        </Field>
        <Field label="Dealbreakers" htmlFor="dealbreakers" hint="A job matching any of these is marked Skip when Claude scores it.">
          <ListEditor
            id="dealbreakers"
            items={profile.dealbreakers}
            onChange={(items) => set('dealbreakers', items)}
            placeholder="Dealbreaker"
          />
        </Field>
      </Section>

      {dirty && (
        <div className="fixed right-6 bottom-6 flex items-center gap-3 rounded-lg border bg-background py-2 pr-2 pl-4 shadow-lg animate-in fade-in-0 slide-in-from-bottom-2">
          <span className="text-sm">You have unsaved changes</span>
          <Button variant="ghost" size="sm" onClick={() => setProfile(saved)} disabled={saving}>
            Discard
          </Button>
          <Button size="sm" onClick={save} disabled={saving}>
            {saving ? 'Saving…' : 'Save'}
          </Button>
        </div>
      )}
    </div>
  )
}
