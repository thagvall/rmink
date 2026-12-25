"""Map tiles from a file on this computer: OpenStreetMap as a PMTiles archive.

The least that a map page needs: version 3 of the archive, gzip, and Mapbox
vector tiles in Protomaps' basemap schema.
"""

from __future__ import annotations

import bisect
import gzip
import math
import os
import struct
from collections import OrderedDict
from collections.abc import Callable
from pathlib import Path

EARTH = 40075016.686  # metres round the equator
KEPT = 96  # unpacked tiles remembered


class KartaError(Exception):
    """Something the user can act on; the message is in Swedish."""


def world(lon: float, lat: float) -> tuple[float, float]:
    """Web Mercator: 0 to 1 both ways, y down."""
    s = math.sin(math.radians(lat))
    return (lon + 180) / 360, 0.5 - math.log((1 + s) / (1 - s)) / (4 * math.pi)


def lonlat(wx: float, wy: float) -> tuple[float, float]:
    return wx * 360 - 180, math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * wy))))


# --- PMTiles version 3 ----------------------------------------------------------------


def _varint(b: bytes, i: int) -> tuple[int, int]:
    n = shift = 0
    while True:
        c = b[i]
        i += 1
        n |= (c & 0x7F) << shift
        if c < 0x80:
            return n, i
        shift += 7


def _directory(raw: bytes) -> list[tuple[int, int, int, int]]:
    b = gzip.decompress(raw)
    n, i = _varint(b, 0)
    ids, runs, lens, offs = [], [], [], []
    last = 0
    for _ in range(n):
        d, i = _varint(b, i)
        last += d
        ids.append(last)
    for _ in range(n):
        v, i = _varint(b, i)
        runs.append(v)
    for _ in range(n):
        v, i = _varint(b, i)
        lens.append(v)
    for k in range(n):
        v, i = _varint(b, i)
        offs.append(offs[k - 1] + lens[k - 1] if v == 0 and k else v - 1)
    return list(zip(ids, runs, lens, offs, strict=True))


def tile_id(z: int, x: int, y: int) -> int:
    """A tile's place along the Hilbert curve the file is ordered by."""
    d, s = 0, (1 << (z - 1)) if z else 0
    while s > 0:
        rx, ry = (x & s) > 0, (y & s) > 0
        d += s * s * ((3 * rx) ^ ry)
        if not ry:
            if rx:
                x, y = s - 1 - x, s - 1 - y
            x, y = y, x
        s >>= 1
    return sum(4**k for k in range(z)) + d


class Tiles:
    """An archive: a file, or anything that can be read from a place in it."""

    def __init__(self, path):
        # noqa: SIM115 - kept open while the pages are drawn
        self.f = open(path, "rb") if isinstance(path, (str, Path)) else path
        h = self.f.read(127)
        if h[:7] != b"PMTiles" or h[7] != 3:
            raise KartaError(f"{getattr(path, 'url', path)} är ingen PMTiles-fil av version 3")
        self.root, self.root_len, _, _, self.leaf, _, self.data, _ = struct.unpack("<8Q", h[8:72])
        # west, south, east, north; what the archive says it covers
        self.bounds = tuple(v / 1e7 for v in struct.unpack("<4i", h[102:118]))
        self.cache: OrderedDict[tuple, dict] = OrderedDict()
        self.directories: dict[tuple[int, int], list] = {}

    def _read(self, off: int, n: int) -> bytes:
        self.f.seek(off)
        return self.f.read(n)

    def piece(self, off: int, n: int) -> bytes:
        """Some of the file, for several readers at once where it can."""
        if hasattr(self.f, "piece"):
            return self.f.piece(off, n)
        return os.pread(self.f.fileno(), n, off) if hasattr(os, "pread") else self._read(off, n)

    def layers(self, z: int, x: int, y: int, want: Callable | None = None) -> dict:
        """A tile's features by layer. ``want(layer, type, properties)`` says which to
        unpack: most of a tile seen from afar is forest that is not drawn."""
        key = (z, x, y, want)
        if key not in self.cache:
            raw = self._raw(z, x, y)
            self.cache[key] = _layers(raw, want) if raw else {}
            if len(self.cache) > KEPT:
                self.cache.popitem(last=False)
        self.cache.move_to_end(key)
        return self.cache[key]

    def _entries(self, off: int, n: int) -> list[tuple[int, int, int, int]]:
        if (off, n) not in self.directories:
            self.directories[off, n] = _directory(self._read(off, n))
        return self.directories[off, n]

    def find(self, want: int) -> tuple[int, int] | None:
        """Where among the tiles the one with id ``want`` is, and its length."""
        off, n = self.root, self.root_len
        for _ in range(4):
            entries = self._entries(off, n)
            at = bisect.bisect_right(entries, want, key=lambda e: e[0]) - 1
            if at < 0:
                return None
            tid, run, length, o = entries[at]
            if run == 0:  # a directory further down
                off, n = self.leaf + o, length
            else:
                return (o, length) if want < tid + run else None
        return None

    def _raw(self, z: int, x: int, y: int) -> bytes | None:
        hit = self.find(tile_id(z, x, y))
        return gzip.decompress(self._read(self.data + hit[0], hit[1])) if hit else None


