"""Map geometry for the dashboard: the world as seen from Alberta.

The map uses an azimuthal equidistant projection centred on Calgary. In that
projection every straight line from the centre is a great-circle route and
distance from the centre is true to scale, which is how the trade model sees
the world: markets arranged by how far they are from Alberta.

Country outlines are Natural Earth 1:110m (via the world-atlas TopoJSON file).
"""
import json

import numpy as np
import pandas as pd

import config as C

EARTH_KM = 6371.0
WIDTH, HEIGHT = 1000, 860          # SVG user units
CENTRE = (500.0, 440.0)            # Alberta's position on the canvas
CLIP_KM = 14500.0                  # edge of the visible disc
CLIP_RADIUS = 400.0                # ... in SVG units
RINGS_KM = [2500, 5000, 7500, 10000, 12500]

# world-atlas uses ISO 3166 numeric ids; CEPII's country list uses UN trade
# codes for a few economies, so these are mapped by hand.
_NUMERIC_FIXES = {840: "USA", 250: "FRA", 356: "IND", 756: "CHE", 578: "NOR",
                  380: "ITA", 56: "BEL", 710: "ZAF", 729: "SDN", 728: "SSD",
                  688: "SRB", 499: "MNE", 275: "PSE", 158: "TWN"}
_SKIP = {10}                       # Antarctica


def project(lat, lon):
    """Latitude/longitude (degrees) -> (x, y, great-circle distance in km)."""
    _, lat0, lon0 = C.ALBERTA_CITY
    phi, lam = np.radians(lat), np.radians(np.asarray(lon) - lon0)
    phi0 = np.radians(lat0)
    cos_c = np.sin(phi0) * np.sin(phi) + np.cos(phi0) * np.cos(phi) * np.cos(lam)
    c = np.arccos(np.clip(cos_c, -1.0, 1.0))
    k = np.where(c > 1e-9, c / np.maximum(np.sin(c), 1e-12), 1.0)
    scale = EARTH_KM * CLIP_RADIUS / CLIP_KM
    x = CENTRE[0] + k * np.cos(phi) * np.sin(lam) * scale
    y = CENTRE[1] - k * (np.cos(phi0) * np.sin(phi) - np.sin(phi0) * np.cos(phi) * np.cos(lam)) * scale
    return x, y, c * EARTH_KM


def _numeric_to_iso3():
    geo = pd.read_excel(C.RAW / "geo_cepii.xls")
    mapping = dict(zip(geo["cnum"].astype(int), geo["iso3"]))
    mapping.update(_NUMERIC_FIXES)
    return mapping


def _ring_path(points):
    """SVG sub-path for one ring, or '' if it lies wholly outside the disc."""
    lon, lat = np.array(points).T
    x, y, km = project(lat, lon)
    if km.min() > CLIP_KM * 1.02:
        return ""
    out, last = [], None
    for px, py in zip(np.round(x, 1), np.round(y, 1)):
        if last is None or abs(px - last[0]) + abs(py - last[1]) >= 0.6:
            out.append("{:g},{:g}".format(px, py))
            last = (px, py)
    return "M" + "L".join(out) + "Z" if len(out) > 2 else ""


def land_paths():
    """[{iso, d}] - one SVG path per country, already projected."""
    topo = json.load(open(C.RAW / "world_countries_110m.json", encoding="utf-8"))
    (sx, sy), (tx, ty) = topo["transform"]["scale"], topo["transform"]["translate"]
    arcs = []
    for arc in topo["arcs"]:
        steps = np.cumsum(np.array(arc), axis=0)
        arcs.append(np.column_stack([steps[:, 0] * sx + tx, steps[:, 1] * sy + ty]))

    def ring(indices):
        parts = [arcs[i] if i >= 0 else arcs[~i][::-1] for i in indices]
        return np.vstack([parts[0]] + [p[1:] for p in parts[1:]])

    iso = _numeric_to_iso3()
    paths = []
    for geom in topo["objects"]["countries"]["geometries"]:
        number = int(geom["id"]) if "id" in geom else None
        if number in _SKIP:
            continue
        polygons = geom["arcs"] if geom["type"] == "MultiPolygon" else [geom["arcs"]]
        d = "".join(_ring_path(ring(r)) for polygon in polygons for r in polygon)
        if d:
            paths.append({"iso": iso.get(number, ""), "d": d})
    return paths


def frame():
    """Canvas description shared with the page."""
    return {"width": WIDTH, "height": HEIGHT, "cx": CENTRE[0], "cy": CENTRE[1],
            "clipRadius": CLIP_RADIUS,
            "rings": [{"km": km, "r": km * CLIP_RADIUS / CLIP_KM} for km in RINGS_KM]}
