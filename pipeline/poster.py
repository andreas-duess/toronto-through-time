"""A poster of one neighbourhood: its buildings from above, coloured by the year they were built.

Reads what build.py and district.py wrote (web/public/data/), so the years are the map's own.
A building belongs to the neighbourhood its middle is in (the City's 158 neighbourhoods,
data/raw/neighbourhoods.geojson). Every poster has the same colour scale (ERAS, SMOOTH), so a
colour means the same years on all of them; --from and --to give one its own.

Run: uv run --with matplotlib pipeline/poster.py "Trinity-Bellwoods"
     (--list for the names)
Each poster is written to posters/ as a PNG of 5400 x 6750 pixels (18 x 22.5 inches at 300 dpi) and
as a PDF, which is shapes and stays sharp at any size. --ground black navy clear ... gives one file
per ground (OUTLINES; clear has none, for cloth of any dark colour). --steps 6 sorts the years into
six flat colours in place of the continuous scale, which is what screen printing needs: one screen
per colour and one for the lettering. --font picks the lettering (FACES).
--old-city stands for every neighbourhood of the old City of Toronto (two fifths or more inside it, which takes in Runnymede-Bloor West Village).
With --outline the buildings are drawn as fine lines in one colour on a dark ground, with no year
scale, for printing (a T-shirt): --outline black navy forest charcoal burgundy clear writes one
file per ground (OUTLINES; clear has no ground at all, for the printer to put on any dark cloth),
each as a PNG and a PDF. --line sets the line's width in points at that size, --no-title drops the name.
With --years as well, each line takes the colour of its building's year and the scale is drawn below.
An area the City does not have (Parkdale on both sides of Queen Street) is an outline drawn by
hand in data/manual/areas/<name>.geojson, with its name and what it is made of in the properties;
its name works as a neighbourhood's does.
"""
import argparse
import gzip
import json
import pathlib
import re
import tempfile

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import shapely
from matplotlib.collections import PolyCollection
from matplotlib.colors import LinearSegmentedColormap, Normalize
from matplotlib.font_manager import FontProperties

import build
import pack

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "web" / "public" / "data"
OUT = ROOT / "posters"
FONT_DIRS = [pathlib.Path("/System/Library/Fonts/Supplemental"), pathlib.Path("/System/Library/Fonts")]
# title face and text face, each (file, full name of the face in it)
FACES = {"avenir": (("Avenir Next Condensed.ttc", "Avenir Next Condensed Demi Bold"), ("Avenir Next Condensed.ttc", "Avenir Next Condensed Medium")),
         "futura": (("Futura.ttc", "Futura Bold"), ("Futura.ttc", "Futura Medium")),
         "futura-condensed": (("Futura.ttc", "Futura Condensed ExtraBold"), ("Futura.ttc", "Futura Condensed Medium")),
         "helvetica": (("HelveticaNeue.ttc", "Helvetica Neue Condensed Bold"), ("HelveticaNeue.ttc", "Helvetica Neue Medium")),
         "din": (("DIN Condensed Bold.ttf", ""), ("DIN Alternate Bold.ttf", ""))}
# old to new: red, orange, yellow, green-blue, blue
SCALE = LinearSegmentedColormap.from_list("built", ["#b5202b", "#e8662d", "#f6c85a", "#f3e58a", "#8fd0b6", "#55a9d6", "#3a73d1"])
# With no --from or --to every poster has the same scale. Six flat colours: the years between which
# one ends and the next begins; the first runs from the area's oldest building, the last to its newest.
ERAS = [1900, 1925, 1950, 1975, 2000]
SMOOTH = (1875, build.LAST_YEAR)  # the continuous scale; older buildings take its first colour
# Toronto's streets run 16 degrees off north (measured from the walls of the old city's buildings:
# 15 to 17 degrees in nearly every neighbourhood). The posters are turned by that much, clockwise, so
# the streets run up and across the page; up is Yonge Street's north, not true north.
TILT = 16.4
# the name on the poster where it is not the City's; a new line splits it over two lines
TITLES = {"Junction Area": "The Junction", "Corso Italia-Davenport": "Corso Italia\nDavenport",
          "East End-Danforth": "East End\nDanforth", "Harbourfront-CityPlace": "Harbourfront\nCityPlace",
          "High Park-Swansea": "High Park\nSwansea", "Kensington-Chinatown": "Kensington\nChinatown",
          "Palmerston-Little Italy": "Palmerston\nLittle Italy"}
