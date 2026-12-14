"""Administrator GET, registered before the company route's unknown-id fallback."""
from pathlib import Path

from fastapi import FastAPI, HTTPException, Response

from . import company_registry, issuer_engine


def add_routes(app: FastAPI, *, company_sources: Path, fcx_sources: Path,
               company_research: Path | None = None, fcx_research: Path | None = None) -> None:
    roots = {"valero": (company_research, company_sources), "fcx": (fcx_research, fcx_sources)}

    @app.get("/api/companies/exposure")
    def company_exposure(response: Response, company: str = "valero") -> dict:
        response.headers["Cache-Control"] = "private, no-store"
        if company not in roots:
            raise HTTPException(404, "There is no exposure comparison for this company.")
        research, sources = roots[company]
        try:
            return issuer_engine.exposure(company, research or company_registry.company(company).research, sources)
        except company_registry.CompanyRefused as exc:
            raise HTTPException(exc.status, "The local company package failed verification.") from None
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError) as exc:
            raise HTTPException(500, f"The local company files could not be read ({type(exc).__name__}).") from None
