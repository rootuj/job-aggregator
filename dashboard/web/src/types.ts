export type RankParts = {
  fit_quotient: number
  title_match: number
  location: number
}

export type JobScore = {
  job_score: number | null
  recommendation: string
  criteria_known?: string
  work_mode?: string
  overrides?: string[]
  notes?: string[]
}

export type Job = {
  id: string
  company: string
  title: string
  url: string
  location: string | null
  department: string | null
  posted_date: string
  age_days: number | null
  change: string | null
  repost_count: number | null
  fit_quotient: number | null
  funnel_rank: number | null
  rank_parts: RankParts | null
  best_resume: string | null
  score: JobScore | null
}

// The profile.yaml fields the Settings screen edits (GET/PUT /api/profile).
export type Profile = {
  name: string
  target_titles: string[]
  seniority_levels: string[]
  industries_or_lanes: string[]
  locations: { ranked: string[]; exclude: string[] }
  needs_visa_sponsorship: boolean
  comp_floor_usd: number | null
  must_haves: string[]
  dealbreakers: string[]
}
