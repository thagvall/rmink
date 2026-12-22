"""FastAPI application for the rmink web UI."""

from __future__ import annotations

import base64
import io
import os
import re
import shutil
import tempfile
import time
import zipfile
from dataclasses import dataclass
from pathlib import Path
from typing import Annotated

import anyio
import pymupdf
from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import ValidationError
from starlette.background import BackgroundTask

from rmink import api, cloud
from rmink.devices import all_devices
from rmink.ingest import BUILTIN_SUFFIXES, parse_page_ranges, plugin_suffixes
from rmink.options import ConvertOptions, ConvertResult, Shading
from rmink.package.rmdoc import repair_rmdoc
from rmink.support import demo_url, source_url, support_url
from rmink.web import rounds

_STATIC = Path(__file__).parent / "static"
_FONT = re.compile(r"[a-z0-9-]+\.woff2")
_ALLOWED = BUILTIN_SUFFIXES | plugin_suffixes()
_PREVIEW_WIDTH = 720
_STYLE_WIDTH = 320

# Module level so FastAPI can resolve the (string) annotations.
Files = Annotated[list[UploadFile], File()]
Opt = Annotated[str | None, Form()]


@dataclass(frozen=True)
class Limits:
    max_upload_bytes: int
    max_files: int
    max_pages: int
    timeout_s: float
    concurrency: int

    @classmethod
    def from_env(cls) -> Limits:
        env = os.environ.get
        return cls(
            max_upload_bytes=int(float(env("RMINK_MAX_UPLOAD_MB", "25")) * 1_000_000),
            max_files=int(env("RMINK_MAX_FILES", "20")),
            max_pages=int(env("RMINK_MAX_PAGES", "40")),
            timeout_s=float(env("RMINK_TIMEOUT_S", "120")),
            concurrency=int(env("RMINK_CONCURRENCY", "2")),
        )


def _page(name: str) -> str:
    """One of the tool's own pages, with the pictures it shares with the site filled in:
    {{hand}} is the empty preview and {{hegwaldr}} the logo that signs the page.
    promo/site/build.py writes both files."""
    page = (_STATIC / name).read_text(encoding="utf-8")
    for key in ("hand", "hegwaldr"):
        mark = "{{" + key + "}}"
        if mark in page:
            page = page.replace(mark, (_STATIC / f"{key}.svg").read_text(encoding="utf-8"))
    return page


def _safe_stem(name: str) -> str:
    stem = Path(name or "notebook").stem
    return re.sub(r"[^\w\- .]+", "", stem).strip() or "notebook"


def _safe_name(name: str) -> str:
    """A notebook name typed by the user: unlike a file name, its dots are
    part of it ("Test 2.15.0")."""
    return re.sub(r"[^\w\- .]+", "", name).strip() or "notebook"


def _data_url(image) -> str:
    buf = io.BytesIO()
    image.save(buf, "PNG", optimize=True)
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


