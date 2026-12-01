"""The poster shop page: web/public/posters.html and the pictures on it (web/public/img/posters/).

One card for each neighbourhood of the old city that pipeline/poster.py has drawn (the smooth
scale on black, posters/<name>.png), shown in a frame. The frame is drawn by the page, so one
picture serves every frame colour.

What is for sale, the sizes and the prices are in OFFER below. Ordering is not connected:
the buttons do nothing yet, and the page says so and is kept out of search engines (LIVE).

Run after poster.py: uv run --with matplotlib --with pillow pipeline/shop.py
"""
import html
import json
import pathlib

from PIL import Image

import poster

ROOT = pathlib.Path(__file__).resolve().parent.parent
WEB = ROOT / "web" / "public"
PICTURES = WEB / "img" / "posters"
SMALL, LARGE = 640, 1600  # pixels wide: on the card, and opened
LIVE = False  # True once ordering works: drops the notice and lets search engines in

# (what, size, price in Canadian dollars; 0 = not set). The first is the one a poster opens on.
# Sizes and frames are what Printful makes in Canada for a 4:5 picture (looked up 1 December 2026):
# framed 8 x 10 and 16 x 20, in black and red oak; white frames and 24 x 30 are not made here.
# $215 is the middle of the range that leaves about $70 to $100 on a framed 16 x 20 after the
# print, shipping, HST and card fees (about $122). A proposal, not a decision.
OFFER = [("Framed", "16 × 20 in", 215), ("Framed", "8 × 10 in", 0), ("Print only", "16 × 20 in", 0)]
FRAMES = [("oak", "Oak"), ("black", "Black"), ("none", "No frame")]

Image.MAX_IMAGE_PIXELS = None


