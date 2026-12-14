import json
import os
from pathlib import Path

import pytest
import yaml
from fastapi.testclient import TestClient

import dashboard.main as main_module


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(main_module, "PROFILE_PATH", tmp_path / "profile.yaml")
    monkeypatch.setattr(main_module, "SCORED_RESULTS_PATH", tmp_path / "scored_results.json")
    monkeypatch.setattr(main_module, "PENDING_SCORING_PATH", tmp_path / "pending_scoring.json")
    return TestClient(main_module.app)


def test_index_with_no_data_shows_empty_state(client):
    response = client.get("/")
    assert response.status_code == 200
    assert "No scored jobs yet" in response.text
    assert "Nothing pending" in response.text


def test_format_posted_at_parses_an_iso_timestamp():
    assert main_module._format_posted_at("2026-10-06T16:43:43-04:00") == "2026-10-06"


def test_format_posted_at_parses_a_lever_epoch_millisecond_string():
    # Lever (Palantir) gives a raw Unix millisecond timestamp, unlike
    # every other ATS's ISO string — found live against real data.
    assert main_module._format_posted_at("1738954423524") == "2025-02-07"


def test_format_posted_at_is_unknown_for_missing_data():
    assert main_module._format_posted_at(None) == "unknown"
    assert main_module._format_posted_at("") == "unknown"


def test_format_posted_at_falls_back_to_the_raw_value_if_unparseable():
    assert main_module._format_posted_at("not a date") == "not a date"


def _pending(**overrides):
    job = {
        "external_id": "1", "company": "X", "title": "A Job", "url": "u",
        "location": "Remote", "fit_quotient": 10.0, "funnel_rank": 10.0, "best_resume": "resume.md",
    }
    job.update(overrides)
    return job


def test_index_shows_pending_jobs_ranked_by_funnel_rank(client):
    # Sorted by funnel_rank, NOT fit_quotient: a higher raw fit_quotient
    # with no title/location relevance (see funnel.py's _funnel_rank)
    # must NOT outrank a job with a lower fit_quotient but a higher
    # funnel_rank — that's the exact bug PLAN.md's "Fix Funnel ranking"
    # entry already fixed inside one company; this is the dashboard's
    # equivalent, across companies.
    main_module.PENDING_SCORING_PATH.write_text(json.dumps([
        _pending(title="High Fit, Irrelevant Title", fit_quotient=40.0, funnel_rank=40.0),
        _pending(title="Lower Fit, Real Match", fit_quotient=10.0, funnel_rank=55.0),
    ]))

    response = client.get("/")

    assert response.text.index("Lower Fit, Real Match") < response.text.index("High Fit, Irrelevant Title")


def test_index_sorts_pending_jobs_with_no_funnel_rank_last(client):
    main_module.PENDING_SCORING_PATH.write_text(json.dumps([
        _pending(title="No Rank", funnel_rank=None),
        _pending(title="Has Rank", funnel_rank=5.0),
    ]))

    response = client.get("/")

    assert response.text.index("Has Rank") < response.text.index("No Rank")


def test_index_sorts_strong_before_maybe_before_skip(client):
    scored = {
        "a": {"company": "X", "external_id": "1", "title": "Skip Job", "url": "u", "job_score": 10,
              "criteria_known": "5 of 5", "work_mode": "unknown", "overrides": [], "notes": [],
              "recommendation": "Skip", "scored_at": "t"},
        "b": {"company": "X", "external_id": "2", "title": "Strong Job", "url": "u", "job_score": 90,
              "criteria_known": "5 of 5", "work_mode": "unknown", "overrides": [], "notes": [],
              "recommendation": "Strong", "scored_at": "t"},
    }
    main_module.SCORED_RESULTS_PATH.write_text(json.dumps(scored))

    response = client.get("/")

    assert response.text.index("Strong Job") < response.text.index("Skip Job")


def test_settings_page_shows_existing_profile_values(client):
    main_module.PROFILE_PATH.write_text(yaml.safe_dump({"name": "Test User", "target_titles": ["Engineer"]}))

    response = client.get("/settings")

    assert "Test User" in response.text
    assert "Engineer" in response.text


def test_settings_page_with_no_profile_shows_empty_form(client):
    response = client.get("/settings")
    assert response.status_code == 200