# with --old-city: our own outlines (data/manual/areas/) are drawn in place of these
SKIP = {"South Parkdale", "Cabbagetown-South St.James Town"}
SIZE = (1080, 1350)  # pixels, at dpi 100; saved at five times that
# ground and line of the outline prints
OUTLINES = {"black": ("#0b0b0b", "#ffffff"), "navy": ("#14213d", "#ffffff"), "forest": ("#1d3a2f", "#f3ecdc"),
            "charcoal": ("#2b2c30", "#ffffff"), "burgundy": ("#4a1522", "#f3ecdc"), "clear": (None, "#ffffff")}


def old_city():
    """Outlines (lon, lat) and years of the old city's buildings."""
    pos = np.fromfile(DATA / "positions.bin", "<f4").reshape(-1, 3)[:, :2].astype(float) + build.ORIGIN
    starts = np.fromfile(DATA / "starts.bin", "<u4")
    return pos, np.diff(starts), np.fromfile(DATA / "years.bin", "<u2")


def cell(path):
    """The same for one cell of a district (the format is at the top of district.py)."""
    data = gzip.decompress(path.read_bytes())
    n, corners = np.frombuffer(data, "<u4", 2)
    counts = np.frombuffer(data, "<u2", n, 16)
    years = np.frombuffer(data, "<u2", n, 16 + 6 * n)
    packed = np.frombuffer(data, "u1", 8 * corners, 16 + 8 * n)
    steps = np.ascontiguousarray(packed.reshape(4, -1).T).view("<i4").reshape(-1, 2)
    return np.cumsum(steps, axis=0) * pack.STEP + build.ORIGIN, counts, years


def buildings(area):
    """Every building whose middle is inside the area: a list of outlines and their years."""
    w, s, e, n = area.bounds
    parts = [old_city()]
    for index in sorted(DATA.glob("d/*/index.json")):
        for c in json.loads(index.read_text())["cells"]:
            cw, cs, ce, cn = c["box"]
            if cw <= e and ce >= w and cs <= n and cn >= s:
                parts.append(cell(index.parent / c["file"]))
    rings, years = [], []
    for pos, counts, yr in parts:
        ends = np.cumsum(counts, dtype=np.int64)
        middle = np.add.reduceat(pos, np.minimum(ends - counts, len(pos) - 1), axis=0) / np.maximum(counts, 1)[:, None]
        inside = shapely.contains_xy(area, middle[:, 0], middle[:, 1]) & (counts > 2)
        rings += [pos[ends[i] - counts[i]:ends[i]] for i in np.flatnonzero(inside)]
        years.append(yr[inside])
    return rings, np.concatenate(years)


def metres(rings, area):
    """The outlines in metres from the area's middle, turned by TILT so the streets run straight."""
    lon0, lat0 = area.centroid.x, area.centroid.y
    k = np.array([111320 * np.cos(np.radians(lat0)), 110950])
    t = np.radians(-TILT)
    turn = np.array([[np.cos(t), np.sin(t)], [-np.sin(t), np.cos(t)]])
    return [(r - (lon0, lat0)) * k @ turn for r in rings]


