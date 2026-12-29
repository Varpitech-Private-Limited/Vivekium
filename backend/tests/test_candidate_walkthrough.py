"""Walkthrough 1, candidate lane (owner 2026-12-21).

Pinned here, over HTTP with a real candidate session where a route is
involved, and with state read back on a second connection:

* applying needs a complete profile, and the application's snapshot copies
  the profile facts (pay, notice, joining date, documents) and only the
  per-job answers from the request;
* the documents a candidate ticks are stored as names and become the V-HINT
  document facts;
* resume autofill maps the stored parse onto the profile form's own keys;
* a fresher can use no previous-employer route;
* a photo is checked by its bytes, and only the candidate and a hiring team
  the candidate applied to can read it;
* a consent can be accepted and rejected, with every act recorded;
* the data copy is a PDF of the caller's data and nobody else's.
"""
from __future__ import annotations

import io
import uuid

import pytest
from fastapi import HTTPException, Response
from fastapi.testclient import TestClient

from app.main import app
from app.services import application_validation as av
from app.services import profile_autofill
from app.services.direct_uploads import check_photo
from app.services.vhint import facts
from tests.application_fixtures import VALIDATION_PAYLOAD, complete_profile
from tests.candidate_session import close_candidate_session, create_candidate_session
from tests.portal_fixtures import (
    drop_employer,
    engine_and_factory,
    fake_asset,
    row,
    scalar,
    seed_employer,
)

# ── Pure mapping ─────────────────────────────────────────────────────────────


def test_ticked_documents_become_the_document_facts() -> None:
    ticked = [av.DOCUMENT_PAN, av.DOCUMENT_PF_UAN]
    block = facts.compute(
        application={}, profile={av.DOCUMENTS_KEY: ticked}, pay_min_inr=None,
        pay_max_inr=None, joining_window_days=None, work_mode=None, work_location=None,
        parsed_fields=None,
    )
    assert block["documents"] == {"pan": "Yes", "aadhaar": "No", "pf_uan": "Yes"}
    unanswered = facts.compute(
        application={}, profile={}, pay_min_inr=None, pay_max_inr=None,
        joining_window_days=None, work_mode=None, work_location=None, parsed_fields=None,
    )
    assert set(unanswered["documents"].values()) == {facts.NOT_ANSWERED}


def test_the_document_names_the_facts_read_are_on_the_list() -> None:
    for name in (av.DOCUMENT_AADHAAR, av.DOCUMENT_PAN, av.DOCUMENT_PF_UAN):
        assert name in av.DOCUMENTS
    assert "Aadhaar" in av.DOCUMENT_AADHAAR and "PAN" in av.DOCUMENT_PAN
    assert "UAN" in av.DOCUMENT_PF_UAN


def test_the_snapshot_takes_profile_facts_from_the_profile_only() -> None:
    profile = {
        "current_ctc": "18,00,000", "expected_ctc": "24,00,000", "notice_period": "30 days",
        "joining_date": "2026-09-01", av.DOCUMENTS_KEY: ["PAN card", "Not a document"],
        "current_city": "Pune",
    }
    posted = {"role_interest": "x" * 40, "expected_ctc": "1", "current_city": "Elsewhere"}
    snap = av.snapshot(profile, posted)
    assert snap == {
        "current_ctc": "18,00,000", "expected_ctc": "24,00,000", "notice_period": "30 days",
        "joining_date": "2026-09-01", av.DOCUMENTS_KEY: ["PAN card"], "role_interest": "x" * 40,
    }
    assert av.display_value([]) == "None of the listed documents"