def create_app(limits: Limits | None = None) -> FastAPI:
    limits = limits or Limits.from_env()
    limiter = anyio.CapacityLimiter(limits.concurrency)
    # Extracted lines by image and line settings: changing the shading, its
    # density or contrast, or downloading what the preview showed, reuses them
    # instead of redoing most of the work.
    lines = api.LineCache()
    app = FastAPI(title="rmink", docs_url="/api/docs", redoc_url=None)

    async def _save_uploads(files: list[UploadFile], workdir: Path) -> list[Path]:
        if not files:
            raise HTTPException(400, "Inga filer laddades upp")
        if len(files) > limits.max_files:
            raise HTTPException(413, f"Högst {limits.max_files} filer åt gången")
        paths, total = [], 0
        for i, f in enumerate(files):
            suffix = Path(f.filename or "").suffix.lower()
            if suffix not in _ALLOWED:
                raise HTTPException(415, f"Filtypen stöds inte: {f.filename}")
            # Uploaded names never touch the filesystem; only index + suffix.
            dest = workdir / f"{i:03d}_{_safe_stem(f.filename)[:60]}{suffix}"
            with dest.open("wb") as out:
                while chunk := await f.read(1 << 20):
                    total += len(chunk)
                    if total > limits.max_upload_bytes:
                        mb = limits.max_upload_bytes / 1e6
                        raise HTTPException(413, f"Uppladdningen är större än {mb:.0f} MB")
                    out.write(chunk)
            paths.append(dest)
        return paths

    def _check_pages(paths: list[Path], pages: str | None) -> None:
        count = 0
        for p in paths:
            if p.suffix.lower() == ".pdf":
                try:
                    with pymupdf.open(p) as doc:
                        count += len(parse_page_ranges(pages, doc.page_count))
                except Exception as e:
                    raise HTTPException(
                        422, f"Det gick inte att läsa PDF-filen: {p.name[4:]}"
                    ) from e
            else:
                count += 1
        if count > limits.max_pages:
            raise HTTPException(
                413,
                f"{count} sidor begärda; gränsen är {limits.max_pages}. "
                "Välj sidor under PDF-sidor.",
            )

    def _options(**kw) -> ConvertOptions:
        try:
            return ConvertOptions(**{k: v for k, v in kw.items() if v not in (None, "")})
        except ValidationError as e:
            raise HTTPException(422, e.errors(include_url=False)) from e

    async def _run(fn, *args):
        try:
            with anyio.fail_after(limits.timeout_s):
                return await anyio.to_thread.run_sync(fn, *args, limiter=limiter)
        except TimeoutError as e:
            raise HTTPException(504, "Omvandlingen tog för lång tid; prova med färre sidor") from e
        except (ValueError, FileNotFoundError, RuntimeError) as e:
            raise HTTPException(422, str(e)) from e

    # The hosted site has its home page at / and the tool at /app; everywhere
    # else (`rmink web`, Docker) the tool is both.
    @app.get("/", response_class=HTMLResponse)
    @app.get("/app", response_class=HTMLResponse)
    def index(request: Request) -> str:
        # Link previews (LinkedIn and others) need absolute URLs; behind a proxy
        # such as Vercel the original scheme and host are in the forwarded headers.
        h = request.headers
        scheme = h.get("x-forwarded-proto", request.url.scheme).split(",")[0].strip()
        host = h.get("x-forwarded-host", h.get("host", request.url.netloc)).split(",")[0].strip()
        return _page("index.html").replace("{{base}}", f"{scheme}://{host}")

    # The brand's typefaces. The hosted site has them as plain files; here they come
    # from the package, so that `rmink web` looks the same.
    @app.get("/fonts/{name}")
    def font(name: str) -> FileResponse:
        path = _STATIC / "fonts" / name
        if not _FONT.fullmatch(name) or not path.is_file():
            raise HTTPException(404, "Typsnittet finns inte")
        cache = {"Cache-Control": "public, max-age=31536000, immutable"}
        return FileResponse(path, media_type="font/woff2", headers=cache)

    @app.get("/og.jpg")
    def og_image() -> FileResponse:
        return FileResponse(_STATIC / "og.jpg", media_type="image/jpeg")

    @app.get("/api/devices")
    def devices() -> list[dict]:
        return [
            {
                "key": d.key,
                "name": d.name,
                "width": d.width,
                "height": d.height,
                "color": d.color,
                "verified": d.verified,
            }
            for d in all_devices().values()
        ]

    @app.get("/api/limits")
    def get_limits() -> dict:
        return {
            "max_upload_mb": limits.max_upload_bytes / 1e6,
            "max_files": limits.max_files,
            "max_pages": limits.max_pages,
            "accept": sorted(_ALLOWED),
            "support_url": support_url(),
            "source_url": source_url(),
            "demo_url": demo_url(),
            "cloud": cloud.find_rmapi() is not None,
            "cloud_connect_url": cloud.CONNECT_URL,
        }

    @app.post("/api/repair")
    async def repair(file: Annotated[UploadFile, File()]) -> FileResponse:
        """Fix a notebook that a Mac unpacked and re-zipped into a folder."""
        tmp = Path(tempfile.mkdtemp(prefix="rmink-"))
        try:
            src = tmp / "upload.zip"
            size = 0
            with src.open("wb") as out:
                while chunk := await file.read(1 << 20):
                    size += len(chunk)
                    if size > limits.max_upload_bytes:
                        raise HTTPException(413, "Filen är för stor")
                    out.write(chunk)
            stem = _safe_stem((file.filename or "notebook").removesuffix(".zip"))
            dst = tmp / f"{stem}.rmdoc"
            try:
                repair_rmdoc(src, dst)
            except (ValueError, zipfile.BadZipFile) as e:
                raise HTTPException(
                    422, f"Inte ett arkiv med en reMarkable-anteckningsbok: {e}"
                ) from e
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
        return FileResponse(
            dst,
            media_type="application/octet-stream",
            filename=dst.name,
            background=BackgroundTask(shutil.rmtree, tmp, ignore_errors=True),
        )

    @app.get("/thanks", response_class=HTMLResponse)
    def thanks() -> str:
        return _page("thanks.html")

    @app.post("/api/preview")
    async def preview(
        files: Files,
        device: Opt = None,
        mode: Opt = None,
        colors: Opt = None,
        fill: Opt = None,
        fit: Opt = None,
        threshold: Opt = None,
        simplify: Opt = None,
        pen: Opt = None,
        width: Opt = None,
        shading: Opt = None,
        shade_density: Opt = None,
        shade_contrast: Opt = None,
        pages: Opt = None,
    ) -> dict:
        opts = _options(
            device=device, mode=mode, colors=colors, fill=fill, fit=fit,
            threshold=threshold, simplify=simplify, pen=pen, width=width, shading=shading,
            shade_density=shade_density, shade_contrast=shade_contrast, pages=pages,
        )  # fmt: skip
        with tempfile.TemporaryDirectory(prefix="rmink-") as tmp:
            paths = await _save_uploads(files, Path(tmp))
            _check_pages(paths, opts.pages)
            start = time.perf_counter()
            hits = lines.hits
            rendered = await _run(api.render, paths, opts, lines, False)
            took = time.perf_counter() - start

        out_pages = []
        for label, page, img in zip(
            rendered.labels, rendered.document.pages, rendered.images, strict=True
        ):
            thumb = img.copy()
            thumb.thumbnail((_PREVIEW_WIDTH, _PREVIEW_WIDTH * 4))
            out_pages.append(
                {
                    # Strip the "000_" upload prefix from labels.
                    "label": re.sub(r"^\d{3}_", "", label),
                    "strokes": len(page.strokes),
                    "points": page.point_count,
                    "image": _data_url(thumb),
                }
            )
        return {
            "device": rendered.device.key,
            "pages": out_pages,
            "warnings": rendered.warnings,
            "seconds": round(took, 2),
            "reused_lines": lines.hits > hits,
        }

    @app.post("/api/preview-styles")
    async def preview_styles(
        files: Files,
        device: Opt = None,
        mode: Opt = None,
        colors: Opt = None,
        fill: Opt = None,
        fit: Opt = None,
        threshold: Opt = None,
        simplify: Opt = None,
        pen: Opt = None,
        width: Opt = None,
        shade_density: Opt = None,
        shade_contrast: Opt = None,
        styles: Opt = None,
    ) -> dict:
        """The first file's first page once per shading style in ``styles``
        (comma separated, default all), as small images. Vector files (PDF/SVG)
        have no shading and give an empty list."""
        try:
            chosen = [Shading(v) for v in styles.split(",") if v] if styles else list(Shading)
        except ValueError as e:
            raise HTTPException(422, f"Okänd skuggstil i {styles!r}") from e
        opts = _options(
            device=device, mode=mode, colors=colors, fill=fill, fit=fit, threshold=threshold,
            simplify=simplify, pen=pen, width=width, shade_density=shade_density,
            shade_contrast=shade_contrast, pages="1",
        )  # fmt: skip
        with tempfile.TemporaryDirectory(prefix="rmink-") as tmp:
            paths = await _save_uploads(files[:1], Path(tmp))
            if paths[0].suffix.lower() in (".pdf", ".svg"):
                return {"styles": []}
            start = time.perf_counter()
            previews = await _run(api.style_previews, paths[0], opts, chosen, lines)
            took = time.perf_counter() - start
        out = []
        for p in previews:
            thumb = p.image.copy()
            thumb.thumbnail((_STYLE_WIDTH, _STYLE_WIDTH * 4))
            out.append(
                {
                    "style": p.style.value,
                    "strokes": p.strokes,
                    "points": p.points,
                    "image": _data_url(thumb),
                }
            )
        return {"styles": out, "seconds": round(took, 2)}

    async def _build(files: list[UploadFile], name: str | None, **kw) -> tuple[Path, ConvertResult]:
        """Convert uploads into one notebook in a new temp dir the caller removes."""
        tmp = Path(tempfile.mkdtemp(prefix="rmink-"))
        try:
            paths = await _save_uploads(files, tmp)
            notebook = _safe_name(name) if name else _safe_stem(files[0].filename)
            opts = _options(name=notebook, **kw)
            _check_pages(paths, opts.pages)
            out = tmp / f"{notebook}.rmdoc"
            return tmp, await _run(api.convert, paths, out, opts, None, lines)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise

    @app.post("/api/convert")
    async def convert(
        files: Files,
        name: Opt = None,
        device: Opt = None,
        mode: Opt = None,
        colors: Opt = None,
        fill: Opt = None,
        fit: Opt = None,
        threshold: Opt = None,
        simplify: Opt = None,
        pen: Opt = None,
        width: Opt = None,
        shading: Opt = None,
        shade_density: Opt = None,
        shade_contrast: Opt = None,
        pages: Opt = None,
    ) -> FileResponse:
        tmp, result = await _build(
            files, name, device=device, mode=mode, colors=colors, fill=fill, fit=fit,
            threshold=threshold, simplify=simplify, pen=pen, width=width, shading=shading,
            shade_density=shade_density, shade_contrast=shade_contrast, pages=pages,
        )  # fmt: skip
        headers = {"X-Rmink-Warnings": str(len(result.warnings))}
        return FileResponse(
            result.path,
            # Not application/zip: Safari on macOS unpacks zips it downloads, which
            # turns the notebook into a folder the tablet cannot import.
            media_type="application/octet-stream",
            filename=result.path.name,
            headers=headers,
            background=BackgroundTask(shutil.rmtree, tmp, ignore_errors=True),
        )

    def _require_cloud() -> None:
        if not cloud.find_rmapi():
            raise HTTPException(503, "Skicka till reMarkable är inte inställt på den här servern")

    @app.post("/api/cloud/connect")
    async def cloud_connect(code: Annotated[str, Form()]) -> dict:
        _require_cloud()
        try:
            token = await anyio.to_thread.run_sync(cloud.connect, code)
        except ValueError as e:
            raise HTTPException(422, str(e)) from e
        except cloud.CloudError as e:
            raise HTTPException(502, str(e)) from e
        return {"token": token}

    @app.post("/api/cloud/send")
    async def cloud_send(
        files: Files,
        token: Annotated[str, Form()],
        name: Opt = None,
        device: Opt = None,
        mode: Opt = None,
        colors: Opt = None,
        fill: Opt = None,
        fit: Opt = None,
        threshold: Opt = None,
        simplify: Opt = None,
        pen: Opt = None,
        width: Opt = None,
        shading: Opt = None,
        shade_density: Opt = None,
        shade_contrast: Opt = None,
        pages: Opt = None,
    ) -> dict:
        _require_cloud()
        tmp, result = await _build(
            files, name, device=device, mode=mode, colors=colors, fill=fill, fit=fit,
            threshold=threshold, simplify=simplify, pen=pen, width=width, shading=shading,
            shade_density=shade_density, shade_contrast=shade_contrast, pages=pages,
        )  # fmt: skip
        try:
            sent = await anyio.to_thread.run_sync(cloud.put, result.path, token)
        except cloud.CloudAuthError as e:
            raise HTTPException(401, str(e)) from e
        except cloud.CloudExistsError as e:
            raise HTTPException(409, str(e)) from e
        except cloud.CloudError as e:
            raise HTTPException(502, str(e)) from e
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        return {"name": sent, "warnings": len(result.warnings)}

    # Revision rounds for drawings: owner-only, and only when configured.
    if rounds.enabled():
        app.include_router(rounds.router())
        from rmink.web import calendar

        app.include_router(calendar.router())

    return app
