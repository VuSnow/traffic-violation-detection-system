"""GET /api/cases/{case_id}/files/{name}: one evidence file, once the session is checked (design, Section 8.5).
Part 8 adds the review routes here."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from tvd_review.cases.models import Case
from tvd_review.dependencies import CurrentUser, Db
from tvd_review.schemas import ErrorMessage

router = APIRouter(tags=["cases"])

EvidenceFileName = Literal["clip.mp4", "before.jpg", "entry.jpg", "after.jpg", "estimated_entry.jpg", "first_seen.jpg", "plate.png"]
MEDIA_TYPES = {".mp4": "video/mp4", ".jpg": "image/jpeg", ".png": "image/png"}


def kept_files(evidence: dict[str, Any]) -> set[str]:
    names = {evidence.get("clip"), evidence.get("plate"), *(frame["file"] for frame in evidence.get("frames", []))}
    return {name for name in names if name}


@router.get("/api/cases/{case_id}/files/{name}", responses={401: {"model": ErrorMessage}, 404: {"model": ErrorMessage}})
def case_file(case_id: int, name: EvidenceFileName, request: Request, db: Db, user: CurrentUser) -> FileResponse:
    """FileResponse answers range requests, so the browser can seek in the clip."""
    storage = request.app.state.storage
    case = db.get(Case, case_id)
    path = storage.path(storage.case_file(case_id, name))
    if case is None or name not in kept_files(case.evidence) or not path.is_file():
        raise HTTPException(404, f"Case {case_id} has no file {name}")
    return FileResponse(path, media_type=MEDIA_TYPES[path.suffix])