def test_autofill_maps_the_stored_parse_onto_profile_keys() -> None:
    parsed = {
        "total_experience_years": 4.5,
        "employment_history": [
            {"company": "Old Co", "title": "Analyst", "start": "2018-01", "end": "2021-03"},
            {"company": "Acme Pvt Ltd", "title": "Engineer", "start": "2021-04", "end": None},
        ],
        "education": [
            {"degree": "B.Tech Computer Science", "institution": "IIT Madras", "year": 2018},
            {"degree": "Class XII", "institution": "DAV School", "year": 2014},
            {"degree": "MBA", "institution": None, "year": None},
        ],
    }
    answers = profile_autofill.suggest(parsed, "Priya Raman\npriya@example.com\nEngineer")
    assert answers["total_experience"] == "4 Years 6 Months"
    assert answers["last_company_name"] == "Acme Pvt Ltd"
    assert answers["last_designation"] == "Engineer"
    assert answers["date_of_joining"] == "2021-04-01"
    assert answers["currently_employed"] is True
    assert "date_of_leaving" not in answers
    assert answers["education"]["graduation"] == {
        "course": "B.Tech Computer Science", "institute": "IIT Madras", "year_of_passing": "2018",
    }
    assert answers["education"]["class_xii"]["course"] == "Class XII"
    assert answers["education"]["post_graduation"] == {"course": "MBA"}
    # Pay is never suggested; the candidate states it.
    assert not {"current_ctc", "expected_ctc"} & set(answers)
    assert profile_autofill.suggest({"total_experience_years": 0}, "")["total_experience"] == "Fresher"


def test_a_photo_is_checked_by_its_bytes() -> None:
    assert check_photo(b"\xff\xd8\xff\xe0rest", "me.jpg", "image/jpeg") == "image/jpeg"
    assert check_photo(b"\x89PNG\r\n\x1a\nrest", "me.png", "image/png") == "image/png"
    assert check_photo(b"RIFF\x00\x00\x00\x00WEBPVP8 ", "me.webp", "image/webp") == "image/webp"
    for data, declared in (
        (b"%PDF-1.4", "image/png"),
        (b"\x89PNG\r\n\x1a\n", "image/jpeg"),
        (b"RIFF\x00\x00\x00\x00WAVE", "image/webp"),
        (b"GIF89a", "image/gif"),
    ):
        with pytest.raises(HTTPException):
            check_photo(data, "me", declared)


# ── Over HTTP ────────────────────────────────────────────────────────────────


@pytest.fixture
async def world(monkeypatch):
    from app.api import portal as portal_mod

    async def fake_store(_upload_id, _user):
        return fake_asset("walkthrough")

    monkeypatch.setattr(portal_mod, "_claim_resume", fake_store)
    engine, factory = engine_and_factory()
    employer = await seed_employer(factory)
    candidate = await create_candidate_session(factory, full_name="Walkthrough Candidate")
    try:
        yield factory, employer, candidate
    finally:
        await drop_employer(factory, employer)
        await close_candidate_session(factory, candidate)
        await engine.dispose()


def _http(candidate) -> TestClient:
    return TestClient(app, cookies=candidate.cookies())


def _apply(candidate, job_id):
    with _http(candidate) as http:
        return http.post(
            f"/api/v1/portal/jobs/{job_id}/apply",
            data={"validation": VALIDATION_PAYLOAD, "resume_upload_id": str(uuid.uuid4())},
            headers=candidate.headers(activity=True),
        )


async def test_applying_needs_a_complete_profile_and_snapshots_its_facts(world) -> None:
    factory, employer, candidate = world
    with _http(candidate) as http:
        context = http.get(
            f"/api/v1/portal/jobs/{employer.job_ids[0]}/apply-context",
            headers=candidate.headers(),
        ).json()
    assert context["profile_complete"] is False
    assert "Current CTC" in context["profile_missing"]
    assert [f["key"] for f in context["application_fields"]] == ["role_interest"]

    refused = _apply(candidate, employer.job_ids[0])
    assert refused.status_code == 422
    assert "Complete your profile" in refused.json()["detail"]
    assert await scalar(
        factory, "SELECT count(*) FROM job_candidate_links WHERE candidate_id = :c",
        c=str(candidate.candidate_id),
    ) == 0

    form = await complete_profile(factory, candidate.candidate_id)
    accepted = _apply(candidate, employer.job_ids[0])
    assert accepted.status_code == 201, accepted.text
    stored = await scalar(
        factory, "SELECT validation_json FROM job_candidate_links WHERE id = :l",
        l=accepted.json()["link_id"],
    )
    assert stored["expected_ctc"] == form["expected_ctc"]
    assert stored["notice_period"] == form["notice_period"]
    assert stored[av.DOCUMENTS_KEY] == form[av.DOCUMENTS_KEY]
    assert stored["role_interest"].startswith("The role pairs")
    assert "document_readiness" not in stored


