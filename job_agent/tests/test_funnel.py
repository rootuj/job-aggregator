import httpx

from job_agent.funnel import (
    best_fit_quotient,
    ensure_description,
    fit_quotient,
    funnel_rank_parts,
    load_profile,
    load_resumes,
    location_rank_bonus,
    missing_keywords,
    missing_keywords_for_candidate,
    prefilter_by_title,
    run_funnel,
    title_match_strength,
    title_matches,
)
from job_agent.jobs import Job
from job_agent.watchlist import Company
from fakes import FakeClient, FakeResponse


def _job(eid, title, description=None, ats="greenhouse", location=None):
    return Job(external_id=eid, company="X", ats=ats, title=title, location=location, url=f"u{eid}", description=description)


def test_title_matches_on_shared_meaningful_word():
    assert title_matches("Senior Product Manager, Payments", ["Principal Product Manager"])


def test_title_does_not_match_unrelated_title():
    assert not title_matches("Warehouse Associate", ["Principal Product Manager", "Head of Product"])


def test_title_with_no_words_is_not_dropped():
    assert title_matches("", ["Principal Product Manager"])


def test_prefilter_keeps_only_matching_jobs():
    jobs = [_job("1", "Product Manager"), _job("2", "Warehouse Associate")]
    survivors = prefilter_by_title(jobs, ["Principal Product Manager"])
    assert [j.external_id for j in survivors] == ["1"]


def test_prefilter_with_empty_target_titles_keeps_everything():
    jobs = [_job("1", "Anything"), _job("2", "Something else")]
    assert prefilter_by_title(jobs, []) == jobs


def test_fit_quotient_is_percentage_of_resume_words_found_in_description():
    resume_keywords = {"python", "marketplace", "payments", "leadership"}
    job = _job("1", "PM", description="We need someone who knows python and payments.")
    assert fit_quotient(resume_keywords, job) == 50.0


def test_fit_quotient_is_none_without_a_description():
    job = _job("1", "PM", description=None)
    assert fit_quotient({"python"}, job) is None


def test_fit_quotient_is_none_with_no_resume_keywords():
    job = _job("1", "PM", description="python payments")
    assert fit_quotient(set(), job) is None


def test_missing_keywords_returns_job_words_not_in_the_resume():
    resume_keywords = {"payments", "leadership"}
    job = _job("1", "PM", description="We need marketplace and partnership experience with payments.")
    assert missing_keywords(resume_keywords, job) == {"marketplace", "partnership", "experience", "need"}


def test_missing_keywords_is_empty_without_a_description():
    assert missing_keywords({"payments"}, _job("1", "PM", description=None)) == set()


def test_missing_keywords_is_empty_when_resume_covers_everything():
    job = _job("1", "PM", description="payments leadership")
    assert missing_keywords({"payments", "leadership", "extra"}, job) == set()


def test_missing_keywords_filters_common_filler_and_boilerplate_words():
    job = _job("1", "PM", description="You should have experience. Minimum Qualifications: strong SQL skills.")
    assert missing_keywords(set(), job) == {"experience", "strong", "sql", "skills"}


def _candidate(best_resume="resume.md", description="We need marketplace and payments experience."):
    return {
        "external_id": "1",
        "company": "X",
        "ats": "greenhouse",
        "title": "PM",
        "location": None,
        "url": "u1",
        "department": None,
        "posted_at": None,
        "description": description,
        "best_resume": best_resume,
    }


def test_missing_keywords_for_candidate_uses_its_own_best_resume():
    resumes = {"resume.md": {"payments"}, "other.md": set()}
    assert missing_keywords_for_candidate(_candidate(), resumes) == ["experience", "marketplace", "need"]


def test_missing_keywords_for_candidate_is_empty_with_no_best_resume():
    assert missing_keywords_for_candidate(_candidate(best_resume=None), {}) == []


def test_missing_keywords_for_candidate_is_empty_without_a_description():
    assert missing_keywords_for_candidate(_candidate(description=None), {"resume.md": {"payments"}}) == []


def test_ensure_description_is_a_noop_for_non_workday_jobs_that_already_have_one():
    job = _job("1", "PM", description="already here", ats="greenhouse")
    company = Company(name="X", careers_url="x", ats="greenhouse", slug="x", board_url="https://x/jobs")
    result = ensure_description(job, company, client=None)  # no client needed — must not be used
    assert result.description == "already here"


