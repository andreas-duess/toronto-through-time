"""The poster shop: web/public/posters.html, a page for each poster (web/public/posters/<name>.html)
the page for realtors (web/public/realtor-closing-gifts.html, gifts() below) and the pictures on them
(web/public/img/posters/). Also lists the pages in sitemap.xml.

One poster for each neighbourhood of the old city that pipeline/poster.py has drawn (the smooth
scale on black, posters/<name>.png), shown in a frame. The frame is drawn by the page, so one
picture serves every frame colour. A poster's own page has a few sentences counted from the map's
data here (buildings, oldest year, the years most of them are from) and a link to the place on the map.

What is for sale, the sizes and the prices are in OFFER below. Ordering is not connected: the
order button is off and says so (OPEN).

The wording for search engines (titles, descriptions, headings) follows what people in Canada
type into Google, looked up with DataForSEO on 1 December 2026; searches a month:
  toronto map 18,100 · toronto souvenirs 1,000 · toronto gifts / gifts from toronto 390 ·
  toronto posters / prints 390 · toronto neighbourhood map / map of toronto neighbourhoods 390 ·
  toronto home decor 390 · toronto art prints 320 · toronto wall art 260 ·
  "<neighbourhood> map": high park 1,300, parkdale 90, cabbagetown 90, riverdale 70 and so on

Run after poster.py: uv run --with matplotlib --with pillow pipeline/shop.py
"""
import datetime
import html
import json
import pathlib

import numpy as np
from PIL import Image

import poster

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web" / "public"
PICTURES = WEB / "img" / "posters"
SITE = "https://torontothroughtime.com"
SMALL, LARGE = 640, 1600  # pixels wide: on the wall, and on a poster's own page
OPEN = False  # True once ordering works: wakes the order button

# (what, size, price in Canadian dollars; 0 = not set). The first is the one a poster opens on.
# Sizes and frames are what Printful makes in Canada for a 4:5 picture (looked up 1 December 2026):
# framed 8 x 10 and 16 x 20, in black and red oak; white frames and 24 x 30 are not made here.
# $215 is the middle of the range that leaves about $70 to $100 on a framed 16 x 20 after the
# print, shipping, HST and card fees (about $122). A proposal, not a decision.
OFFER = [("Framed", "16 × 20 in", 215), ("Framed", "8 × 10 in", 0), ("Print only", "16 × 20 in", 0)]
FRAMES = [("oak", "Oak"), ("black", "Black"), ("none", "No frame")]
NAV = '<nav class="top"><a class="mark" href="/">Toronto Through Time</a><a href="/posters" aria-current="page">Posters</a><a href="/methodology">How it was made</a></nav>'
FOOT = '<footer class="foot"><a href="/sources">Sources</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a><a href="mailto:hi@torontothroughtime.com">Report a bug</a></footer>'
# the script of every shop page: the frame chosen on one page is the frame on the next
SCRIPT = """<script>
function frame(value) {
  document.body.dataset.frame = value;
  for (const input of document.querySelectorAll(".frames input")) input.checked = input.value === value;
  // without a frame only the print can be had, with one only the framed
  const offers = document.querySelector(".offers");
  if (offers) {
    let first = null;
    for (const label of offers.querySelectorAll("label")) {
      const show = label.textContent.startsWith("Framed") === (value !== "none");
      label.hidden = !show;
      if (show && !first) first = label.querySelector("input");
    }
    if (first && offers.querySelector("input:checked").closest("label").hidden) first.checked = true;
  }
  try { sessionStorage.setItem("frame", value); } catch (e) {}
}
document.addEventListener("change", e => { if (e.target.closest(".frames")) frame(e.target.value); });
let chosen = null;
try { chosen = sessionStorage.getItem("frame"); } catch (e) {}
frame(document.querySelector('.frames input[value="' + chosen + '"]') ? chosen : document.body.dataset.frame);
</script>"""

Image.MAX_IMAGE_PIXELS = None


