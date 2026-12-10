"""``rmink studio``: the converter as a process a front end keeps open.

One JSON object per line on stdin, one per line back on stdout::

    {"id": 1, "op": "hello"}
    {"id": 1, "ok": true, "version": "2.27.0", "protocol": 1, ...}

Unlike the web API it answers with the strokes themselves, not pictures of
them, and with the lines and the shading apart. A front end draws the page
itself, keeps the lines while the shading changes (``have``), and the line
cache stays warm for as long as the process lives.

Operations: ``hello``, ``page``, ``tone``, ``build``, ``library``, ``recipes``,
``recipe_save``, ``recipe_delete``, ``tree``, ``notebook``. A failure answers ``{"ok": false,
"error": "..."}`` and the process goes on.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import re
import sys
import time
from collections import OrderedDict
from pathlib import Path

import numpy as np
from PIL import Image

from rmink import api, recipes
from rmink.devices import all_devices, get_device
from rmink.extract.tone import device_tone
from rmink.ingest import RasterSource, Source, load
from rmink.ingest.rm import read_rmdoc
from rmink.model import Document
from rmink.options import ConvertOptions, FillMode, Mode, PenChoice, Shading

PROTOCOL = 1
# Decoded sources kept between calls, so a new setting does not read the file again.
_SOURCES = 16
# Notebooks from the tablet kept read, so turning its pages does not read it again.
_NOTEBOOKS = 6
# "Garage r03 · 2 frågor", "Bastu r00 handritning_2": the drawing, its round, the rest.
_ROUND = re.compile(r"^(?P<base>.+?) r(?P<round>\d{2,3})(?P<note>(?:[ _].*)?)$")


class Engine:
    def __init__(self, cache_size: int = 48) -> None:
        self.cache = api.LineCache(cache_size)
        self._sources: OrderedDict[tuple, list[Source]] = OrderedDict()
        self._notebooks: OrderedDict[tuple, Document] = OrderedDict()

    # -- plumbing ---------------------------------------------------------

    def handle(self, request: dict) -> dict:
        reply: dict = {"id": request.get("id")}
        op = request.get("op")
        method = getattr(self, f"op_{op}", None) if isinstance(op, str) else None
        if method is None:
            return {**reply, "ok": False, "error": f"Okänd operation: {op!r}"}
        try:
            return {**reply, "ok": True, **method(request)}
        except Exception as e:  # the front end shows it; the process stays up
            return {**reply, "ok": False, "error": str(e) or type(e).__name__}

    def _source(self, path: Path, opts: ConvertOptions, index: int = 0) -> Source:
        if not path.is_file():
            raise FileNotFoundError(f"Filen finns inte: {path}")
        stat = path.stat()
        key = (str(path), stat.st_mtime_ns, stat.st_size, opts.mode.value, opts.pages)
        sources = self._sources.get(key)
        if sources is None:
            sources = load(path, opts.mode.value, opts.pages)
            self._sources[key] = sources
            while len(self._sources) > _SOURCES:
                self._sources.popitem(last=False)
        else:
            self._sources.move_to_end(key)
        if not 0 <= index < len(sources):
            raise ValueError(f"{path.name} har ingen sida {index + 1}")
        return sources[index]

    @staticmethod
    def _options(request: dict) -> ConvertOptions:
        return ConvertOptions(**(request.get("options") or {}))

    # -- operations -------------------------------------------------------

    def op_hello(self, request: dict) -> dict:
        from importlib import metadata

        from rmink import transport

        try:
            version = metadata.version("rmink")
        except metadata.PackageNotFoundError:
            version = "unknown"
        try:
            via = transport.spec() or ("cloud" if transport.default() else None)
        except Exception:
            via = None
        return {
            "version": version,
            "protocol": PROTOCOL,
            "workdir": str(workdir()),
            "devices": [
                {
                    "key": d.key,
                    "name": d.name,
                    "width": d.width,
                    "height": d.height,
                    "dpi": d.dpi,
                    "color": d.color,
                    "verified": d.verified,
                    "palette": {e.color.name: list(e.rgb) for e in d.palette},
                }
                for d in all_devices().values()
            ],  # fmt: skip
            "choices": {
                "mode": [m.value for m in Mode],
                "pen": [p.value for p in PenChoice],
                "fill": [f.value for f in FillMode],
                "shading": [s.value for s in Shading],
                "fit": ["page", "width", "none"],
            },
            "defaults": ConvertOptions().model_dump(mode="json", include=set(recipes.FIELDS)),
            "recipes": [r.to_json() for r in recipes.load()],
            "transport": via,
            "transports": transport.names(),
        }

    def op_page(self, request: dict) -> dict:
        """One page as strokes. ``have`` is the ``lines_key`` the caller already
        holds; when the lines are the same they are left out of the answer."""
        opts = self._options(request)
        device = get_device(opts.device)
        src = self._source(Path(request["path"]).expanduser(), opts, int(request.get("index", 0)))
        start = time.perf_counter()
        out: dict = {"label": src.label, "width": device.width}
        if isinstance(src, RasterSource):
            hits = self.cache.hits
            parts = api.raster_parts(src, device, opts, self.cache)
            out["reused_lines"] = self.cache.hits > hits
            out["height"] = parts.placement.page_height
            h, w = src.image.shape[:2]
            out["image"] = {
                "x": round(parts.placement.offset_x, 1), "y": round(parts.placement.offset_y, 1),
                "width": round(w * parts.placement.scale, 1),
                "height": round(h * parts.placement.scale, 1),
            }  # fmt: skip
            total = sum(len(s) for s in parts.lines) + sum(len(s) for s in parts.shading)
            if total > opts.max_points:
                # Over the budget the lines themselves are simplified, so they
                # are not the ones another setting would give.
                page = api.join_parts(parts, device, opts)
                out["strokes"] = [s.to_json() for s in page.strokes]
                total = page.point_count
            else:
                out["lines_key"] = parts.lines_key
                if request.get("have") != parts.lines_key:
                    out["lines"] = [s.to_json() for s in parts.lines]
                out["shading"] = [s.to_json() for s in parts.shading]
            out["strokes_count"] = len(parts.lines) + len(parts.shading)
        else:
            page = api.source_to_page(src, device, opts)
            out["height"] = page.height
            out["strokes"] = [s.to_json() for s in page.strokes]
            out["strokes_count"] = len(page.strokes)
            total = page.point_count
        out["points"] = total
        out["warnings"] = list(src.warnings)
        out["seconds"] = round(time.perf_counter() - start, 3)
        return out

    def op_tone(self, request: dict) -> dict:
        """The grey tones the shading is drawn from, as a PNG (white = paper)
        with its place on the page in device px."""
        opts = self._options(request)
        device = get_device(opts.device)
        src = self._source(Path(request["path"]).expanduser(), opts, int(request.get("index", 0)))
        if not isinstance(src, RasterSource):
            raise ValueError("Bara foton och bilder har gråtoner")
        placement = api._raster_placement(src, device, opts)
        tone, factor = device_tone(src, placement, opts.shade_contrast)
        buf = io.BytesIO()
        Image.fromarray(np.round((1 - tone) * 255).astype(np.uint8)).save(buf, "PNG")
        h, w = tone.shape
        return {
            "png": base64.b64encode(buf.getvalue()).decode("ascii"),
            "x": round(placement.offset_x, 1),
            "y": round(placement.offset_y, 1),
            "width": round(w / factor * placement.scale, 1),
            "height": round(h / factor * placement.scale, 1),
        }

    def op_build(self, request: dict) -> dict:
        """A notebook with one page per entry of ``pages`` (``path``, ``index``,
        ``options``), each drawn its own way. ``send`` leaves it on the tablet
        through the chosen transport, in ``folder``."""
        from rmink.package.rmdoc import RmdocPage, UuidFactory, write_rmdoc
        from rmink.render.preview import render_rm, thumbnail_png
        from rmink.writer.rm_v6 import write_page

        entries = request.get("pages") or []
        if not entries:
            raise ValueError("Inga sidor att lägga i anteckningsboken")
        name = str(request.get("name") or Path(entries[0]["path"]).stem)
        uuids = UuidFactory(request.get("seed"))
        author = uuids()
        device = None
        pages, stats = [], []
        for entry in entries:
            opts = self._options(entry)
            if device is None:
                device = get_device(opts.device)
            elif device.key != opts.device:
                raise ValueError("Alla sidor i en anteckningsbok är för samma platta")
            src = self._source(Path(entry["path"]).expanduser(), opts, int(entry.get("index", 0)))
            page = api.source_to_page(src, device, opts, self.cache)
            data = write_page(page, device, author)
            pages.append(RmdocPage(data, thumbnail_png(render_rm(data, device, page.height))))
            stats.append({"label": src.label, "strokes": len(page.strokes),
                          "points": page.point_count})  # fmt: skip
        output = request.get("output")
        output = Path(output).expanduser() if output else workdir() / "out" / f"{_safe(name)}.rmdoc"
        output.parent.mkdir(parents=True, exist_ok=True)
        result = write_rmdoc(
            output, name, pages, [str(uuids()) for _ in pages], author, device, str(uuids()),
            now_ms=0 if request.get("seed") is not None else None,
        )  # fmt: skip
        out = {"path": str(result.path), "name": name, "size_bytes": result.size_bytes,
               "pages": stats, "warnings": result.warnings}  # fmt: skip
        if request.get("send"):
            out.update(_send(result.path, str(request.get("folder") or "/"), name))
        return out

    def op_library(self, request: dict) -> dict:
        """What there is to browse: the school catalogue with its briefs, and
        the building knowledge with the symbols as polylines in the unit box."""
        from rmink import knowledge
        from rmink.drawing import symbols as drawn
        from rmink.workbook import catalog

        data = knowledge.load()
        shapes = drawn.symbols()
        materials = {m["id"]: m for m in data["materials"].get("material", [])}

        def layers(entry: dict) -> list[dict]:
            return [
                {
                    "material": materials.get(x.get("material"), {}).get("name", x.get("material")),
                    "thickness_mm": x.get("thickness_mm"),
                    "note": x.get("note", ""),
                }
                for x in entry.get("layers", [])
            ]

        def variant(v: dict) -> dict:
            keep = ("key", "name", "cost", "when", "pros", "cons")
            return {
                **{k: v.get(k) for k in keep},
                **knowledge.variant_facts(v),
                "layers": layers(v),
            }

        return {
            "skola": [
                {
                    **g.model_dump(exclude={"topic"}),
                    "path": g.path,
                    "topics": [t.model_dump() for t in g.topic],
                }
                for g in catalog.load()
            ],  # fmt: skip
            "bygg": {
                "versions": {name: table.get("version") for name, table in data.items()},
                "symbols": [
                    {
                        **{
                            k: s.get(k, "")
                            for k in ("id", "name", "discipline", "meaning", "sketch")
                        },
                        "paths": [
                            np.round(p, 3).tolist() for p in shapes.get(s["id"], ("", []))[1]
                        ],
                    }
                    for s in data["symbols"].get("symbol", [])
                ],
                "assemblies": [
                    {
                        **{
                            k: a.get(k)
                            for k in (
                                "id",
                                "code",
                                "name",
                                "typical_thickness_mm",
                                "requirements",
                                "review_points",
                            )
                        },
                        "layers": layers(a),
                        "variants": [variant(v) for v in knowledge.variants(a["id"])],
                    }
                    for a in data["assemblies"].get("assembly", [])
                ],  # fmt: skip
                "materials": [
                    {
                        k: m.get(k)
                        for k in ("id", "name", "group", "density", "lambda", "hatch", "example")
                    }
                    for m in materials.values()
                ],  # fmt: skip
                "rules": [
                    {
                        k: r.get(k)
                        for k in (
                            "id",
                            "title",
                            "source",
                            "ref",
                            "severity",
                            "kind",
                            "verified",
                            "message_sv",
                        )
                    }
                    for r in data["rules"].get("rule", [])
                ],  # fmt: skip
            },
        }

    def op_tree(self, request: dict) -> dict:
        """The folders and notebooks in one folder on the tablet. The listing
        is kept on this computer (the cloud takes seconds per folder);
        ``fresh`` reads it again."""
        via = _via()
        path = _tablet_path(request.get("path", "/rmink"))
        file = workdir() / "tree.json"
        try:
            kept = json.loads(file.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            kept = {}
        key = f"{via.name}:{path}"
        if request.get("fresh") or key not in kept:
            base = path.rstrip("/")
            entries = [
                {"name": e.name, "folder": e.folder, "path": f"{base}/{e.name}"}
                for e in sorted(via.ls(path), key=lambda e: (not e.folder, e.name.lower()))
            ]
            kept[key] = {"at": int(time.time()), "entries": entries}
            file.write_text(json.dumps(kept, ensure_ascii=False), encoding="utf-8")
            cached = False
        else:
            cached = True
        entries = [e if e["folder"] else {**e, **round_of(e["name"])} for e in kept[key]["entries"]]
        return {"path": path, "via": via.name, "entries": entries, "at": kept[key]["at"],
                "cached": cached}  # fmt: skip

    def op_notebook(self, request: dict) -> dict:
        """One page of a notebook on the tablet as strokes, and how many pages
        it has. The notebook is kept on this computer; ``fresh`` fetches it again."""
        via = _via()
        path = _tablet_path(request["path"])
        device = get_device(str(request.get("device", "rm2")))
        key = (via.name, path, device.key)
        if request.get("fresh"):
            self._notebooks.pop(key, None)
        doc = self._notebooks.get(key)
        if doc is None:
            folder = workdir() / "notebooks"
            folder.mkdir(exist_ok=True)
            name = hashlib.sha1(f"{via.name}:{path}".encode()).hexdigest()[:20]
            file = folder / f"{name}.rmdoc"
            if request.get("fresh") or not file.is_file():
                file.write_bytes(via.get(path))
            doc = read_rmdoc(file.read_bytes(), device)
            self._notebooks[key] = doc
            while len(self._notebooks) > _NOTEBOOKS:
                self._notebooks.popitem(last=False)
        else:
            self._notebooks.move_to_end(key)
        if not doc.pages:
            return {"path": path, "pages": 0}
        index = min(max(int(request.get("index", 0)), 0), len(doc.pages) - 1)
        page = doc.pages[index]
        return {
            "path": path, "pages": len(doc.pages), "index": index,
            "width": page.width, "height": page.height, "layers": page.layers,
            "strokes": [s.to_json() for s in page.strokes], "points": page.point_count,
        }  # fmt: skip

    def op_recipes(self, request: dict) -> dict:
        return {"recipes": [r.to_json() for r in recipes.load()]}

    def op_recipe_save(self, request: dict) -> dict:
        recipe = recipes.save(
            str(request["title"]), request.get("options") or {}, request.get("key")
        )
        return {"recipe": recipe.to_json(), "recipes": [r.to_json() for r in recipes.load()]}

    def op_recipe_delete(self, request: dict) -> dict:
        recipes.delete(str(request["key"]))
        return {"recipes": [r.to_json() for r in recipes.load()]}


def workdir() -> Path:
    """Where a front end leaves the pictures it wants converted."""
    path = Path.home() / ".cache" / "rmink" / "studio"
    path.mkdir(parents=True, exist_ok=True)
    return path


def _safe(name: str) -> str:
    return "".join(c if c.isalnum() or c in " -_." else "_" for c in name).strip() or "rmink"


def round_of(name: str) -> dict:
    """What a notebook's name says about its round: ``{"base": "Garage",
    "round": 3, "note": "2 frågor"}``; ``{}`` for a name without one."""
    m = _ROUND.match(name)
    if not m:
        return {}
    return {"base": m["base"], "round": int(m["round"]), "note": m["note"].strip(" ·_")}


def _tablet_path(path: object) -> str:
    parts = [p for p in str(path).split("/") if p]
    if any(p in (".", "..") for p in parts):
        raise ValueError(f'"{path}" är ingen sökväg på plattan')
    return "/" + "/".join(parts)


def _via():
    from rmink import transport

    via = transport.default()
    if via is None:
        raise transport.TransportError(
            "Ingen väg till plattan är vald. Kör: rmink transport use usb (eller cloud)"
        )
    return via


def _send(file: Path, folder: str, name: str) -> dict:
    via = _via()
    folder = "/" + folder.strip("/")
    made = ""
    for part in [p for p in folder.split("/") if p]:
        made += "/" + part
        via.mkdir(made)
    return {"sent_as": via.put(file, folder, name), "folder": folder, "via": via.name}


def serve(stdin=None, stdout=None) -> None:
    """Answer requests until stdin closes. Nothing but answers goes to stdout."""
    stdin = stdin or sys.stdin
    out = stdout or sys.stdout
    if stdout is None:
        sys.stdout = sys.stderr  # a stray print must not break the protocol
    engine = Engine()
    try:
        for line in stdin:
            line = line.strip()
            if not line:
                continue
            try:
                request = json.loads(line)
                if not isinstance(request, dict):
                    raise ValueError("en förfrågan är ett JSON-objekt")
            except ValueError as e:
                reply = {"id": None, "ok": False, "error": f"Ingen förfrågan: {e}"}
            else:
                reply = engine.handle(request)
            out.write(json.dumps(reply, separators=(",", ":")) + "\n")
            out.flush()
    finally:
        if stdout is None:
            sys.stdout = out
