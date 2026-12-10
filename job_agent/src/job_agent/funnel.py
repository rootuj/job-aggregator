"""The Funnel: narrow raw fetched jobs down to the ones worth a full,
model-driven Job Score.

Two code-only stages, in order:
1. A cheap title pre-filter against profile.yaml's target_titles — cuts
   the list down using only data we already have (title/location), no
   extra network calls. This exists mainly to control cost: Workday's
   full job description costs one extra request PER job (see
   jobs.fetch_workday_description), so filtering by title FIRST avoids
   doing that for jobs that are obviously irrelevant.
2. Ranking: the top ~N candidates move on to Job Score, which the model
   computes itself from rubric.md — not here. Found live (NVIDIA... no,
   Stripe): ranking by Fit Quotient alone is a bad proxy for "worth
   scoring" — it has zero awareness of title precision or location, so
   an irrelevant "Head of AMER Startups (AI Sales)" (fit 31.6, shares
   only the generic word "Head" with target_titles) outranked 35+ of 42
   genuine, several explicitly remote, Product Manager roles (fit 12-30)
   and NONE of those 35+ survived the cutoff. The combined rank below
   blends Fit Quotient with title-match STRENGTH (word-overlap count,
   not just "shares one word") and a location-rank bonus, so a job
   matching your title and your #1 location can't be buried by one that
   merely shares a generic word and happens to score slightly higher on
   keyword overlap.

Full location EXCLUSION is still deliberately NOT done here. rubric.md's
own "Location rules" require judgment (e.g. telling whether a remote job
is actually restricted to a non-US country) that simple code can't
reliably make — that stays with the model, at Job Score time. The bonus
below is a rough ranking aid, not that final judgment.
"""

from __future__ import annotations

import re
from pathlib import Path

import httpx
import yaml

from job_agent.jobs import Job, fetch_workday_description
from job_agent.watchlist import Company

DEFAULT_PROFILE_PATH = Path(__file__).resolve().parent.parent.parent.parent / "profile.yaml"
DEFAULT_RESUMES_DIR = Path(__file__).resolve().parent.parent.parent.parent / "my-job-search" / "resumes"

_STOPWORDS = {
    "a", "an", "and", "as", "at", "be", "but", "by", "for", "from", "has", "have",
    "if", "in", "into", "is", "it", "not", "of", "on", "or", "our", "over", "per",
    "so", "than", "that", "the", "their", "then", "this", "to", "under", "we",
    "will", "with", "your", "you",
}


def _tokens(text: str) -> list[str]:
    """Significant words, in their original order — unlike _words, which
    throws order away. Needed to tell "product manager" (adjacent, a
    real phrase) from "product ... manager" (scattered, coincidental)."""
    tokens = re.findall(r"[a-z0-9]+", text.lower())
    return [t for t in tokens if t not in _STOPWORDS and len(t) > 1]


def _words(text: str) -> set[str]:
    return set(_tokens(text))


def _longest_common_run(a: list[str], b: list[str]) -> int:
    """Length of the longest contiguous run of words two ordered word
    sequences share (longest-common-substring, over whole words, not
    characters)."""
    if not a or not b:
        return 0
    best = 0
    table = [[0] * (len(b) + 1) for _ in range(len(a) + 1)]
    for i in range(1, len(a) + 1):
        for j in range(1, len(b) + 1):
            if a[i - 1] == b[j - 1]:
                table[i][j] = table[i - 1][j - 1] + 1
                best = max(best, table[i][j])
    return best


def title_matches(job_title: str, target_titles: list[str]) -> bool:
    """A job's title overlaps at least one meaningful word with any target title.

    Deliberately lenient: this is a cost-control pre-filter, not the real
    judgment call — missing a real match here is worse than fetching a
    few extra descriptions that turn out irrelevant.
    """
    job_words = _words(job_title)
    if not job_words:
        return True  # no title text to judge — don't silently drop it
    return any(job_words & _words(target) for target in target_titles)


def prefilter_by_title(jobs: list[Job], target_titles: list[str]) -> list[Job]:
    if not target_titles:
        return jobs  # an empty profile field means this filter doesn't apply
    return [job for job in jobs if title_matches(job.title, target_titles)]


def ensure_description(job: Job, company: Company, client: httpx.Client) -> Job:
    """Fill in `description` for a job that doesn't have one yet.

    Greenhouse/Lever/Ashby jobs already have it from the list fetch — this
    is a no-op for them. Only Workday jobs need the extra per-job request.
    """
    if job.description is not None:
        return job
    if job.ats != "workday":
        return job
    description = fetch_workday_description(job, company, client)
    return Job(**{**job.__dict__, "description": description})