# --- Mapbox vector tiles --------------------------------------------------------------


def _fields(b: bytes):
    i = 0
    while i < len(b):
        key, i = _varint(b, i)
        num, wire = key >> 3, key & 7
        if wire == 0:
            v, i = _varint(b, i)
        elif wire == 2:
            n, i = _varint(b, i)
            v = b[i : i + n]
            i += n
        else:
            n = 4 if wire == 5 else 8
            v = b[i : i + n]
            i += n
        yield num, v


def _value(b: bytes):
    for num, v in _fields(b):
        if num == 1:
            return v.decode("utf-8", "replace")
        if num == 2:
            return struct.unpack("<f", v)[0]
        if num == 3:
            return struct.unpack("<d", v)[0]
        if num == 6:
            return (v >> 1) ^ -(v & 1)
        return bool(v) if num == 7 else v
    return None


def _packed(b: bytes) -> list[int]:
    out, i = [], 0
    while i < len(b):
        v, i = _varint(b, i)
        out.append(v)
    return out


def _geometry(cmds: list[int]) -> list[list[tuple[int, int]]]:
    paths, cur, x, y, i = [], [], 0, 0, 0
    while i < len(cmds):
        op, n = cmds[i] & 7, cmds[i] >> 3
        i += 1
        if op == 7:
            if cur:
                cur.append(cur[0])
            continue
        for _ in range(n):
            dx, dy = cmds[i], cmds[i + 1]
            i += 2
            x += (dx >> 1) ^ -(dx & 1)
            y += (dy >> 1) ^ -(dy & 1)
            if op == 1:
                if cur:
                    paths.append(cur)
                cur = []
            cur.append((x, y))
    if cur:
        paths.append(cur)
    return paths


def _layers(tile: bytes, want: Callable | None = None) -> dict:
    """By layer name: the extent, and each feature as (type, properties, paths)."""
    out = {}
    for num, layer in _fields(tile):
        if num != 3:
            continue
        name, keys, vals, feats, extent = "", [], [], [], 4096
        for n, v in _fields(layer):
            if n == 1:
                name = v.decode()
            elif n == 2:
                feats.append(v)
            elif n == 3:
                keys.append(v.decode())
            elif n == 4:
                vals.append(_value(v))
            elif n == 5:
                extent = v
        items = []
        for feat in feats:
            tags, kind, geom = [], 0, b""
            for n, v in _fields(feat):
                if n == 2:
                    tags = _packed(v)
                elif n == 3:
                    kind = v
                elif n == 4:
                    geom = v
            props = {keys[tags[k]]: vals[tags[k + 1]] for k in range(0, len(tags) - 1, 2)}
            if want is None or want(name, kind, props):
                items.append((kind, props, _geometry(_packed(geom))))
        out[name] = (extent, items)
    return out