def test_saving_settings_writes_profile_yaml(client):
    response = client.post("/settings", data={
        "name": "Rootu Joshi",
        "target_titles": "Principal Product Manager\nHead of Product",
        "seniority_levels": "Senior\nPrincipal",
        "industries_or_lanes": "Fintech",
        "locations_ranked": "Remote (US)",
        "locations_exclude": "Hybrid or on-site outside the US",
        "comp_floor_usd": "200000",
        "must_haves": "Clear path to promotion",
        "dealbreakers": "Unpaid trial work",
    }, follow_redirects=False)

    assert response.status_code == 303
    assert response.headers["location"] == "/settings"

    saved = yaml.safe_load(main_module.PROFILE_PATH.read_text())
    assert saved["name"] == "Rootu Joshi"
    assert saved["target_titles"] == ["Principal Product Manager", "Head of Product"]
    assert saved["locations"]["ranked"] == ["Remote (US)"]
    assert saved["locations"]["exclude"] == ["Hybrid or on-site outside the US"]
    assert saved["comp_floor_usd"] == 200000
    assert saved["needs_visa_sponsorship"] is False
    assert saved["resumes_folder"] == "my-job-search/resumes/"


def test_saving_settings_with_empty_comp_floor_saves_none(client):
    response = client.post("/settings", data={"comp_floor_usd": ""}, follow_redirects=False)
    assert response.status_code == 303
    saved = yaml.safe_load(main_module.PROFILE_PATH.read_text())
    assert saved["comp_floor_usd"] is None


def test_saving_settings_checks_the_visa_sponsorship_box(client):
    response = client.post("/settings", data={"needs_visa_sponsorship": "on"}, follow_redirects=False)
    assert response.status_code == 303
    saved = yaml.safe_load(main_module.PROFILE_PATH.read_text())
    assert saved["needs_visa_sponsorship"] is True


def test_api_jobs_is_empty_with_no_data(client):
    assert client.get("/api/jobs").json() == []


def test_api_jobs_ranks_by_funnel_rank_and_leaves_out_descriptions(client):
    main_module.PENDING_SCORING_PATH.write_text(json.dumps([
        _pending(external_id="1", title="Lower", funnel_rank=10.0, description="long text"),
        _pending(external_id="2", title="Higher", funnel_rank=50.0,
                 rank_parts={"fit_quotient": 20.0, "title_match": 30, "location": 0}),
    ]))

    jobs = client.get("/api/jobs").json()

    assert [j["title"] for j in jobs] == ["Higher", "Lower"]
    assert jobs[0]["id"] == "X::2"
    assert jobs[0]["rank_parts"] == {"fit_quotient": 20.0, "title_match": 30, "location": 0}
    assert jobs[1]["rank_parts"] is None
    assert all("description" not in j for j in jobs)


def test_api_jobs_attaches_the_job_score_when_scored(client):
    main_module.PENDING_SCORING_PATH.write_text(json.dumps([_pending(external_id="1"), _pending(external_id="2")]))
    main_module.SCORED_RESULTS_PATH.write_text(json.dumps({
        "X::1": {"company": "X", "external_id": "1", "job_score": 82, "recommendation": "Strong"},
    }))

    jobs = {j["id"]: j for j in client.get("/api/jobs").json()}

    assert jobs["X::1"]["score"]["job_score"] == 82
    assert jobs["X::2"]["score"] is None


def test_api_status_has_no_update_time_before_the_first_run(client):
    assert client.get("/api/status").json() == {"jobs_updated_at": None}


def test_api_status_reports_when_the_job_list_was_last_written(client):
    main_module.PENDING_SCORING_PATH.write_text("[]")
    os.utime(main_module.PENDING_SCORING_PATH, (1_765_184_400, 1_765_184_400))

    assert client.get("/api/status").json() == {"jobs_updated_at": "2025-12-08T09:00:00+00:00"}


def test_the_app_start_page_is_rechecked_on_every_load(client):
    assert client.get("/app/").headers["cache-control"] == "no-cache"
    assert "cache-control" not in client.get("/api/jobs").headers


def test_api_profile_has_empty_defaults_with_no_profile(client):
    profile = client.get("/api/profile").json()
    assert profile["name"] == ""
    assert profile["target_titles"] == []
    assert profile["locations"] == {"ranked": [], "exclude": []}
    assert profile["comp_floor_usd"] is None


