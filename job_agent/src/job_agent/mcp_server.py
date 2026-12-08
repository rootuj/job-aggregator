"""The job_agent MCP server.

Exposes the engine's capabilities as tools an MCP-aware client (like
Claude) can call directly, instead of you running Python by hand.
"""

from __future__ import annotations

import json
from dataclasses import asdict

from mcp.server.mcpserver import MCPServer

from job_agent import resume_copies
from job_agent.discovery import CompanyCandidate, add_discovered_companies, discover_from_hn, discover_from_yc
from job_agent.funnel import load_resumes, missing_keywords_for_candidate
from job_agent.pipeline import DEFAULT_PENDING_SCORING_PATH, run_pipeline
from job_agent.scoring import record_score
from job_agent.watchlist import Company, add_company, load_watchlist

mcp = MCPServer("job-agent")


@mcp.tool()
def watchlist_add(name: str, careers_url: str) -> dict:
    """Add a company to the watchlist, detecting its ATS (Greenhouse/Lever/Ashby)."""
    company: Company = add_company(name, careers_url)
    return asdict(company)


@mcp.tool()
def watchlist_list() -> list[dict]:
    """List every company currently on the watchlist."""
    return [asdict(c) for c in load_watchlist()]


@mcp.tool()
def run_daily_pipeline() -> dict:
    """Fetch jobs for every watchlisted company, diff against yesterday, and
    funnel down to top candidates (by Fit Quotient). Writes candidates
    awaiting Job Score to disk and returns a summary."""
    return run_pipeline()


@mcp.tool()
def get_pending_scoring() -> list[dict]:
    """List candidates awaiting Job Score — read rubric.md and profile.yaml,
    then score each one and call score_job to record the result."""
    if not DEFAULT_PENDING_SCORING_PATH.exists():
        return []
    return json.loads(DEFAULT_PENDING_SCORING_PATH.read_text())


@mcp.tool()
def score_job(
    company: str,
    external_id: str,
    title: str,
    url: str,
    job_score: int | None,
    criteria_known: str,
    work_mode: str,
    overrides: list[str],
    notes: list[str],
    recommendation: str,
) -> dict:
    """Record one job's Job Score, computed by following rubric.md exactly.

    job_score is None when rubric.md says "not enough information" (all 5
    criteria unknown). criteria_known is e.g. "4 of 5". recommendation is
    "Strong", "Maybe", "Skip", or "not enough information".
    """
    scored = record_score(
        company=company, external_id=external_id, title=title, url=url,
        job_score=job_score, criteria_known=criteria_known, work_mode=work_mode,
        overrides=overrides, notes=notes, recommendation=recommendation,
    )
    return asdict(scored)


@mcp.tool()
def check_resumes() -> dict:
    """Check the resumes folder for bookkeeping that needs doing:
    PDF/Word resumes with no Markdown copy, stale copies (original edited
    since its copy was made), new resumes not yet summarized to the user,
    and orphaned copies whose original is gone. For each PDF/Word resume
    needing a copy, read it and call save_resume_copy with the Markdown
    you produce — don't do the copying yourself in code.
    """
    return asdict(resume_copies.scan_resumes())


@mcp.tool()
def save_resume_copy(original_filename: str, markdown_body: str) -> str:
    """Save a Markdown copy of a PDF/Word resume you just read. Refuses to
    overwrite a Markdown file that isn't already one of the job agent's
    own copies. Returns the path written."""
    return str(resume_copies.save_resume_copy(original_filename, markdown_body))


@mcp.tool()
def mark_resume_known(name: str) -> None:
    """Record that a resume has been read and summarized for the user,
    so it isn't flagged as new again next time."""
    resume_copies.mark_resume_known(name)


@mcp.tool()
def delete_orphaned_resume_copy(original_name: str) -> None:
    """Delete a leftover copy whose original resume no longer exists.
    Only call this after the user says yes — never on your own."""
    resume_copies.delete_orphaned_copy(original_name)


@mcp.tool()
def get_missing_keywords(company: str, external_id: str) -> dict:
    """For one candidate in pending_scoring.json, find words its job
    description uses that its own best-matching resume doesn't
    (funnel.missing_keywords_for_candidate). This is a starting point
    for the resume-tailoring conversation in CLAUDE.md's "Tailoring a
    resume for a specific job" — never a verdict on what the resume
    should say, and never written into a draft without asking the user
    about each word first (unless they've asked to skip that).
    """
    if not DEFAULT_PENDING_SCORING_PATH.exists():
        raise ValueError("No pending_scoring.json yet — run run_daily_pipeline first")
    candidates = json.loads(DEFAULT_PENDING_SCORING_PATH.read_text())
    candidate = next(
        (c for c in candidates if c["company"] == company and c["external_id"] == external_id), None
    )
    if candidate is None:
        raise ValueError(f"No pending candidate for {company} / {external_id}")
    return {
        "best_resume": candidate.get("best_resume"),
        "missing_keywords": missing_keywords_for_candidate(candidate, load_resumes()),
    }


@mcp.tool()
def discover_companies_hn() -> dict:
    """Discover companies from the current month's HN "Who is hiring?"
    thread and add the ones with a detectable ATS to the watchlist.
    Company-name extraction is best-effort (HN's "Name | ..." convention
    isn't followed by every poster) — names that turn out not to be real
    companies simply fail ATS detection and get skipped, not added.
    """
    candidates = discover_from_hn()
    return add_discovered_companies(candidates)


@mcp.tool()
def discover_companies_yc(batches: list[str]) -> dict:
    """Discover active YC companies from specific batches (e.g. ["W27",
    "S26"]) and add the ones with a detectable ATS to the watchlist.
    Batches must be given explicitly — ask the user which ones, or check
    https://www.ycombinator.com/companies for current batch names rather
    than guessing.
    """
    candidates = discover_from_yc(batches)
    return add_discovered_companies(candidates)


@mcp.tool()
def discover_companies_by_name(names: list[str], hint_urls: dict[str, str] | None = None) -> dict:
    """Add companies you found by name — e.g. by searching the web for
    ones matching the user's target_titles/industries/locations, or
    reading a VC's portfolio page — to the watchlist, if they're on a
    known ATS. Picking which names are worth checking is your judgment
    call; this just does the same deterministic check + add that
    discover_companies_hn/yc do. hint_urls optionally maps a name to a
    known website/careers URL, tried first for ATS detection.
    """
    hint_urls = hint_urls or {}
    candidates = [CompanyCandidate(name=n, source="search", hint_url=hint_urls.get(n)) for n in names]
    return add_discovered_companies(candidates)


def main() -> None:
    mcp.run()


if __name__ == "__main__":
    main()