def test_ensure_description_backfills_workday_jobs():
    company = Company(name="TestCo", careers_url="x", ats="workday", slug="testco/TestCareers",
                       board_url="https://testco.wd5.myworkdayjobs.com/wday/cxs/testco/TestCareers/jobs")
    job = Job(external_id="1", company="TestCo", ats="workday", title="PM", location=None,
              url="https://testco.wd5.myworkdayjobs.com/TestCareers/job/x_1", description=None)
    detail_url = "https://testco.wd5.myworkdayjobs.com/wday/cxs/testco/TestCareers/job/x_1"
    client = FakeClient(get_responses={detail_url: FakeResponse({"jobPostingInfo": {"jobDescription": "<p>Hello</p>"}})})

    result = ensure_description(job, company, client)

    assert result.description == "Hello"


def test_load_profile_reads_yaml(tmp_path):
    profile_path = tmp_path / "profile.yaml"
    profile_path.write_text("target_titles:\n  - Product Manager\n")

    profile = load_profile(profile_path)

    assert profile["target_titles"] == ["Product Manager"]


def test_load_profile_raises_a_clear_error_when_missing(tmp_path):
    try:
        load_profile(tmp_path / "does-not-exist.yaml")
        assert False, "expected FileNotFoundError"
    except FileNotFoundError:
        pass


def test_load_resumes_skips_the_copy_marker_line_and_keys_by_filename(tmp_path):
    resumes_dir = tmp_path / "resumes"
    resumes_dir.mkdir()
    (resumes_dir / "a.md").write_text(
        "<!-- Copy of a.pdf made by the job agent. Edit the original, not this file. -->\n"
        "Marketplace payments leadership"
    )

    resumes = load_resumes(resumes_dir)

    assert set(resumes.keys()) == {"a.md"}
    assert {"marketplace", "payments", "leadership"} <= resumes["a.md"]


def test_best_fit_quotient_picks_the_higher_scoring_resume():
    resumes = {
        "generalist.md": {"leadership", "teamwork"},
        "specialist.md": {"marketplace", "payments"},
    }
    job = _job("1", "PM", description="This role is about marketplace and payments.")

    best_resume, score = best_fit_quotient(resumes, job)

    assert best_resume == "specialist.md"
    assert score == 100.0


def test_best_fit_quotient_is_none_none_without_a_description():
    resumes = {"a.md": {"python"}}
    job = _job("1", "PM", description=None)
    assert best_fit_quotient(resumes, job) == (None, None)


def test_best_fit_quotient_is_none_none_with_no_resumes():
    job = _job("1", "PM", description="python")
    assert best_fit_quotient({}, job) == (None, None)


def test_run_funnel_sorts_by_fit_quotient_and_respects_top_n():
    profile = {"target_titles": ["Product Manager"]}
    resumes = {"a.md": {"marketplace", "payments"}}
    jobs = [
        _job("1", "Product Manager", description="This role touches marketplace and payments daily."),
        _job("2", "Product Manager", description="This role is about marketplace only."),
        _job("3", "Warehouse Associate", description="marketplace payments"),  # filtered by title
    ]

    with httpx.Client() as client:
        top = run_funnel(Company(name="X", careers_url="x", ats="greenhouse", slug="x", board_url="u"),
                          jobs, profile, resumes, client, top_n=1)

    assert len(top) == 1
    assert top[0][0].external_id == "1"
    assert top[0][1] == "a.md"
    assert top[0][2] == 100.0


def test_title_match_strength_counts_a_contiguous_phrase_match():
    assert title_match_strength("Product Manager, Radar", ["Principal Product Manager"]) == 2


def test_title_match_strength_is_zero_for_a_single_scattered_word():
    # "Head" alone is too generic to count — regression for the bug
    # found live: this used to return 1 (bag-of-words), which let
    # "Sales Manager, Product- Fraud & Risk" and similar titles rank
    # alongside real Product Manager roles just for containing "manager"
    # or "product" somewhere, not as an adjacent phrase.
    assert title_match_strength("Head of AMER Startups (AI Sales)", ["Head of Product"]) == 0
    assert title_match_strength("Sales Manager, Product- Fraud & Risk", ["Principal Product Manager"]) == 0
    assert title_match_strength("Manager, Customer Success", ["Principal Product Manager"]) == 0