async def test_a_fresher_can_use_no_previous_employer_route(world) -> None:
    factory, _employer, candidate = world
    await scalar(
        factory, "UPDATE candidates SET employment_background = 'fresher', "
        "employment_history_finalized_at = now() WHERE id = :c RETURNING id",
        c=str(candidate.candidate_id),
    )
    with _http(candidate) as http:
        listed = http.get("/api/v1/portal/me/bgv", headers=candidate.headers()).json()
        created = http.post(
            "/api/v1/portal/me/bgv",
            json={"employer_name": "Acme", "departmental_email": "hr@acme.example"},
            headers=candidate.headers(activity=True),
        )
        appended = http.post(
            "/api/v1/bgv/me/employers",
            json={"employer_name": "Acme", "designation": "Engineer",
                  "started_on": "2022-01-01", "ended_on": "2024-01-01",
                  "hr_name": "HR", "hr_email": "hr@acme.example"},
            headers=candidate.headers(activity=True),
        )
    assert listed["background"] == "fresher" and listed["can_add"] is False
    assert created.status_code == 409
    assert appended.status_code in (409, 422)
    assert await scalar(
        factory, "SELECT count(*) FROM bgv_inquiries WHERE candidate_id = :c",
        c=str(candidate.candidate_id),
    ) == 0


async def test_a_consent_is_accepted_and_rejected_with_every_act_kept(world) -> None:
    factory, _employer, candidate = world
    key = "profile_retention"
    await scalar(
        factory, "UPDATE candidates SET consent_databank = true WHERE id = :c RETURNING id",
        c=str(candidate.candidate_id),
    )
    with _http(candidate) as http:
        accepted = http.put(
            f"/api/v1/portal/me/consents/{key}", json={"decision": "accepted"},
            headers=candidate.headers(activity=True),
        )
        rejected = http.put(
            f"/api/v1/portal/me/consents/{key}", json={"decision": "rejected"},
            headers=candidate.headers(activity=True),
        )
        unknown = http.put(
            "/api/v1/portal/me/consents/not_a_consent", json={"decision": "accepted"},
            headers=candidate.headers(activity=True),
        )
    assert accepted.status_code == 200 and rejected.status_code == 200
    assert unknown.status_code == 404
    item = next(i for i in rejected.json()["items"] if i["key"] == key)
    assert item["decision"] == "rejected" and item["consented_at"] is None
    assert await scalar(
        factory, "SELECT count(*) FROM candidate_consents WHERE candidate_id = :c AND item_key = :k",
        c=str(candidate.candidate_id), k=key,
    ) == 0
    decisions = await scalar(
        factory, "SELECT array_agg(decision ORDER BY recorded_at) FROM candidate_consent_events "
        "WHERE candidate_id = :c AND item_key = :k",
        c=str(candidate.candidate_id), k=key,
    )
    assert decisions == ["accepted", "rejected"]
    # The databank reads its own flag; rejecting profile retention clears it.
    assert await scalar(
        factory, "SELECT consent_databank FROM candidates WHERE id = :c",
        c=str(candidate.candidate_id),
    ) is False


async def test_no_inquiry_is_recorded_or_sent_without_the_hr_contact_consent(world) -> None:
    factory, _employer, candidate = world
    await scalar(
        factory, "UPDATE candidates SET employment_background = 'experienced' "
        "WHERE id = :c RETURNING id",
        c=str(candidate.candidate_id),
    )
    body = {"employer_name": "Acme Software", "departmental_email": "hr@acmesoftware.example"}
    with _http(candidate) as http:
        refused = http.post(
            "/api/v1/portal/me/bgv", json=body, headers=candidate.headers(activity=True)
        )
        assert refused.status_code == 409
        assert "Privacy Consent" in refused.json()["detail"]
        assert http.put(
            "/api/v1/portal/me/consents/hr_contact_dpdp", json={"decision": "accepted"},
            headers=candidate.headers(activity=True),
        ).status_code == 200
        created = http.post(
            "/api/v1/portal/me/bgv", json=body, headers=candidate.headers(activity=True)
        )
        assert created.status_code == 201, created.text
        inquiry_id = created.json()["inquiries"][0]["id"]
        assert http.put(
            "/api/v1/portal/me/consents/hr_contact_dpdp", json={"decision": "rejected"},
            headers=candidate.headers(activity=True),
        ).status_code == 200
        dispatched = http.post(
            f"/api/v1/portal/me/bgv/{inquiry_id}/dispatch", headers=candidate.headers(activity=True)
        )
    assert dispatched.status_code == 409
    assert await scalar(
        factory, "SELECT status FROM bgv_inquiries WHERE id = :i", i=inquiry_id
    ) == "collected"


