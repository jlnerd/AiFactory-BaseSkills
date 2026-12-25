#!/usr/bin/env python3
"""Project and simplify public-domain Natural Earth GeoJSON to compact SVG paths.

Pure Python 3 stdlib (no third-party packages). Uses Sutherland-Hodgman viewport
clipping and Ramer-Douglas-Peucker simplification so regional maps stay tiny.

Usage example:
    python3 project_map.py --geojson ne_50m_land.geojson \\
        --projection mercator --bbox -106.2 -98.8 16.8 21.8 \\
        --size 720 440 --tol 0.8 --output out.json

    python3 project_map.py --geojson ne_110m_land.geojson \\
        --projection natural-earth --size 720 360 --tol 0.8 --output world.json
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path


def _perp_dist(pt: tuple[float, float], a: tuple[float, float], b: tuple[float, float]) -> float:
    x, y = pt
    x1, y1 = a
    x2, y2 = b
    dx, dy = x2 - x1, y2 - y1
    if dx == 0.0 and dy == 0.0:
        return math.hypot(x - x1, y - y1)
    t = max(0.0, min(1.0, ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))


def simplify_rdp(pts: list[tuple[float, float]], tol: float) -> list[tuple[float, float]]:
    if len(pts) < 3 or tol <= 0:
        return pts
    dmax, idx = 0.0, 0
    for i in range(1, len(pts) - 1):
        d = _perp_dist(pts[i], pts[0], pts[-1])
        if d > dmax:
            dmax, idx = d, i
    if dmax > tol:
        return simplify_rdp(pts[: idx + 1], tol)[:-1] + simplify_rdp(pts[idx:], tol)
    return [pts[0], pts[-1]]


def clip_ring(
    ring: list[tuple[float, float]], xmin: float, xmax: float, ymin: float, ymax: float
) -> list[tuple[float, float]]:
    def clip_edge(pts, inside, intersect):
        if not pts:
            return []
        out = []
        prev = pts[-1]
        for cur in pts:
            if inside(cur):
                if not inside(prev):
                    out.append(intersect(prev, cur))
                out.append(cur)
            elif inside(prev):
                out.append(intersect(prev, cur))
            prev = cur
        return out

    def ix(p1, p2, x):
        t = (x - p1[0]) / (p2[0] - p1[0]) if p2[0] != p1[0] else 0.0
        return (x, p1[1] + t * (p2[1] - p1[1]))

    def iy(p1, p2, y):
        t = (y - p1[1]) / (p2[1] - p1[1]) if p2[1] != p1[1] else 0.0
        return (p1[0] + t * (p2[0] - p1[0]), y)

    pts = list(ring)
    pts = clip_edge(pts, lambda p: p[0] >= xmin, lambda a, b: ix(a, b, xmin))
    pts = clip_edge(pts, lambda p: p[0] <= xmax, lambda a, b: ix(a, b, xmax))
    pts = clip_edge(pts, lambda p: p[1] >= ymin, lambda a, b: iy(a, b, ymin))
    pts = clip_edge(pts, lambda p: p[1] <= ymax, lambda a, b: iy(a, b, ymax))
    return pts


def make_mercator(
    lon_min: float, lon_max: float, lat_min: float, lat_max: float, width: float, height: float
):
    def merc_y(lat: float) -> float:
        lat = max(-80.0, min(80.0, lat))
        return math.log(math.tan(math.pi / 4.0 + math.radians(lat) / 2.0))

    y_min, y_max = merc_y(lat_min), merc_y(lat_max)
    x_span, y_span = math.radians(lon_max - lon_min), y_max - y_min
    scale = min(width / x_span, height / y_span)
    x_off = (width - x_span * scale) / 2.0
    y_off = (height - y_span * scale) / 2.0

    def project(lon: float, lat: float) -> tuple[float, float]:
        return (
            x_off + math.radians(lon - lon_min) * scale,
            y_off + (y_max - merc_y(lat)) * scale,
        )

    return project


def make_natural_earth(width: float, height: float, pad: float = 10.0):
    def raw(lon: float, lat: float) -> tuple[float, float]:
        lam = math.radians(lon)
        phi = math.radians(lat)
        p2 = phi * phi
        p4 = p2 * p2
        x = lam * (0.870700 - 0.131979 * p2 - 0.013791 * p4 + p4 * p2 * (0.003971 * p2 - 0.001529 * p4))
        y = phi * (1.007226 + 0.015085 * p2 + p4 * (-0.044475 + 0.028874 * p2 - 0.005916 * p4))
        return x, y

    max_x, _ = raw(180.0, 0.0)
    _, max_y = raw(0.0, 90.0)
    scale = min((width - 2 * pad) / (2 * max_x), (height - 2 * pad) / (2 * max_y))
    cx, cy = width / 2.0, height / 2.0

    def project(lon: float, lat: float) -> tuple[float, float]:
        rx, ry = raw(lon, lat)
        return (cx + rx * scale, cy - ry * scale)

    return project


def iter_polygons(geojson: dict):
    for feat in geojson.get("features", []):
        geom = feat.get("geometry")
        if not geom:
            continue
        if geom["type"] == "Polygon":
            yield geom["coordinates"]
        elif geom["type"] == "MultiPolygon":
            yield from geom["coordinates"]


def project_polygons(
    geojson: dict,
    project,
    width: float,
    height: float,
    pad: float = 15.0,
    tol: float = 0.9,
    drop_south_of: float | None = None,
) -> str:
    parts: list[str] = []
    for poly in iter_polygons(geojson):
        for ring in poly:
            if drop_south_of is not None and max(p[1] for p in ring) < drop_south_of:
                continue
            projected = [project(lon, lat) for lon, lat in ring]
            clipped = clip_ring(projected, -pad, width + pad, -pad, height + pad)
            if len(clipped) < 3:
                continue
            simplified = simplify_rdp(clipped, tol)
            cleaned: list[tuple[float, float]] = []
            for x, y in simplified:
                rx, ry = round(x, 1), round(y, 1)
                if not cleaned or cleaned[-1] != (rx, ry):
                    cleaned.append((rx, ry))
            if len(cleaned) < 3:
                continue
            parts.append(
                f"M{cleaned[0][0]},{cleaned[0][1]}"
                + "".join(f"L{x},{y}" for x, y in cleaned[1:])
                + "Z"
            )
    return "".join(parts)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--geojson", required=True, type=Path, help="Natural Earth GeoJSON file")
    parser.add_argument("--projection", choices=("mercator", "natural-earth"), default="mercator")
    parser.add_argument("--bbox", nargs=4, type=float, metavar=("LON_MIN", "LON_MAX", "LAT_MIN", "LAT_MAX"))
    parser.add_argument("--size", nargs=2, type=float, default=(720, 440), metavar=("W", "H"))
    parser.add_argument("--tol", type=float, default=0.9, help="RDP simplification tolerance in px")
    parser.add_argument("--drop-antarctica", action="store_true", help="Drop polygons entirely south of 60S")
    parser.add_argument("--sites", type=Path, help="Optional JSON object mapping name -> [lon, lat]")
    parser.add_argument("--output", required=True, type=Path, help="Output JSON path")
    args = parser.parse_args()

    width, height = args.size
    if args.projection == "mercator":
        if not args.bbox:
            parser.error("--bbox is required for mercator projection")
        project = make_mercator(*args.bbox, width, height)
    else:
        project = make_natural_earth(width, height)

    gj = json.loads(args.geojson.read_text("utf-8"))
    d_path = project_polygons(
        gj,
        project,
        width,
        height,
        tol=args.tol,
        drop_south_of=-60.0 if args.drop_antarctica else None,
    )
    result: dict = {"w": width, "h": height, "projection": args.projection, "path": d_path}
    if args.sites:
        sites_in = json.loads(args.sites.read_text("utf-8"))
        result["sites"] = {k: [round(v, 1) for v in project(lon, lat)] for k, (lon, lat) in sites_in.items()}
    args.output.write_text(json.dumps(result), "utf-8")
    print(f"Wrote {args.output} ({len(d_path)} path chars)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
