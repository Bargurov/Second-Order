"""The FCX company page's routes (company_research_view, company_scenarios), added to the app by create_app.

GET /api/companies/fcx returns the whole view: the committed research package, with its four retained documents
verified on every read. POST /api/companies/fcx/scenario computes one scenario of the Scenarios tab on the records
verified now, and writes and stores nothing. Both are /api routes, so the app's access check keeps them to
administrators; the POST accepts only same-origin JSON from this server's own page with the scenario action header
(api.check_local_write). Nothing here fetches, calls a model or costs anything. A refusal keeps its status; a local read
error or a record that breaks while the view is built is a 500 naming the exception type only.
"""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request, Response

from . import company_registry, company_research_view, company_scenarios, company_valero_view

SCENARIO_HEADER = "x-second-order-scenario"
SUBJECT = "Company scenarios"
MAX_BODY = 4_000


def _served(call, *args):
    try:
        return call(*args)
    except (company_research_view.CompanyRefused, company_registry.CompanyRefused) as exc:
        raise HTTPException(exc.status, str(exc)) from None
    except OSError as exc:
        raise HTTPException(500, f"The local research files could not be read ({type(exc).__name__})") from None
    except (ValueError, KeyError, TypeError) as exc:
        raise HTTPException(500, f"The local research files are malformed ({type(exc).__name__})") from None


def _company_page(response: Response, read, research: Path, sources: Path) -> dict:
    """Keep display approval separate from the original, byte-pinned research reply."""
    body, approved_on = _served(read, research, sources)
    if approved_on:
        response.headers["X-Company-Display-Approved-On"] = approved_on
    return body


def add_routes(app: FastAPI, research: Path, sources_root: Path, check_local_write, limited_body,
               valero_research: Path | None = None, valero_sources: Path | None = None) -> None:
    valero_research = valero_research or company_registry.COMPANIES["valero"].research
    valero_sources = valero_sources or company_registry.COMPANIES["valero"].sources

    @app.get("/api/companies/fcx")
    def company_fcx(response: Response) -> dict:
        return _company_page(response, company_research_view.view_with_approval, research, sources_root)

    @app.post("/api/companies/fcx/scenario")
    async def company_fcx_scenario(request: Request) -> dict:
        """One scenario computed exactly on the verified records; writes nothing, stores nothing."""
        check_local_write(request, SCENARIO_HEADER, SUBJECT)
        raw = await limited_body(request, MAX_BODY, "scenario request")
        try:
            body = company_research_view._strict(raw.decode("utf-8"), "The scenario request")
        except (UnicodeDecodeError, company_research_view.CompanyRefused):
            raise HTTPException(400, "The scenario request is not one strict JSON object") from None
        return _served(company_scenarios.compute, body, research, sources_root)

    @app.get("/api/companies/valero")
    def company_valero(response: Response) -> dict:
        """Valero's page (company-research-0.3), read-only: there is no Valero scenario route."""
        return _company_page(response, company_valero_view.view_with_approval, valero_research, valero_sources)

    @app.get("/api/companies/{company_id}")
    def company_unknown(company_id: str) -> dict:
        """Any other address is a 404 refusal from the registry (the listed companies have their own routes above)."""
        return _served(company_registry.company, company_id)