def pictures(slug):
    """The two sizes of one poster for the page, made once."""
    PICTURES.mkdir(parents=True, exist_ok=True)
    source = poster.OUT / f"{slug}.png"
    for width in (SMALL, LARGE):
        out = PICTURES / f"{slug}-{width}.jpg"
        if not out.exists() or out.stat().st_mtime < source.stat().st_mtime:
            im = Image.open(source).convert("RGB")
            im.resize((width, width * im.height // im.width), Image.LANCZOS).save(out, quality=86, optimize=True, progressive=True)


def price(dollars):
    return f"${dollars}" if dollars else "Price to come"


def card(name):
    slug = poster.slug(name)
    pictures(slug)
    title = html.escape(poster.TITLES.get(name, name).replace("\n", "-"))
    return (f'<li><button class="card" data-slug="{slug}" data-title="{title}">'
            f'<span class="frame"><img src="/img/posters/{slug}-{SMALL}.jpg" alt="Poster of {title}: its buildings from above, coloured by the year each was built" '
            f'width="{SMALL}" height="{SMALL * 5 // 4}" loading="lazy" /></span>'
            f'<b>{title}</b></button></li>')


def page(cards):
    what, size, dollars = OFFER[0]
    frames = "".join(f'<label><input type="radio" name="frame" value="{key}"{" checked" if i == 0 else ""} /><span>{label}</span></label>'
                     for i, (key, label) in enumerate(FRAMES))
    options = "".join(f'<label><input type="radio" name="offer" value="{i}"{" checked" if i == 0 else ""} /><span>{w}, {s}</span><i>{price(d)}</i></label>'
                      for i, (w, s, d) in enumerate(OFFER))
    notice = "" if LIVE else '<p class="notice">A preview. Ordering is not open yet.</p>'
    robots = "" if LIVE else '<meta name="robots" content="noindex" />\n'
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<meta name="viewport" content="width=device-width, initial-scale=1.0" />
<title>Toronto neighbourhood posters: every building by the year it was built</title>
<meta name="description" content="Posters of {len(cards)} Toronto neighbourhoods, from High Park to the Beaches. Every building is drawn from above and coloured by the year it was built." />
<link rel="canonical" href="https://torontothroughtime.com/posters" />
{robots}<link rel="stylesheet" href="/site.css" />
<link rel="stylesheet" href="/posters.css" />
<script src="/consent.js" defer></script>
</head>
<body class="shop" data-frame="{FRAMES[0][0]}">
<nav><a href="/">Toronto Through Time</a><a href="/posters">Posters</a><a href="/methodology">How it was made</a><a href="/sources">Sources</a><a href="/privacy">Privacy</a><a href="/terms">Terms</a></nav>
<header>
{notice}
<h1>Toronto neighbourhood posters</h1>
<p class="lede">Every building in the neighbourhood, drawn from above and coloured by the year it was built. Red is the oldest, blue the newest. {len(cards)} neighbourhoods of the old city, from High Park to the Beaches.</p>
<fieldset class="frames"><legend>Frame</legend>{frames}</fieldset>
</header>
<ul class="wall">
{chr(10).join(cards)}
</ul>
<dialog id="poster">
<button class="close" aria-label="Close">×</button>
<div class="frame"><img alt="" width="{LARGE}" height="{LARGE * 5 // 4}" /></div>
<div class="buy">
<h2></h2>
<fieldset class="frames"><legend>Frame</legend>{frames.replace('name="frame"', 'name="frame2"')}</fieldset>
<fieldset class="offers"><legend>Size</legend>{options}</fieldset>
<button class="order" disabled>{"Order" if LIVE else "Ordering opens soon"}</button>
</div>
</dialog>
<script>
const body = document.body, dialog = document.getElementById("poster");
// one frame for the whole page: the choice on the wall and the one in the opened poster are the same
function frame(value) {{
  body.dataset.frame = value;
  for (const input of document.querySelectorAll('.frames input')) input.checked = input.value === value;
  // without a frame only the prints can be had, with one only the framed
  const framed = value !== "none";
  let first = null;
  for (const label of dialog.querySelectorAll(".offers label")) {{
    const show = label.textContent.startsWith("Framed") === framed;
    label.hidden = !show;
    if (show && !first) first = label.querySelector("input");
  }}
  if (first && dialog.querySelector(".offers input:checked").closest("label").hidden) first.checked = true;
}}
document.addEventListener("change", e => {{ if (e.target.closest(".frames")) frame(e.target.value); }});
document.querySelector(".wall").addEventListener("click", e => {{
  const card = e.target.closest(".card");
  if (!card) return;
  const img = dialog.querySelector("img");
  img.src = "/img/posters/" + card.dataset.slug + "-{SMALL}.jpg";   // at once, then the sharp one
  const sharp = new Image();
  sharp.onload = () => {{ if (img.dataset.slug === card.dataset.slug) img.src = sharp.src; }};
  img.dataset.slug = card.dataset.slug;
  sharp.src = "/img/posters/" + card.dataset.slug + "-{LARGE}.jpg";
  img.alt = "Poster of " + card.dataset.title;
  dialog.querySelector("h2").textContent = card.dataset.title;
  dialog.showModal();
  history.replaceState(null, "", "#" + card.dataset.slug);
}});
dialog.addEventListener("close", () => history.replaceState(null, "", location.pathname));
dialog.addEventListener("click", e => {{ if (e.target === dialog || e.target.closest(".close")) dialog.close(); }});
frame(body.dataset.frame);
// a link to one poster: /posters#parkdale
if (location.hash.length > 1) document.querySelector('.card[data-slug="' + CSS.escape(location.hash.slice(1)) + '"]')?.click();
</script>
</body>
</html>
"""


if __name__ == "__main__":
    areas = poster.all_areas()
    cards = [card(name) for name in sorted(poster.old_city_names(areas), key=lambda n: poster.TITLES.get(n, n).removeprefix("The "))]
    (WEB / "posters.html").write_text(page(cards))
    size = sum(f.stat().st_size for f in PICTURES.glob("*.jpg"))
    print(f"wrote posters.html: {len(cards)} posters, pictures {size / 1e6:.1f} MB", flush=True)