def load_profile(path: Path = DEFAULT_PROFILE_PATH) -> dict:
    if not path.exists():
        raise FileNotFoundError(f"No profile at {path} — run setup first (see setup_questions.md)")
    return yaml.safe_load(path.read_text()) or {}


def load_resumes(resumes_dir: Path = DEFAULT_RESUMES_DIR) -> dict[str, set[str]]:
    """Each resume .md copy's significant words, keyed by filename.

    Kept per-resume (not pooled) so Fit Quotient can report which SPECIFIC
    resume fits a job best — step 8's "best-resume pick" — rather than a
    single score blended across every resume you have.
    """
    resumes: dict[str, set[str]] = {}
    for path in resumes_dir.glob("*.md"):
        text = path.read_text()
        lines = text.split("\n", 1)
        if lines[0].startswith("<!-- Copy of"):
            text = lines[1] if len(lines) > 1 else ""
        resumes[path.name] = _words(text)
    return resumes


def fit_quotient(resume_keywords: set[str], job: Job) -> float | None:
    """% of one resume's significant words that also appear in this job's
    description. None if there's no description to compare against."""
    if not job.description or not resume_keywords:
        return None
    job_words = _words(job.description)
    overlap = resume_keywords & job_words
    return round(100 * len(overlap) / len(resume_keywords), 1)


# Pronouns, auxiliaries, and job-posting boilerplate — scoped to
# missing_keywords only, kept separate from _STOPWORDS on purpose.
# _STOPWORDS is deliberately minimal because it also feeds fit_quotient
# and title matching, both already verified live against real jobs
# (see PLAN.md's step 8 Fit Quotient numbers) — widening it would shift
# those already-confirmed results. missing_keywords has no such history
# to protect, and without a much bigger filter it's unusably noisy: a
# real Stripe posting returned 215 "missing" words, most of them this
# kind of filler, before this list existed.
_MISSING_KEYWORDS_NOISE = {
    "about", "after", "again", "against", "all", "am", "any", "are",
    "because", "been", "before", "being", "below", "between", "both",
    "can", "could", "did", "do", "does", "doing", "down", "during",
    "each", "few", "further", "had", "has", "having", "he", "her",
    "here", "hers", "herself", "him", "himself", "his", "how", "i",
    "its", "itself", "just", "ll", "me", "more", "most", "must", "my",
    "myself", "no", "nor", "now", "off", "once", "only", "other",
    "ought", "ours", "ourselves", "out", "own", "re", "same", "she",
    "should", "some", "someone", "such", "them", "themselves", "there",
    "these", "they", "those", "through", "too", "up", "use", "using",
    "very", "was", "we", "were", "what", "when", "where", "which",
    "while", "who", "whom", "why", "would", "you",
    # structural boilerplate present in virtually every posting — never
    # itself a skill the person has or lacks
    "minimum", "preferred", "qualifications", "requirement",
    "requirements", "responsibilities",
}


def missing_keywords(resume_keywords: set[str], job: Job) -> set[str]:
    """Significant words in the job description that DON'T appear in a
    resume — the "build-a-resume-with-me" starting point (see CLAUDE.md's
    "Tailoring a resume for a specific job").

    This only flags words; it never implies the person has that
    experience. Whether any of them reflect something real is always the
    user's call to make, never invented or assumed here.
    """
    if not job.description:
        return set()
    return _words(job.description) - resume_keywords - _MISSING_KEYWORDS_NOISE


def missing_keywords_for_candidate(candidate: dict, resumes: dict[str, set[str]]) -> list[str]:
    """missing_keywords, but starting from one pending_scoring.json entry
    and its own best_resume pick, instead of a Job object and resume you
    already chose by hand. Empty if the candidate has no best_resume
    (e.g. no resumes matched it) or no description. Returns a sorted
    list, not a set, so it's stable to show or hand off directly.
    """
    best_resume = candidate.get("best_resume")
    if not best_resume:
        return []
    job = Job(
        external_id=candidate["external_id"],
        company=candidate["company"],
        ats=candidate["ats"],
        title=candidate["title"],
        location=candidate.get("location"),
        url=candidate["url"],
        department=candidate.get("department"),
        posted_at=candidate.get("posted_at"),
        description=candidate.get("description"),
    )
    return sorted(missing_keywords(resumes.get(best_resume, set()), job))


def best_fit_quotient(resumes: dict[str, set[str]], job: Job) -> tuple[str | None, float | None]:
    """Fit Quotient against every resume; returns whichever one fits best.

    (None, None) if there's no description or no resumes to compare.
    """
    best_resume: str | None = None
    best_score: float | None = None
    for name, keywords in resumes.items():
        score = fit_quotient(keywords, job)
        if score is not None and (best_score is None or score > best_score):
            best_resume, best_score = name, score
    return best_resume, best_score