def pictures(slug):
    """The two sizes of one poster for the pages, made once."""
    PICTURES.mkdir(parents=True, exist_ok=True)
    source = poster.OUT / f"{slug}.png"
    for width in (SMALL, LARGE):
        out = PICTURES / f"{slug}-{width}.jpg"
        if not out.exists() or out.stat().st_mtime < source.stat().st_mtime:
            im = Image.open(source).convert("RGB")
            im.resize((width, width * im.height // im.width), Image.LANCZOS).save(out, quality=86, optimize=True, progressive=True)


def price(dollars):
    return f"${dollars}" if dollars else "Price to come"


def frames():
    return ('<fieldset class="frames"><legend>Frame</legend>'
            + "".join(f'<label><input type="radio" name="frame" value="{key}"{" checked" if i == 0 else ""} /><span>{label}</span></label>'
                      for i, (key, label) in enumerate(FRAMES)) + "</fieldset>")


def head(title, description, path, picture, extra=""):
    return f"""<!doctype html>
<html lang="en-CA">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>{title}</title>
<meta name="description" content="{description}" />
<link rel="canonical" href="{SITE}{path}" />
<meta property="og:type" content="website" />
<meta property="og:url" content="{SITE}{path}" />
<meta property="og:title" content="{title}" />
<meta property="og:description" content="{description}" />
<meta property="og:image" content="{SITE}{picture}" />
<meta name="twitter:card" content="summary_large_image" />
{extra}<link rel="stylesheet" href="/site.css" />
<link rel="stylesheet" href="/posters.css" />
<script src="/consent.js" defer></script>
</head>
<body class="shop" data-frame="{FRAMES[0][0]}">
{NAV}
"""


def place(name):
    """The name as it is written in a sentence."""
    return html.escape(poster.TITLES.get(name, name).replace("\n", "-"))


def wall(names):
    cards = "\n".join(
        f'<li><a class="card" href="/posters/{poster.slug(n)}"><span class="frame"><img src="/img/posters/{poster.slug(n)}-{SMALL}.jpg" '
        f'alt="{place(n)} map poster: every building in the Toronto neighbourhood, coloured by the year it was built" '
        f'width="{SMALL}" height="{SMALL * 5 // 4}"{"" if i < 4 else " loading=lazy"} /></span><b>{place(n)}</b></a></li>'
        for i, n in enumerate(names))
    title = "Toronto Neighbourhood Map Posters | Toronto Art Prints &amp; Gifts"
    description = (f"Map posters of {len(names)} Toronto neighbourhoods. Every building is coloured by the year it was built. "
                   "Framed art prints for your wall, and a Toronto gift for anyone who loves their street.")
    data = {"@context": "https://schema.org", "@type": "CollectionPage", "name": "Toronto neighbourhood map posters", "url": f"{SITE}/posters",
            "description": description, "about": {"@type": "City", "name": "Toronto", "sameAs": "https://www.wikidata.org/wiki/Q172"},
            "mainEntity": {"@type": "ItemList", "numberOfItems": len(names), "itemListElement": [
                {"@type": "ListItem", "position": i + 1, "name": f"{html.unescape(place(n))} map poster", "url": f"{SITE}/posters/{poster.slug(n)}"}
                for i, n in enumerate(names)]}}
    return head(title, description, "/posters", f"/img/posters/parkdale-{LARGE}.jpg",
                f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>\n') + f"""<header>
<h1>Toronto neighbourhood map posters</h1>
<p class="lede">These posters show every building in a Toronto neighbourhood, coloured by the year it was built. The oldest buildings are red and the newest are blue. The years come from several sources, including city records and fire insurance maps going back to 1880. The posters cover {len(names)} neighbourhoods of the old City of Toronto, from High Park to the Beaches.</p>
{frames()}
</header>
<ul class="wall">
{cards}
</ul>
{FOOT}
{SCRIPT}
</body>
</html>
"""


def era(years):
    """The stretch of years (as poster.ERAS cuts them) most of the buildings are from: its share and its words."""
    edges = [0, *poster.ERAS, 9999]
    counts, _ = np.histogram(years, edges)
    i = int(counts.argmax())
    words = ("were built before 1900" if i == 0 else f"have been built since {edges[i]}" if i == len(counts) - 1
             else f"were built between {edges[i]} and {edges[i + 1] - 1}")
    return counts[i] / len(years), words


def one(name, area, before, after):
    """A poster's own page."""
    slug, where = poster.slug(name), place(name)
    _, years = poster.buildings(area)
    share, words = era(years)
    share = "Most" if share >= 0.5 else f"The largest share, {round(share * 100)}%,"
    title = f"{where} Map Poster | Toronto Neighbourhood Art Print"
    description = (f"A map poster of {where}, Toronto: all {len(years):,} buildings drawn from above and coloured by the year they were built. "
                   "A framed art print for your wall or a Toronto gift.")
    options = "".join(f'<label><input type="radio" name="offer" value="{i}"{" checked" if i == 0 else ""} /><span>{w}, {s}</span><i>{price(d)}</i></label>'
                      for i, (w, s, d) in enumerate(OFFER))
    data = {"@context": "https://schema.org", "@type": "VisualArtwork", "name": f"{html.unescape(where)} map poster", "url": f"{SITE}/posters/{slug}",
            "image": f"{SITE}/img/posters/{slug}-{LARGE}.jpg", "description": html.unescape(description), "artform": "Poster", "artMedium": "Print",
            "creator": {"@type": "Person", "name": "Andreas Duess", "url": "https://duess.com/"},
            "about": {"@type": "Place", "name": f"{html.unescape(where)}, Toronto"},
            "isPartOf": {"@type": "CollectionPage", "name": "Toronto neighbourhood map posters", "url": f"{SITE}/posters"}}
    lon, lat = area.centroid.x, area.centroid.y
    return head(title, description, f"/posters/{slug}", f"/img/posters/{slug}-{LARGE}.jpg",
                f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>\n') + f"""<p class="back"><a href="/posters">All Toronto neighbourhood posters</a></p>
<main class="poster">
<div class="frame"><img src="/img/posters/{slug}-{LARGE}.jpg" alt="{where} map poster: every building in the Toronto neighbourhood from above, coloured by the year it was built" width="{LARGE}" height="{LARGE * 5 // 4}" /></div>
<div class="buy">
<h1>{where} map poster</h1>
<p>This poster shows all {len(years):,} buildings in {where}, Toronto. Each building is coloured by the year it was built. The oldest buildings are red and the newest are blue. The oldest building on the poster dates from {int(years.min())}. {share} {words}.</p>
{frames()}
<fieldset class="offers"><legend>Size</legend>{options}</fieldset>
<button class="order" disabled>{"Order" if OPEN else "Ordering opens soon"}</button>
<p class="more"><a href="/#year=2026.0&amp;c={lon:.5f},{lat:.5f}&amp;z=14.50&amp;p=60&amp;b=10">See {where} on the map, from 1793 to today</a></p>
</div>
</main>
<p class="turn"><a href="/posters/{poster.slug(before)}">← {place(before)}</a><a href="/posters/{poster.slug(after)}">{place(after)} →</a></p>
{FOOT}
{SCRIPT}
</body>
</html>
"""


GIFTS = "/realtor-closing-gifts"   # the page for realtors; in the sitemap, linked from no other page
SHOWN = ["Parkdale", "The Beaches", "Annex", "Junction Area"]   # the posters shown on it
# searches a month in Canada (DataForSEO, 1 December 2026): housewarming gift 9,900 · new home gift 1,000 ·
# realtor gifts 210 · new homeowner gift 110 · realtor closing gifts 70 · real estate closing gifts 70
QUESTIONS = [
    ("Is my client's house on the poster?",
     "Every building that stands in the neighbourhood today is on the poster. A house finished in the last year or two may be missing."),
    ("How do you know when each house was built?",
     "About one building in seven has a year on record, from the city's heritage list, building permits or apartment records. "
     "The rest are best guesses, usually right to within ten years."),
    ("What if my client's neighbourhood is not on the list?",
     "The posters cover the old City of Toronto so far. Etobicoke, York, North York, East York and Scarborough are not available yet."),
]


def gifts(names):
    """The page for realtors: the posters as a closing gift."""
    title = "Realtor Closing Gifts in Toronto | Neighbourhood Map Posters"
    description = ("A closing gift for Toronto home buyers: a framed map poster of their new neighbourhood, with every building coloured by the year it was built. "
                   f"{len(names)} neighbourhoods.")
    cards = "\n".join(
        f'<li><a class="card" href="/posters/{poster.slug(n)}"><span class="frame"><img src="/img/posters/{poster.slug(n)}-{SMALL}.jpg" '
        f'alt="{place(n)} map poster, a closing gift for a home buyer in {place(n)}, Toronto" width="{SMALL}" height="{SMALL * 5 // 4}" /></span><b>{place(n)}</b></a></li>'
        for n in SHOWN)
    links = ", ".join(f'<a href="/posters/{poster.slug(n)}">{place(n)}</a>' for n in names)
    sizes = " or ".join(dict.fromkeys(size for what, size, _ in OFFER if what == "Framed"))
    data = {"@context": "https://schema.org", "@type": "FAQPage", "mainEntity": [
        {"@type": "Question", "name": q, "acceptedAnswer": {"@type": "Answer", "text": a}} for q, a in QUESTIONS]}
    questions = "\n".join(f"<h3>{html.escape(q)}</h3>\n<p>{html.escape(a)}</p>" for q, a in QUESTIONS)
    return head(title, description, GIFTS, f"/img/posters/parkdale-{LARGE}.jpg",
                f'<script type="application/ld+json">{json.dumps(data, ensure_ascii=False)}</script>\n') + f"""<header>
<h1>Realtor closing gifts for Toronto home buyers</h1>
<p class="lede">A framed map poster of the neighbourhood your client has just bought in. Every building is on it, coloured by the year it was built, so they can find their new house and see how old the street around it is.</p>
{frames()}
</header>
<ul class="wall four">
{cards}
</ul>
<section class="text">
<h2>What the gift is</h2>
<p>Each poster shows one Toronto neighbourhood from above. The oldest buildings are red and the newest are blue. It comes framed in oak or black, at {sizes}, or as a print without a frame.</p>
<h2>Why realtors give it</h2>
<ul>
<li>It is about the place your client chose. Their house and their street are on it.</li>
<li>It suits any buyer as a new home gift or a housewarming gift: a first condo, a family house, a move across town.</li>
<li>It is made to hang on a wall and keep.</li>
</ul>
<h2>{len(names)} Toronto neighbourhoods</h2>
<p>There is a poster for each of these neighbourhoods of the old City of Toronto: {links}.</p>
<p><a href="/posters">See all the posters</a></p>
<h2>How to order</h2>
<p>Ordering opens soon. To be told when it does, or to ask about gifts for several clients, write to <a href="mailto:hi@torontothroughtime.com">hi@torontothroughtime.com</a>.</p>
<h2>Questions</h2>
{questions}
<p><a href="/methodology">How the years were found</a></p>
</section>
{FOOT}
{SCRIPT}
</body>
</html>
"""


def sitemap(names):
    """Put the shop's pages in sitemap.xml, in place of any that are there."""
    path = WEB / "sitemap.xml"
    kept = [line for line in path.read_text().splitlines() if "/posters" not in line and GIFTS not in line and "</urlset>" not in line]
    today = datetime.date.today().isoformat()
    pages = ["/posters", GIFTS] + [f"/posters/{poster.slug(n)}" for n in names]
    path.write_text("\n".join(kept + [f"  <url><loc>{SITE}{p}</loc><lastmod>{today}</lastmod></url>" for p in pages] + ["</urlset>"]) + "\n")


if __name__ == "__main__":
    areas = poster.all_areas()
    names = sorted(poster.old_city_names(areas), key=lambda n: poster.TITLES.get(n, n).removeprefix("The "))
    for name in names:
        pictures(poster.slug(name))
    (WEB / "posters.html").write_text(wall(names))
    pages = WEB / "posters"
    pages.mkdir(exist_ok=True)
    for old in pages.glob("*.html"):
        old.unlink()
    for i, name in enumerate(names):
        (pages / f"{poster.slug(name)}.html").write_text(one(name, areas[name], names[i - 1], names[(i + 1) % len(names)]))
    (WEB / f"{GIFTS[1:]}.html").write_text(gifts(names))
    sitemap(names)
    size = sum(f.stat().st_size for f in PICTURES.glob("*.jpg"))
    print(f"wrote posters.html and {len(names)} poster pages; pictures {size / 1e6:.1f} MB", flush=True)
