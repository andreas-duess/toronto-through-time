"""Development applications that are open today: web/public/data/applications.json.

From the City of Toronto's open data, "Development Applications": every application to Community
Planning since 2008 (rezonings, site plans, condominiums, subdivisions), refreshed daily. Kept are
the ones still open (not closed, inactive or refused). Several applications for one address (a rezoning and its site plan)
are one entry with the kinds listed. The coordinates are MTM zone 10 on NAD27 (EPSG:2019; checked
against the City's address points, within 20 m).

The height is read out of the City's description ("a 45-storey building"): the largest number of
storeys it mentions, 0 when it mentions none.

Writes {"asOf": date, "list": [[lon, lat, address, kinds, status, year submitted, storeys,
description, link to the City's file], ...]}, tallest last so that they are drawn on top.

Run: uv run pipeline/applications.py   (again whenever the layer should be brought up to date)
"""
import datetime
import json
import pathlib
import re
import urllib.request

from pyproj import Transformer

ROOT = pathlib.Path(__file__).resolve().parent.parent
API = "https://ckan0.cf.opendata.inter.prod-toronto.ca/api/3/action/"
KINDS = {"OZ": "Rezoning", "SA": "Site plan", "CD": "Condominium", "SB": "Subdivision", "PL": "Part lot control"}
# the City's words for where an application stands, in plain ones
STATUS = {"NOAC Issued": "Approved with conditions", "OMB Approved": "Approved on appeal", "OMB Appeal": "Under appeal",
          "Appeal Received": "Under appeal", "Draft Plan Approved": "Draft plan approved", "Final Approval Completed": "Approved",
          "Amend Drft Plan App": "Draft plan being changed", "Council Approved": "Approved by Council",
          "Approved w/Conditions at Council": "Approved with conditions", "OMB Partially Approved": "Partly approved on appeal",
          "Circulated": "Under review", "Under Review": "Under review", "Application Received": "Received"}
GONE = {"Closed", "Inactive", "Refused", "Appeal Dismissed"}  # not coming: left out
STOREYS = re.compile(r"(\d{1,3})[\s-]*(?:storey|story|storeys|stories)\b", re.I)
WORDS = 300  # letters of the description that are kept


def ask(action, **query):
    q = "&".join(f"{k}={v}" for k, v in query.items())
    with urllib.request.urlopen(f"{API}{action}?{q}", timeout=180) as r:
        return json.load(r)["result"]


def short(text):
    text = " ".join((text or "").split())
    return text if len(text) <= WORDS else text[:WORDS].rsplit(" ", 1)[0] + " …"


if __name__ == "__main__":
    table = next(r["id"] for r in ask("package_show", id="development-applications")["resources"] if r.get("datastore_active"))
    rows = ask("datastore_search", id=table, limit=50000)["records"]
    to_lonlat = Transformer.from_crs(2019, 4326, always_xy=True)
    places = {}
    for r in rows:
        status = r["STATUS"].strip()
        if status in GONE or not r["X"] or not r["Y"]:
            continue
        address = " ".join(p.strip() for p in (r["STREET_NUM"], (r["STREET_NAME"] or "").title(), (r["STREET_TYPE"] or "").title(), r["STREET_DIRECTION"]) if p and p.strip())
        lon, lat = to_lonlat.transform(float(r["X"]), float(r["Y"]))
        p = places.setdefault(address, {"at": (round(lon, 5), round(lat, 5)), "kinds": [], "status": status, "date": "", "text": "", "link": ""})
        kind = KINDS.get(r["APPLICATION_TYPE"], r["APPLICATION_TYPE"])
        if kind not in p["kinds"]:
            p["kinds"].append(kind)
        date = (r["DATE_SUBMITTED"] or "")[:10]
        if date >= p["date"]:   # where it stands is the newest application's word
            p.update(date=date, status=status, link=(r["APPLICATION_URL"] or "").replace("http://app.toronto.ca/", "https://secure.toronto.ca/") or p["link"])
        if len(r["DESCRIPTION"] or "") > len(p["text"]):
            p["text"] = r["DESCRIPTION"]
    out = []
    for address, p in places.items():
        storeys = max((int(n) for n in STOREYS.findall(p["text"]) if int(n) <= 110), default=0)
        out.append([*p["at"], address, ", ".join(p["kinds"]), STATUS.get(p["status"], p["status"]), int(p["date"][:4] or 0), storeys, short(p["text"]), p["link"]])
    out.sort(key=lambda r: (r[6], r[2]))
    path = ROOT / "web" / "public" / "data" / "applications.json"
    path.write_text(json.dumps({"asOf": datetime.date.today().isoformat(), "list": out}, separators=(",", ":"), ensure_ascii=False))
    tall = [r for r in out if r[6] >= 30]
    print(f"{len(rows)} applications; {len(out)} open places; {sum(1 for r in out if r[6])} with a height, {len(tall)} of 30 storeys or more; "
          f"{path.stat().st_size / 1e6:.1f} MB", flush=True)
    print("statuses:", sorted({r[4] for r in out}))
