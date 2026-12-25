"""Map tiles for an area, out of the daily map of the world that Protomaps publishes.

The world is one file of over 100 GB. It is asked for the pieces it takes, by byte
range, and they are written to a small archive of their own: after that the map needs
no net. Only the latest week of daily maps is kept there, so the newest is looked up.
"""

from __future__ import annotations

import datetime as dt
import gzip
import json
import os
import struct
import time
import urllib.error
import urllib.request
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from rmink.karta.tiles import KartaError, Tiles, tile_id

SOURCE = "https://build.protomaps.com"
ENV = "RMINK_MAP_SOURCE"  # another archive: a URL or a file
DAYS = 10  # to look back for the newest map
GAP = 64_000  # bytes worth fetching to save a request
CHUNK = 4_000_000
TRIES = 3
TIMEOUT = 30
ROOT = 16_000  # bytes the first directory may take; the format says it is within 16 kB


class NoNet(KartaError):
    """The map of the world could not be reached. Worth trying again."""


class Remote:
    """A file on the net, read by byte range."""

    def __init__(self, url: str):
        self.url, self.at = url, 0

    def seek(self, at: int) -> None:
        self.at = at

    def read(self, n: int) -> bytes:
        return self.piece(self.at, n)

    def piece(self, at: int, n: int) -> bytes:
        ask = urllib.request.Request(
            self.url,
            headers={
                "Range": f"bytes={at}-{at + n - 1}",
                "User-Agent": "rmink (https://github.com/thagvall/rmink)",
            },
        )
        for left in range(TRIES - 1, -1, -1):
            try:
                with urllib.request.urlopen(ask, timeout=TIMEOUT) as answer:
                    if answer.status != 206:
                        raise KartaError(f"{self.url} lämnar inte ut delar av filen.")
                    return answer.read()
            except urllib.error.HTTPError as e:
                if e.code < 500:
                    raise
                why = e
            except (urllib.error.URLError, TimeoutError, OSError) as e:
                why = e
            if left:
                time.sleep(1)
        raise NoNet(f"Kartan på nätet gick inte att nå ({why}).")


def world_map(today: dt.date | None = None) -> Tiles:
    """The newest daily map of the world, or the one ``RMINK_MAP_SOURCE`` names."""
    if own := os.environ.get(ENV):
        return Tiles(Remote(own) if "://" in own else Path(own))
    today = today or dt.date.today()
    for back in range(DAYS):
        day = today - dt.timedelta(days=back)
        try:
            return Tiles(Remote(f"{SOURCE}/{day:%Y%m%d}.pmtiles"))
        except urllib.error.HTTPError as e:
            if e.code not in (403, 404):
                raise NoNet(f"Kartan på nätet svarade med fel {e.code}.") from e
    raise NoNet("Det finns ingen ny världskarta att hämta ifrån just nu.")


def covering(area, zoom: int) -> list[tuple[int, int, int]]:
    """The tiles at ``zoom`` that ``area`` (Web Mercator, 0 to 1) lies on."""
    n = 1 << zoom
    x0, y0, x1, y1 = (min(max(int(v * n), 0), n - 1) for v in area)
    return [(zoom, x, y) for x in range(x0, x1 + 1) for y in range(y0, y1 + 1)]


def extract(
    world: Tiles, wanted: Iterable[tuple[int, int, int]], bounds, output: Path,
    tell: Callable[[str], None] = lambda _: None,
) -> int:  # fmt: skip
    """Write the ``wanted`` tiles of ``world`` to ``output``; returns its size in bytes.
    ``bounds`` is west, south, east, north. The file appears only when it is whole."""
    places = {}
    for z, x, y in sorted(set(wanted), key=lambda t: tile_id(*t)):
        tid = tile_id(z, x, y)
        if hit := world.find(tid):
            places[tid] = hit
    if not places:
        raise KartaError("Det finns ingen karta över det området.")
    runs: list[list[int]] = []
    for at, n in sorted(set(places.values())):
        if runs and at - runs[-1][1] <= GAP and at + n - runs[-1][0] <= CHUNK:
            runs[-1][1] = max(runs[-1][1], at + n)
        else:
            runs.append([at, at + n])
    total = sum(b - a for a, b in runs)
    tell(f"Hämtar {max(total / 1e6, 0.1):.1f} MB kartdata ...".replace(".", ",", 1))
    got: dict[int, bytes] = {}

    def fetch(run: list[int]) -> tuple[int, bytes]:
        return run[0], world.piece(world.data + run[0], run[1] - run[0])

    with ThreadPoolExecutor(4) as pool:
        for at, data in pool.map(fetch, runs):
            got[at] = data
    starts = sorted(got)
    blob, entries, where = bytearray(), [], {}
    for tid, (at, n) in places.items():
        if (at, n) not in where:
            run = next(s for s in reversed(starts) if s <= at)
            piece = got[run][at - run : at - run + n]
            if len(piece) != n:
                raise NoNet("Kartan kom inte fram hel.")
            where[at, n] = len(blob)
            blob += piece
        entries.append((tid, 1, n, where[at, n]))
    _write(output, entries, bytes(blob), bounds, [z for z, _, _ in wanted], len(where))
    return output.stat().st_size


def _varint(n: int) -> bytes:
    out = bytearray()
    while True:
        out.append((n & 0x7F) | (0x80 if n > 0x7F else 0))
        n >>= 7
        if not n:
            return bytes(out)


def _pack(entries: list[tuple[int, int, int, int]]) -> bytes:
    """A directory: ids as steps, runs, lengths, and offsets, each in a row."""
    out, last = [_varint(len(entries))], 0
    for tid, *_ in entries:
        out.append(_varint(tid - last))
        last = tid
    out += [_varint(run) for _, run, _, _ in entries]
    out += [_varint(n) for _, _, n, _ in entries]
    out += [_varint(at + 1) for *_, at in entries]
    return gzip.compress(b"".join(out))


def _write(output: Path, entries, blob: bytes, bounds, zooms: list[int], contents: int) -> None:
    root, leaves = _pack(entries), b""
    size = 4096
    while len(root) > ROOT:  # too many for one directory: a directory of directories
        leaves, tops = b"", []
        for i in range(0, len(entries), size):
            leaf = _pack(entries[i : i + size])
            tops.append((entries[i][0], 0, len(leaf), len(leaves)))
            leaves += leaf
        root, size = _pack(tops), size * 2
    about = gzip.compress(json.dumps({"attribution": "© OpenStreetMap contributors"}).encode())
    at_about = 127 + len(root)
    at_leaves = at_about + len(about)
    at_data = at_leaves + len(leaves)
    west, south, east, north = bounds
    head = b"PMTiles\x03" + struct.pack(
        "<11Q", 127, len(root), at_about, len(about), at_leaves, len(leaves), at_data, len(blob),
        len(entries), len(entries), contents,
    )  # fmt: skip
    head += bytes([0, 2, 2, 1, min(zooms), max(zooms)])  # not clustered, gzip, gzip, vector
    head += struct.pack("<4i", *(round(v * 1e7) for v in bounds))
    middle = ((west + east) / 2, (south + north) / 2)
    head += bytes([min(zooms)]) + struct.pack("<2i", *(round(v * 1e7) for v in middle))
    output.parent.mkdir(parents=True, exist_ok=True)
    part = output.with_suffix(".del")
    part.write_bytes(head + root + about + leaves + blob)
    part.replace(output)