def test_api_profile_fills_in_blank_yaml_entries(client):
    main_module.PROFILE_PATH.write_text("name: Test User\nmust_haves:\nlocations:\n  ranked:\n    - Remote (US)\n  exclude:\n")

    profile = client.get("/api/profile").json()

    assert profile["name"] == "Test User"
    assert profile["must_haves"] == []
    assert profile["locations"] == {"ranked": ["Remote (US)"], "exclude": []}
    assert "resumes_folder" not in profile


def test_saving_the_profile_cleans_lists_and_keeps_fields_it_does_not_edit(client):
    main_module.PROFILE_PATH.write_text(yaml.safe_dump({"name": "Old", "resumes_folder": "custom/", "hobby": "chess"}))

    response = client.put("/api/profile", json={
        "name": "  New Name ",
        "target_titles": ["Principal Product Manager", "  ", " Head of Product "],
        "locations": {"ranked": ["Remote (US)"], "exclude": []},
        "comp_floor_usd": 200000,
    })

    assert response.status_code == 200
    assert response.json()["target_titles"] == ["Principal Product Manager", "Head of Product"]
    saved = yaml.safe_load(main_module.PROFILE_PATH.read_text())
    assert saved["name"] == "New Name"
    assert saved["comp_floor_usd"] == 200000
    assert saved["resumes_folder"] == "custom/"
    assert saved["hobby"] == "chess"


def test_saving_the_profile_rejects_a_negative_pay_floor(client):
    response = client.put("/api/profile", json={"comp_floor_usd": -5})
    assert response.status_code == 422
    assert not main_module.PROFILE_PATH.exists()


_EXAMPLE_PROFILE = Path(__file__).resolve().parents[2] / "profile.example.yaml"
_NEW_SETTINGS = {
    "name": "New Name",
    "target_titles": ["Principal Product Manager"],
    "seniority_levels": ["Mid", "Senior", "Staff", "Principal"],
    "industries_or_lanes": [],
    "locations": {"ranked": ["Austin, TX", "Remote (US)"], "exclude": []},
    "needs_visa_sponsorship": True,
    "comp_floor_usd": None,
    "must_haves": ["Health insurance"],
    "dealbreakers": ["Unpaid trial work", "Relocation required"],
}


def _comment_lines(text: str) -> list[str]:
    return [line.strip() for line in text.splitlines() if line.strip().startswith("#")]


def test_saving_the_profile_keeps_every_comment(client):
    example = _EXAMPLE_PROFILE.read_text()
    main_module.PROFILE_PATH.write_text(example)

    assert client.put("/api/profile", json=_NEW_SETTINGS).status_code == 200

    saved_text = main_module.PROFILE_PATH.read_text()
    assert _comment_lines(saved_text) == _comment_lines(example)
    saved = yaml.safe_load(saved_text)
    assert saved["seniority_levels"] == ["Mid", "Senior", "Staff", "Principal"]
    assert saved["locations"] == {"ranked": ["Austin, TX", "Remote (US)"], "exclude": []}
    assert saved["resumes_folder"] == "my-job-search/resumes/"


def test_saved_comments_stay_above_their_own_setting(client):
    main_module.PROFILE_PATH.write_text(_EXAMPLE_PROFILE.read_text())

    client.put("/api/profile", json=_NEW_SETTINGS)

    lines = main_module.PROFILE_PATH.read_text().splitlines()
    assert lines[lines.index("dealbreakers:") - 1] == "# Things that rule a job out for you"
    assert lines[lines.index("  exclude: []") - 1].strip() == "# Keep this list short, since hidden jobs are never shown or scored."
    assert lines[0] == "# Example profile for the job agent."


def test_saving_twice_does_not_repeat_comments(client):
    main_module.PROFILE_PATH.write_text(_EXAMPLE_PROFILE.read_text())

    client.put("/api/profile", json=_NEW_SETTINGS)
    once = main_module.PROFILE_PATH.read_text()
    client.put("/api/profile", json=_NEW_SETTINGS)

    assert main_module.PROFILE_PATH.read_text() == once


def test_the_old_settings_page_keeps_comments_too(client):
    example = _EXAMPLE_PROFILE.read_text()
    main_module.PROFILE_PATH.write_text(example)

    client.post("/settings", data={"name": "Form User", "target_titles": "PM\nSenior PM"})

    assert _comment_lines(main_module.PROFILE_PATH.read_text()) == _comment_lines(example)