async def test_the_data_copy_is_a_pdf_of_the_callers_data_only(world) -> None:
    factory, _employer, candidate = world
    other = await create_candidate_session(factory, full_name="Somebody Else Entirely")
    try:
        await complete_profile(factory, candidate.candidate_id, declaration_full_name="Owner Of Data")
        await complete_profile(factory, other.candidate_id, declaration_full_name="Not Mine Person")
        with _http(candidate) as http:
            response = http.get("/api/v1/portal/me/data.pdf", headers=candidate.headers())
        assert response.status_code == 200
        assert response.headers["content-type"] == "application/pdf"
        assert response.content.startswith(b"%PDF")
        from pypdf import PdfReader

        text = "".join(page.extract_text() for page in PdfReader(io.BytesIO(response.content)).pages)
        assert "Owner Of Data" in text
        assert "Not Mine Person" not in text and "Somebody Else Entirely" not in text
    finally:
        await close_candidate_session(factory, other)


async def test_a_photo_is_read_by_its_owner_and_a_linked_hiring_team_only(world, monkeypatch) -> None:
    from app.api import auth
    from app.api import portal as portal_mod
    from app.api.deps import ACCESS_COOKIE
    from app.core.db import superadmin_scope
    from app.core.security import AUDIENCE_ORG
    from app.models.enums import Role, UserStatus
    from app.models.user import User

    factory, employer, candidate = world
    store = {"candidate-photos/one": b"\x89PNG\r\n\x1a\nphoto"}
    monkeypatch.setattr(portal_mod.object_storage, "get_bytes", lambda key: store[key])
    await scalar(
        factory, "UPDATE candidates SET photo_key = 'candidate-photos/one', "
        "photo_mime = 'image/png' WHERE id = :c RETURNING id",
        c=str(candidate.candidate_id),
    )
    with _http(candidate) as http:
        own = http.get("/api/v1/portal/me/photo", headers=candidate.headers())
    assert own.status_code == 200 and own.content == store["candidate-photos/one"]

    async def staff_cookie(tenant_id: uuid.UUID) -> tuple[str, uuid.UUID]:
        async with factory() as session:
            async with session.begin():
                async with superadmin_scope(session):
                    user = User(
                        role=Role.client, email=f"staff-{uuid.uuid4().hex[:10]}@photo.test",
                        full_name="Staff", tenant_id=tenant_id, status=UserStatus.active,
                    )
                    session.add(user)
                    await session.flush()
        response = Response()
        await auth._issue_session(response, user, AUDIENCE_ORG)  # noqa: SLF001
        access = next(
            raw.split(";", 1)[0].split("=", 1)[1]
            for raw in response.headers.getlist("set-cookie")
            if raw.startswith(ACCESS_COOKIE + "=")
        )
        employer.extra_users.append(user.id)
        return access, user.id

    access, _ = await staff_cookie(employer.tenant_id)
    url = f"/api/v1/candidates/{candidate.candidate_id}/photo"
    with TestClient(app, cookies={ACCESS_COOKIE: access}) as http:
        before = http.get(url)
    assert before.status_code == 404, "a team the candidate never applied to sees nothing"

    await complete_profile(factory, candidate.candidate_id)
    assert _apply(candidate, employer.job_ids[0]).status_code == 201
    with TestClient(app, cookies={ACCESS_COOKIE: access}) as http:
        after = http.get(url)
    assert after.status_code == 200 and after.content == store["candidate-photos/one"]
    assert after.headers["content-type"] == "image/png"

    # Rejecting the consent to photos and records being accessed hides it.
    with _http(candidate) as http:
        assert http.put(
            "/api/v1/portal/me/consents/media_and_records_access",
            json={"decision": "rejected"}, headers=candidate.headers(activity=True),
        ).status_code == 200
    with TestClient(app, cookies={ACCESS_COOKIE: access}) as http:
        withdrawn = http.get(url)
    assert withdrawn.status_code == 404
    stored = await row(
        factory, "SELECT photo_key FROM candidates WHERE id = :c", c=str(candidate.candidate_id)
    )
    assert stored["photo_key"] == "candidate-photos/one"