def slug(name):
    name = TITLES.get(name, name)
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def scale_ends(years, first, last):
    """The years the colour scale runs between: the oldest building, rounded down to five, to the newest."""
    return first or int(years.min() // 5 * 5), last or int(years.max())


def font(face, size):
    """A face of FACES at a size. matplotlib reads only the first face of a font collection, so
    the face is copied out of its .ttc into a file of its own once."""
    file, name = face
    if not file.endswith(".ttc"):
        return FontProperties(fname=FONT_DIRS[0] / file, size=size)
    own = pathlib.Path(tempfile.gettempdir()) / "toronto-through-time-fonts" / (name.replace(" ", "") + ".ttf")
    if not own.exists():
        from fontTools.ttLib import TTCollection
        source = next(d / file for d in FONT_DIRS if (d / file).exists())
        one = next(f for f in TTCollection(source).fonts if f["name"].getDebugName(4) == name)
        own.parent.mkdir(exist_ok=True)
        one.save(own)
    return FontProperties(fname=own, size=size)


def title(fig, name, ink, face, size=58, widest=0.86):
    """The name (TITLES) in capitals across the top, made smaller until it fits the width."""
    name = TITLES.get(name, name)
    if "\n" in name:
        size = 42
    text = fig.text(0.5, 0.916 if "\n" in name else 0.912, name.upper(), ha="center", va="center", color=ink,
                    fontproperties=font(face, size), linespacing=1.12)
    width = text.get_window_extent(fig.canvas.get_renderer()).width / fig.bbox.width
    if width > widest:
        text.set_fontsize(size * widest / width)


def steps_of(first, last, n):
    """The years where one flat colour ends and the next begins: n colours at most, in steps of
    a round number of years from first, the last one running to last."""
    step = max(5, int(round((last - first) / n / 5)) * 5)
    breaks = [y for y in range(first, first + step * n, step) if y < last]
    return np.array(breaks + [last])


def legend(fig, first, last, ink, text, breaks=None, older=False):
    """The colour scale with its years and "Year Built" under it: one bar from first to last,
    or with breaks a block for each flat colour and the years between them. older: there are
    buildings from before first, which have its colour."""
    box = [0.275, 0.092, 0.45, 0.013]
    if breaks is None:
        bar = fig.add_axes(box)
        bar.imshow(np.linspace(0, 1, 256)[None], cmap=SCALE, aspect="auto")
        bar.axis("off")
        fig.text(0.26, 0.098, f"before {first}" if older else first, ha="right", va="center", color=ink, fontproperties=font(text, 22))
        fig.text(0.74, 0.098, last, ha="left", va="center", color=ink, fontproperties=font(text, 22))
    else:
        n = len(breaks) - 1
        box = [0.14, 0.095, 0.72, 0.016]
        bar = fig.add_axes(box)
        for i, colour in enumerate(SCALE(np.linspace(0, 1, n))):
            bar.add_patch(plt.Rectangle((i + 0.03, 0), 0.94, 1, color=colour, linewidth=0))
        bar.set_xlim(0, n)
        bar.axis("off")
        for i, year in enumerate(breaks):
            fig.text(box[0] + box[2] * i / n, 0.076, year, ha="center", va="center", color=ink, fontproperties=font(text, 16))
    fig.text(0.5, 0.036, "YEAR BUILT", ha="center", va="center", color=ink, fontproperties=font(text, 17))


def outline(name, area, kind, line=0.45, title=True, by_year=False, first=None, last=None, face="futura"):
    """The buildings as lines on one ground (a key of OUTLINES), as a PNG and a PDF."""
    rings, years = buildings(area)
    if not rings:
        raise SystemExit(f"no buildings in {name}")
    ground, ink = OUTLINES[kind]
    fig = plt.figure(figsize=(SIZE[0] / 100, SIZE[1] / 100), dpi=100, facecolor=ground or "none")
    if title:
        title(fig, name, ink, FACES[face][0])
    low = 0.15 if by_year else 0.03
    ax = fig.add_axes([0.04, low, 0.92, (0.88 if title else 0.97) - low])
    lines = PolyCollection(metres(rings, area), facecolors="none", edgecolors=ink, linewidths=line, joinstyle="miter", antialiaseds=True)
    if by_year:
        first, last = scale_ends(years, first, last)
        lines.set_edgecolors(SCALE(Normalize(first, last, clip=True)(years)))
        legend(fig, first, last, ink, FACES[face][1])
    ax.add_collection(lines)
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.axis("off")
    OUT.mkdir(exist_ok=True)
    path = OUT / f"{slug(name)}-outline-{'years-' if by_year else ''}{kind}.png"
    for file, dpi in ((path, 500), (path.with_suffix(".pdf"), None)):
        fig.savefig(file, dpi=dpi, facecolor=ground or "none", transparent=ground is None)
    plt.close(fig)
    print(f"{path} and .pdf: {len(rings)} buildings", flush=True)
    return path


def poster(name, area, first=None, last=None, kind="black", steps=0, face="futura"):
    """The buildings filled with the colour of their year on one ground (a key of OUTLINES), as a
    PNG and a PDF. With steps the years fall into that many flat colours."""
    rings, years = buildings(area)
    if not rings:
        raise SystemExit(f"no buildings in {name}")
    same = not first and not last   # the scale every poster shares, so a colour means the same years on all of them
    first, last = scale_ends(years, first, last)
    ground, ink = OUTLINES[kind]
    bold, text = FACES[face]
    breaks = steps_of(first, last, steps) if steps else None
    if same and steps == len(ERAS) + 1 and first < ERAS[0]:
        breaks = np.array([int(years.min()), *ERAS, last])
    elif same and not steps:
        first, last = SMOOTH[0], max(last, SMOOTH[1])
    if steps:
        colours = SCALE(np.linspace(0, 1, len(breaks) - 1))[np.searchsorted(breaks[1:-1], years, side="right")]
    else:
        colours = SCALE(Normalize(first, last, clip=True)(years))

    fig = plt.figure(figsize=(SIZE[0] / 100, SIZE[1] / 100), dpi=100, facecolor=ground or "none")
    title(fig, name, ink, bold)
    ax = fig.add_axes([0.05, 0.15, 0.9, 0.705])
    # a hair of the same colour round each shape closes the seams between the parts of one building
    ax.add_collection(PolyCollection(metres(rings, area), facecolors=colours, edgecolors=colours, linewidths=0.2, joinstyle="miter"))
    ax.autoscale_view()
    ax.set_aspect("equal")
    ax.axis("off")
    legend(fig, first, last, ink, text, breaks, bool(years.min() < first))

    OUT.mkdir(exist_ok=True)
    tags = ([f"{len(breaks) - 1}-colours"] if steps else []) + ([kind] if kind != "black" else []) + ([face] if face != "futura" else [])
    path = OUT / ("-".join([slug(name), *tags]) + ".png")
    for file, dpi in ((path, 500), (path.with_suffix(".pdf"), None)):
        fig.savefig(file, dpi=dpi, facecolor=ground or "none", transparent=ground is None)
    plt.close(fig)
    print(f"{path} and .pdf: {len(rings)} buildings, scale {first} to {last}", flush=True)
    return path


def all_areas():
    """Every area a poster can be made of, by name: the City's neighbourhoods and our own outlines."""
    areas = {f["properties"]["AREA_NAME"]: shapely.geometry.shape(f["geometry"])
             for f in json.loads((ROOT / "data" / "raw" / "neighbourhoods.geojson").read_text())["features"]}
    for own in sorted((ROOT / "data" / "manual" / "areas").glob("*.geojson")):
        for f in json.loads(own.read_text())["features"]:
            areas[f["properties"]["name"]] = shapely.geometry.shape(f["geometry"])
    return areas


def old_city_names(areas):
    """The names of the areas of the old City of Toronto (two fifths or more inside it), less SKIP."""
    old = shapely.geometry.shape(next(f for f in json.loads((ROOT / "data" / "raw" / "former_municipalities.geojson").read_text())["features"]
                                      if f["properties"]["AREA_NAME"] == "TORONTO")["geometry"]).buffer(0)
    return sorted(n for n, a in areas.items() if a.buffer(0).intersection(old).area > 0.4 * a.area and n not in SKIP)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("name", nargs="*")
    p.add_argument("--list", action="store_true")
    p.add_argument("--old-city", action="store_true")
    p.add_argument("--from", dest="first", type=int)
    p.add_argument("--to", dest="last", type=int)
    p.add_argument("--outline", nargs="+", choices=list(OUTLINES), metavar="GROUND")
    p.add_argument("--line", type=float, default=0.45)
    p.add_argument("--no-title", action="store_true")
    p.add_argument("--years", action="store_true")
    p.add_argument("--ground", nargs="+", choices=list(OUTLINES), default=["black"])
    p.add_argument("--steps", type=int, default=0)
    p.add_argument("--font", choices=list(FACES), default="futura")
    args = p.parse_args()
    areas = all_areas()
    if args.old_city:
        args.name += old_city_names(areas)
    if args.list or not args.name:
        print("\n".join(args.name or sorted(areas)))
        args.name = []
    for name in args.name:
        if name not in areas:
            raise SystemExit(f"no neighbourhood called {name!r}; --list shows the names")
        for kind in args.outline or []:
            outline(name, areas[name], kind, args.line, not args.no_title, args.years, args.first, args.last, args.font)
        for kind in [] if args.outline else args.ground:
            poster(name, areas[name], args.first, args.last, kind, args.steps, args.font)
