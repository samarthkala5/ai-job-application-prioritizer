"""HTTP routes. Run with `python -m api.main` (binds to 127.0.0.1:4101)."""

from __future__ import annotations

import logging
import os
from datetime import date
from typing import Annotated, Literal

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field

from api import core

log = logging.getLogger("prioritizer.api")

MAX_UPLOAD_BYTES = 5 * 1024 * 1024
MAX_CSV_BYTES = 1024 * 1024

app = FastAPI(title="Job Prioritizer API", docs_url=None, redoc_url=None, openapi_url=None)

ResumeText = Annotated[str, Field(max_length=core.MAX_RESUME_CHARS)]


class ProfileRequest(BaseModel):
    resume_text: ResumeText


class RankRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_text: ResumeText
    lanes: list[str] | None = Field(default=None, max_length=40)
    job_type: str = "Any type"
    region: str = "Anywhere"
    title: str | None = Field(default=None, max_length=200)
    add_skills: list[str] = Field(default_factory=list, max_length=100)


class CliRankRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    resume_text: ResumeText
    top: int = Field(default=12, ge=1, le=100)


class View(BaseModel):
    """The fields build_csv reads."""

    model_config = ConfigDict(extra="allow")

    title: str
    company: str
    tier: Literal[1, 2, 3]
    tier_label: str
    skill_overlap: float
    missing_count: int
    matched: list[str]
    missing: list[str]
    score: float | None
    semantic: float | None
    experience: float | None
    title_match: float | None
    url: str
    source: str


class ShortlistRequest(BaseModel):
    views: list[View] = Field(max_length=500)


Cell = Annotated[str, Field(max_length=2000)] | None


class Row(BaseModel):
    Job: Cell = None
    Company: Cell = None
    Lane: Cell = None
    Status: Cell = None
    applied_on: Cell = Field(default=None, alias="Applied on")
    follow_up: Cell = Field(default=None, alias="Follow up")
    Notes: Cell = None
    Link: Cell = None


class RowsRequest(BaseModel):
    rows: list[Row] = Field(max_length=1000)

    def dicts(self) -> list[dict]:
        return [r.model_dump(by_alias=True) for r in self.rows]


def _error(status: int, message: str) -> JSONResponse:
    return JSONResponse({"error": message}, status_code=status)


@app.exception_handler(core.ResumeError)
async def _resume_error(_: Request, exc: core.ResumeError) -> JSONResponse:
    return _error(422, str(exc))


@app.exception_handler(RequestValidationError)
async def _invalid(_: Request, exc: RequestValidationError) -> JSONResponse:
    # Field paths only: the default body would echo the resume back.
    fields = sorted({".".join(str(p) for p in e["loc"]) for e in exc.errors()})
    return _error(422, f"Invalid request: {', '.join(fields)}")


@app.exception_handler(Exception)
async def _crash(_: Request, exc: Exception) -> JSONResponse:
    log.error("request failed: %s", type(exc).__name__)
    return _error(500, "Something went wrong while handling the request.")


async def _body(request: Request, limit: int) -> bytes:
    data = bytearray()
    async for chunk in request.stream():
        data.extend(chunk)
        if len(data) > limit:
            raise _TooLarge
    return bytes(data)


class _TooLarge(Exception):
    pass


@app.exception_handler(_TooLarge)
async def _too_large(_: Request, __: _TooLarge) -> JSONResponse:
    return _error(413, "That file is too large.")


@app.get("/api/health")
def health() -> dict:
    return {"status": "ok", "offline": core.offline()}


@app.get("/api/meta")
def meta() -> dict:
    return core.meta()


@app.post("/api/resume/parse")
async def parse(
    request: Request, kind: Annotated[Literal["pdf", "docx"], Query(alias="type")]
) -> dict:
    data = await _body(request, MAX_UPLOAD_BYTES)
    return {"text": core.parse_resume(data, kind)}


@app.post("/api/profile")
def profile(body: ProfileRequest) -> dict:
    return core.profile(body.resume_text)


@app.post("/api/rank")
def rank(body: RankRequest) -> dict:
    return core.rank_shortlist(
        body.resume_text,
        body.lanes,
        body.job_type,
        body.region,
        body.title,
        body.add_skills,
    )


@app.post("/api/rank/cli")
def rank_cli(body: CliRankRequest) -> dict:
    return core.rank_like_cli(body.resume_text, body.top)


def _csv(data: bytes, name: str) -> Response:
    return Response(
        data,
        media_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{name}"'},
    )


@app.post("/api/shortlist.csv")
def shortlist_csv(body: ShortlistRequest) -> Response:
    return _csv(core.build_csv([v.model_dump() for v in body.views]), "job_shortlist.csv")


@app.post("/api/tracker/metrics")
def metrics(body: RowsRequest) -> dict:
    return core.tracker_metrics(body.dicts(), today=date.today())


@app.post("/api/tracker.csv")
def export_tracker(body: RowsRequest) -> Response:
    return _csv(core.tracker_csv(body.dicts()), "application_tracker.csv")


@app.post("/api/tracker/import")
async def import_tracker(request: Request) -> dict:
    rows = core.tracker_from_csv(await _body(request, MAX_CSV_BYTES))
    for row in rows:
        for column in ("Applied on", "Follow up"):
            row[column] = row[column].isoformat() if row[column] else None
    return {"rows": rows}


def main() -> None:
    import uvicorn

    uvicorn.run(
        app,
        host=os.environ.get("API_HOST", "127.0.0.1"),
        port=int(os.environ.get("API_PORT", "4101")),
    )


if __name__ == "__main__":
    main()