def test_title_match_strength_is_zero_with_no_shared_words():
    assert title_match_strength("Warehouse Associate", ["Head of Product"]) == 0


def test_title_match_strength_with_no_target_titles_is_zero():
    assert title_match_strength("Product Manager", []) == 0


def test_location_rank_bonus_matches_remote_entries():
    ranked = ["Remote (US)", "Austin, TX (hybrid or on-site)"]
    assert location_rank_bonus("US-Remote", ranked) == 20
    assert location_rank_bonus("San Francisco, Seattle, US - Remote", ranked) == 20


def test_location_rank_bonus_matches_a_named_city_at_its_rank():
    ranked = ["Remote (US)", "Austin, TX (hybrid or on-site)"]
    assert location_rank_bonus("Hybrid, Austin, TX", ranked) == 18  # 2nd ranked entry


def test_location_rank_bonus_is_zero_with_no_match():
    assert location_rank_bonus("Dublin, Ireland", ["Remote (US)"]) == 0


def test_location_rank_bonus_is_zero_with_no_location_text():
    assert location_rank_bonus(None, ["Remote (US)"]) == 0


def test_run_funnel_does_not_let_a_generic_title_match_bury_a_real_one():
    # Regression test for the real bug found live against Stripe: an
    # irrelevant Sales role sharing only the generic word "Head" with
    # target_titles out-ranked a genuine, remote Product Manager role on
    # Fit Quotient alone (31.6 vs 24.9 — a realistic ~7-point gap, not an
    # extreme one). The combined rank must put the real PM role first.
    profile = {
        "target_titles": ["Head of Product", "Principal Product Manager"],
        "locations": {"ranked": ["Remote (US)"]},
    }
    resumes = {"a.md": {"payments", "fraud", "startups", "scaling", "growth", "revenue", "platform", "risk", "data", "engineering"}}
    # overlaps 4 of 10 resume words -> fit 40.0
    sales_job = _job("1", "Head of AMER Startups (AI Sales)", location="San Francisco",
                      description="payments fraud startups scaling other words unrelated text here filler")
    # overlaps 3 of 10 resume words -> fit 30.0, a smaller but still realistic gap
    pm_job = _job("2", "Product Manager, Radar", location="US-Remote",
                   description="payments fraud startups other words unrelated text here filler more")

    with httpx.Client() as client:
        top = run_funnel(Company(name="X", careers_url="x", ats="greenhouse", slug="x", board_url="u"),
                          [sales_job, pm_job], profile, resumes, client, top_n=2)

    # sanity check this test actually represents the bug: sales_job must
    # have the HIGHER raw fit_quotient, or this isn't testing anything
    sales_result = next(t for t in top if t[0].external_id == "1")
    pm_result = next(t for t in top if t[0].external_id == "2")
    assert sales_result[2] == 40.0
    assert pm_result[2] == 30.0
    assert top[0][0].external_id == "2"  # ...but the real PM role still ranks first, on the combined score
    # funnel_rank (index 3) must reflect that same ordering — this is the
    # value a caller comparing jobs ACROSS companies (e.g. the dashboard)
    # should sort by instead of re-deriving a worse ranking from raw
    # fit_quotient alone.
    assert pm_result[3] > sales_result[3]


def test_funnel_rank_parts_break_down_the_rank():
    # Real numbers from the top live candidate (Upstart, Dec 2026).
    job = _job("1", "Principal Product Manager, Growth", location="United States | Remote")
    profile = {"target_titles": ["Principal Product Manager"], "locations": {"ranked": ["Remote (US)"]}}

    parts = funnel_rank_parts(job, 33.3, profile)

    assert parts == {"fit_quotient": 33.3, "title_match": 45, "location": 20}


def test_funnel_rank_parts_treat_a_missing_fit_quotient_as_zero():
    parts = funnel_rank_parts(_job("1", "Chef"), None, {})
    assert parts == {"fit_quotient": 0, "title_match": 0, "location": 0}
