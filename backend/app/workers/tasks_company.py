"""The Company Profile research task (owner walkthrough 2026-12-21).

Its own module for the reason `tasks_leadership` has one; `workers/tasks.py`
imports it, which is what registers it.

WHY IT IS DISPATCHED
--------------------
Deep research is a dozen searches, a site-scoped search, the company's own
pages read in full, then a grounded writing loop of up to three attempts. The
writing loop alone may take minutes, well past the load balancer's 65-second
idle timeout that the in-request version raced (rule 4). So the route answers
202 with a task id and the page polls `GET /companies/me/profile/research/{id}`.

WHY THE RESULT RIDES THE RUN-STATUS RECORD AND NOT A TABLE
-----------------------------------------------------------
A draft is a proposal the recruiter applies by saving; a table row holding it
would be a draft saved by another name. The run-status record is transient
(six hours) and carries the owner and tenant, so the poll route answers only
the person who asked.
"""
from __future__ import annotations

import uuid

from app.core.db import commit_before_model_calls
from app.workers.registry import Queue, task
from app.workers.runtime import _run, tenant_worker_session

RESEARCH_TASK = "pickready.research_company_profile"


@task(name=RESEARCH_TASK, queue=Queue.WAITING_PERSON, rls="tenant")
def research_company_profile(user_id: str, tenant_id: str):
    """Research one company and return the draft. Writes only the audit row.

    ONE attempt: a failed run is a state the recruiter sees (they run it again
    or write the sections), and a retry would spend a second research nobody
    is waiting for.
    """
    from app.models.tenant import Tenant
    from app.services import company_research, generation_sufficiency
    from app.services.audit import audit

    async def _task() -> dict:
        tenant_uuid = uuid.UUID(str(tenant_id))
        async with tenant_worker_session(tenant_uuid) as session:
            tenant = await session.get(Tenant, tenant_uuid)
            # REL-D12: no transaction is held across the research.
            async with commit_before_model_calls(session):
                draft = await company_research.research_company(
                    session,
                    company_research.CompanyFacts(
                        name=tenant.name if tenant else "",
                        website=(tenant.research_website or tenant.website_domain)
                        if tenant
                        else None,
                        headquarters=tenant.headquarters if tenant else None,
                        industry=tenant.industry if tenant else None,
                        branches=tenant.branches if tenant else None,
                        employee_band=tenant.employee_band if tenant else None,
                    ),
                )
            await audit(
                session,
                tenant_id=tenant_uuid,
                actor_user_id=uuid.UUID(str(user_id)),
                action="company_profile_researched",
                target_type="tenant",
                target_id=tenant_uuid,
                metadata={"sources": draft.sources, "degraded": draft.degraded},
            )
            await session.commit()
        return {
            "owner_user_id": str(user_id),
            "tenant_id": str(tenant_id),
            "about_company": draft.about_company,
            "work_life": draft.work_life,
            "benefits": draft.benefits,
            "sources": draft.sources,
            "degraded": draft.degraded,
            "message": draft.message,
            "empty_state_keys": draft.empty_state_keys,
            # The sentence per refused section, from the one catalogue, so the
            # page prints the server's words beside the field.
            "section_messages": {
                section: generation_sufficiency.empty_state_copy(key)
                for section, key in draft.empty_state_keys.items()
            },
        }

    return _run(_task())