def title_match_strength(job_title: str, target_titles: list[str]) -> int:
    """How many words IN A ROW ("product manager") a job's title shares
    with its best-matching target title — e.g. "Product Manager, Radar"
    shares the 2-word run "product manager" with "Principal Product
    Manager". A run of length 1 counts as no match (0): a single shared
    word like "manager" or "product" is too generic to mean anything —
    sales, marketing, operations, and customer-success managers all
    share the word "manager" with "Principal Product Manager" without
    being product management roles. Found live: the previous
    bag-of-words version (any shared words, regardless of order) let
    "Sales Manager, Product- Fraud & Risk" and "Manager, Customer
    Success" rank alongside real Staff Product Manager roles once the
    dashboard started showing this ranking directly (see PLAN.md).
    Unlike title_matches (a deliberately lenient yes/no pre-filter,
    unchanged by this), this is a ranking signal only.
    """
    job_tokens = _tokens(job_title)
    if not job_tokens or not target_titles:
        return 0
    best = max(_longest_common_run(job_tokens, _tokens(target)) for target in target_titles)
    return best if best >= 2 else 0


_LOCATION_RANK_POINTS = [20, 18, 15, 10]  # same scale as rubric.md's own Location fit scoring
_LOCATION_RANK_POINTS_DEFAULT = 6  # 5th-ranked-or-later match


def location_rank_bonus(location_text: str | None, ranked_locations: list[str]) -> int:
    """A rough ranking bonus from profile.yaml's locations.ranked — NOT the
    full judgment-based Location fit rubric.md computes (which handles
    "remote restricted to another country" etc.); this only exists so a
    job matching your #1 preferred location doesn't get buried in the
    Funnel's ranking before it ever reaches that real judgment call."""
    if not location_text or not ranked_locations:
        return 0
    location_words = _words(location_text)
    is_remote = "remote" in location_text.lower()
    for i, ranked in enumerate(ranked_locations):
        points = _LOCATION_RANK_POINTS[i] if i < len(_LOCATION_RANK_POINTS) else _LOCATION_RANK_POINTS_DEFAULT
        if "remote" in ranked.lower() and is_remote:
            return points
        if _words(ranked) & location_words:
            return points
    return 0


def funnel_rank_parts(job: Job, fit: float | None, profile: dict) -> dict[str, float]:
    """The three pieces funnel_rank adds up — persisted so the dashboard
    can show WHY a job ranked, not just the total."""
    return {
        "fit_quotient": fit or 0,
        "title_match": title_match_strength(job.title, profile.get("target_titles") or []) * 15,
        "location": location_rank_bonus(job.location, profile.get("locations", {}).get("ranked") or []),
    }


def _funnel_rank(job: Job, fit: float | None, profile: dict) -> float:
    """Combines Fit Quotient with title-match strength and a location
    bonus — see the module docstring for why Fit Quotient alone isn't
    enough. Weights are chosen so a strong title+location match can
    outrank a merely-higher-Fit-Quotient irrelevant job."""
    return sum(funnel_rank_parts(job, fit, profile).values())


def run_funnel(
    company: Company,
    jobs: list[Job],
    profile: dict,
    resumes: dict[str, set[str]],
    client: httpx.Client,
    top_n: int = 20,
) -> list[tuple[Job, str | None, float | None, float]]:
    """Title pre-filter -> backfill descriptions -> rank -> top N.

    Returns (job, best_resume, fit_quotient, funnel_rank) quadruples,
    ranked by funnel_rank (see _funnel_rank), not Fit Quotient alone. A
    job with no description (Fit Quotient None) sorts last, never
    padding the results.

    funnel_rank is returned, not just used internally, so a caller
    comparing candidates ACROSS companies (the dashboard's unscored-jobs
    list) can reuse it instead of re-sorting by fit_quotient alone — the
    same mistake this function itself exists to avoid within one
    company (see the module docstring and PLAN.md's "Fix Funnel ranking"
    entry).
    """
    survivors = prefilter_by_title(jobs, profile.get("target_titles") or [])
    survivors = [ensure_description(job, company, client) for job in survivors]

    scored = [(job, *best_fit_quotient(resumes, job)) for job in survivors]
    ranked = [(job, best_resume, fit, _funnel_rank(job, fit, profile)) for job, best_resume, fit in scored]
    ranked.sort(key=lambda quad: (quad[2] is None, -quad[3]))
    return ranked[:top_n]
