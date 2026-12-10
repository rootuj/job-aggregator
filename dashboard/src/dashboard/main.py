"""The Dashboard: a thin local web app that only reads/writes the engine's
output files (scored_results.json, profile.yaml) — no pipeline logic
lives here. Run with `uv run dashboard` from the dashboard/ folder.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import yaml
from fastapi import FastAPI, Form, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from dashboard.config import PENDING_SCORING_PATH, PROFILE_PATH, SCORED_RESULTS_PATH

_HERE = Path(__file__).resolve().parent
_WEB_BUILD = _HERE.parent.parent / "web" / "dist"

app = FastAPI(title="Job Aggregator Dashboard")
templates = Jinja2Templates(directory=str(_HERE / "templates"))
app.mount("/static", StaticFiles(directory=str(_HERE / "static")), name="static")
# The React app (dashboard/web) only exists here once `npm run build` has run.
if _WEB_BUILD.is_dir():
    app.mount("/app", StaticFiles(directory=str(_WEB_BUILD), html=True), name="app")


@app.middleware("http")
async def revalidate_app_shell(request: Request, call_next):
    """Browsers otherwise keep serving an old index.html after a rebuild,
    which points at the previous build's (deleted) code. Files under
    /app/assets/ get a new name each build, so they can stay cached."""
    response = await call_next(request)
    path = request.url.path
    if path.startswith("/app") and not path.startswith("/app/assets/"):
        response.headers["Cache-Control"] = "no-cache"
    return response

_RECOMMENDATION_RANK = {"Strong": 0, "Maybe": 1, "Skip": 2, "not enough information": 3}


def _load_scored_jobs() -> list[dict]:
    if not SCORED_RESULTS_PATH.exists():
        return []
    raw = json.loads(SCORED_RESULTS_PATH.read_text())
    jobs = list(raw.values())
    jobs.sort(key=lambda j: (_RECOMMENDATION_RANK.get(j["recommendation"], 4), -(j["job_score"] or -1)))
    return jobs


def _format_posted_at(raw: str | None) -> str:
    """posted_at's raw format differs by ATS (jobs.py leaves it as-is on
    purpose — see its Job docstring): Greenhouse/Ashby/OpenAI give an
    ISO timestamp, but Lever (Palantir) gives a raw Unix millisecond
    number like "1738954423524". Normalize both to a plain date for
    display; fall back to showing the raw value rather than hiding it
    if some future ATS uses a format neither branch recognizes — never
    silently drop real data just because it didn't parse."""
    if not raw:
        return "unknown"
    if raw.isdigit():
        return datetime.fromtimestamp(int(raw) / 1000, tz=timezone.utc).date().isoformat()
    try:
        return datetime.fromisoformat(raw).date().isoformat()
    except ValueError:
        return raw


def _load_pending_jobs() -> list[dict]:
    """Jobs the Funnel found but Job Score hasn't looked at yet, ranked
    by funnel_rank — a free, code-only signal (see funnel.py), not a
    verdict. Shown so the dashboard has something real to show without
    waiting on (optional, model-driven) Job Score; see PLAN.md's
    "free core that works with no AI" principle.

    Sorted by funnel_rank, NOT fit_quotient: fit_quotient alone has no
    idea whether a title is actually relevant, which is exactly the bug
    PLAN.md's "Fix Funnel ranking" entry already found and fixed within
    one company — sorting this cross-company list by raw fit_quotient
    would quietly reintroduce the same mistake.
    """
    if not PENDING_SCORING_PATH.exists():
        return []
    jobs = json.loads(PENDING_SCORING_PATH.read_text())
    for job in jobs:
        job["posted_date"] = _format_posted_at(job.get("posted_at"))
    jobs.sort(key=lambda j: -(j.get("funnel_rank") or -1))
    return jobs


_API_JOB_FIELDS = (
    "company", "title", "url", "location", "department", "posted_date", "age_days", "change",
    "repost_count", "fit_quotient", "funnel_rank", "rank_parts", "best_resume",
)


@app.get("/api/jobs")
def api_jobs() -> list[dict]:
    """Pending jobs, best first, each with its Job Score attached if the
    model has scored it. Descriptions are left out to keep this small."""
    scored = json.loads(SCORED_RESULTS_PATH.read_text()) if SCORED_RESULTS_PATH.exists() else {}
    jobs = []
    for job in _load_pending_jobs():
        key = f"{job['company']}::{job['external_id']}"
        jobs.append({"id": key, **{field: job.get(field) for field in _API_JOB_FIELDS}, "score": scored.get(key)})
    return jobs


@app.get("/api/status")
def api_status() -> dict:
    """When the pipeline last rewrote the job list, so the screens can
    flag a missed daily run instead of quietly showing old jobs."""
    if not PENDING_SCORING_PATH.exists():
        return {"jobs_updated_at": None}
    modified = datetime.fromtimestamp(PENDING_SCORING_PATH.stat().st_mtime, tz=timezone.utc)
    return {"jobs_updated_at": modified.isoformat()}


@app.get("/")
def index(request: Request):
    return templates.TemplateResponse(
        request, "index.html", {"jobs": _load_scored_jobs(), "pending_jobs": _load_pending_jobs()}
    )


def _load_profile() -> dict:
    if not PROFILE_PATH.exists():
        return {}
    return yaml.safe_load(PROFILE_PATH.read_text()) or {}


def _lines_to_list(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip()]


@app.get("/settings")
def settings_page(request: Request):
    profile = _load_profile()
    return templates.TemplateResponse(request, "settings.html", {"profile": profile, "saved": False})


@app.post("/settings")
def save_settings(
    request: Request,
    name: str = Form(""),
    target_titles: str = Form(""),
    seniority_levels: str = Form(""),
    industries_or_lanes: str = Form(""),
    locations_ranked: str = Form(""),
    locations_exclude: str = Form(""),
    needs_visa_sponsorship: bool = Form(False),
    comp_floor_usd: str = Form(""),
    must_haves: str = Form(""),
    dealbreakers: str = Form(""),
):
    profile = _load_profile()
    profile["name"] = name.strip()
    profile["target_titles"] = _lines_to_list(target_titles)
    profile["seniority_levels"] = _lines_to_list(seniority_levels)
    profile["industries_or_lanes"] = _lines_to_list(industries_or_lanes)
    profile["locations"] = {
        "ranked": _lines_to_list(locations_ranked),
        "exclude": _lines_to_list(locations_exclude),
    }
    profile["needs_visa_sponsorship"] = needs_visa_sponsorship
    profile["comp_floor_usd"] = int(comp_floor_usd) if comp_floor_usd.strip() else None
    profile["must_haves"] = _lines_to_list(must_haves)
    profile["dealbreakers"] = _lines_to_list(dealbreakers)
    profile.setdefault("resumes_folder", "my-job-search/resumes/")

    PROFILE_PATH.write_text(yaml.safe_dump(profile, sort_keys=False))
    return RedirectResponse(url="/settings", status_code=303)


def main() -> None:
    import uvicorn

    uvicorn.run(app, host="127.0.0.1", port=8420)


if __name__ == "__main__":
    main()
