"""FastAPI app: public single-school check page + JSON/CSV API + batch export."""

from __future__ import annotations

import csv
import io

from fastapi import Depends, FastAPI, Query, Request
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from fastapi.templating import Jinja2Templates

from . import __version__, config, db, service

app = FastAPI(title="dichiara-check", version=__version__)
templates = Jinja2Templates(directory=str(config.BASE_DIR / "templates"))


def get_conn():
    conn = db.connect()
    db.init_db(conn)
    try:
        yield conn
    finally:
        conn.close()


@app.get("/", response_class=HTMLResponse)
def index(request: Request, q: str | None = None, conn=Depends(get_conn)):
    results = service.find_schools(conn, q) if q else []
    return templates.TemplateResponse(
        request,
        "index.html",
        {"q": q or "", "results": results, "stats": service.stats(conn)},
    )


@app.get("/school/{code}", response_class=HTMLResponse)
async def school_page(request: Request, code: str, conn=Depends(get_conn)):
    result = await service.check_school(conn, code)
    if result is None:
        return templates.TemplateResponse(
            request,
            "index.html",
            {"q": code, "results": [], "stats": service.stats(conn), "not_found": True},
            status_code=404,
        )
    return templates.TemplateResponse(request, "result.html", {"r": result})


@app.get("/api/search")
def api_search(q: str = Query(..., min_length=2), conn=Depends(get_conn)):
    return {"results": service.find_schools(conn, q)}


@app.get("/api/check/{code}")
async def api_check(code: str, refresh: bool = False, conn=Depends(get_conn)):
    result = await service.check_school(conn, code, use_cache=not refresh)
    if result is None:
        return JSONResponse({"error": "school_not_found", "code": code}, status_code=404)
    return result


@app.get("/api/stats")
def api_stats(conn=Depends(get_conn)):
    return service.stats(conn)


@app.get("/api/export")
def api_export(fmt: str = "json", conn=Depends(get_conn)):
    rows = service.export_rows(conn)
    if fmt == "csv":
        buf = io.StringIO()
        if rows:
            writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()))
            writer.writeheader()
            writer.writerows(rows)
        return StreamingResponse(
            iter([buf.getvalue()]),
            media_type="text/csv",
            headers={"Content-Disposition": "attachment; filename=dichiara-check.csv"},
        )
    return {"count": len(rows), "rows": rows}


@app.get("/healthz")
def healthz():
    return {"status": "ok", "version": __version__}
