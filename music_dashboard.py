#!/usr/bin/env python3
"""
Music dashboard for a Rockbox "database changelog" export.

Usage:
    python3 music_dashboard.py database_changelog.txt
    python3 music_dashboard.py database_changelog.txt -o stats.html --no-open

The changelog is streamed line by line (never loaded as a whole) and reduced
to a few small tables. The result is ONE self-contained HTML file with two pages:

  Top lists  - artists (minutes listened), albums (minutes listened),
               songs (plays), top rated albums (average rating).
               Top 5 each, "Show more" reveals the top 50.
  Ratings    - bar chart for ratings 2-10, rated and unrated song counts.

Definitions
  rated song      rating >= 2          unrated song   rating == 0
  (rating 1 = interlude: counted as neither)
  top rated album sum of ratings of its rated songs / number of rated songs,
                  only albums with at least 3 rated songs
  minutes         Rockbox `playtime` (falls back to playcount * length)
"""
import argparse
import html
import re
import sys
import webbrowser
from collections import defaultdict
from pathlib import Path

FIELD = re.compile(r'(\w+)="(.*?)" (?=\w+=")')
SUFFIX = re.compile(r"\s*\((ipod|rip)\)\s*$", re.I)
NO_ARTIST = {"", "various artists", "<untagged>"}
TOP_N, SHOW_N, MIN_RATED = 5, 50, 3


def num(v):
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def analyse(path):
    songs = []                      # (plays, playtime_ms, title, artist, album)
    artists = defaultdict(lambda: [0, 0])          # name -> [ms, songs]
    albums = defaultdict(lambda: [0, 0, 0, 0])     # key -> [ms, songs, rating_sum, rated_songs]
    ratings = defaultdict(int)
    total = rated = unrated = total_ms = 0
    with open(path, encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if not line.startswith("artist="):
                continue
            d = dict(FIELD.findall(line.rstrip("\n") + ' x="" '))
            plays, rating = num(d.get("playcount")), num(d.get("rating"))
            ms = num(d.get("playtime")) or plays * num(d.get("length"))
            album_artist = d.get("albumartist", "")
            artist = album_artist if album_artist.lower() not in NO_ARTIST else d.get("artist", "")
            album = SUFFIX.sub("", d.get("album", "")) or "(no album)"
            total += 1
            total_ms += ms
            if rating >= 2:
                rated += 1
                ratings[rating] += 1
            elif rating == 0:
                unrated += 1
            a = artists[artist]
            a[0] += ms; a[1] += 1
            b = albums[(artist, album)]
            b[0] += ms; b[1] += 1
            if rating >= 2:
                b[2] += rating; b[3] += 1
            if plays > 0:
                songs.append((plays, ms, d.get("title", ""), d.get("artist", ""), album))
                if len(songs) > 20000:      # keep memory bounded on huge libraries
                    songs.sort(reverse=True); del songs[SHOW_N:]
    songs.sort(reverse=True)
    return {
        "total": total, "ms": total_ms, "rated": rated, "unrated": unrated, "ratings": ratings,
        "artists": sorted(((n, v) for n, v in artists.items() if v[0] > 0), key=lambda x: -x[1][0])[:SHOW_N],
        "albums": sorted(((k, v) for k, v in albums.items() if v[0] > 0), key=lambda x: -x[1][0])[:SHOW_N],
        "songs": songs[:SHOW_N],
        "top_rated": sorted(
            ((k, v) for k, v in albums.items() if v[3] >= MIN_RATED),
            key=lambda x: (-x[1][2] / x[1][3], -x[1][3], x[0][1].lower()))[:SHOW_N],
    }


def minutes(ms):
    return f"{round(ms / 60000):,}"


def row(rank, name, sub, big, small, frac):
    e = html.escape
    return (f'<li class="row" style="--w:{max(frac, 0.02) * 100:.1f}%"><span class="rank">{rank}</span>'
            f'<div class="name"><b title="{e(name)}">{e(name)}</b><span>{e(sub)}</span></div>'
            f'<div class="val"><b>{big}</b><span>{small}</span></div></li>')


def section(sid, cls, title, tagline, rows):
    if not rows:
        body = '<p class="empty">Nothing to show yet.</p>'
        button = ""
    else:
        items = "".join(r.replace('class="row"', 'class="row more"') if i >= TOP_N else r
                        for i, r in enumerate(rows))
        body = f'<ol id="{sid}-list" class="collapsed">{items}</ol>'
        button = (f'<button class="toggle" aria-expanded="false" aria-controls="{sid}-list" '
                  f'data-more="Show top {len(rows)}" data-less="Show less">Show top {len(rows)}</button>'
                  if len(rows) > TOP_N else "")
    return (f'<section class="card {cls}" aria-labelledby="{sid}-h">'
            f'<h2 id="{sid}-h">{html.escape(title)}</h2><p class="tag">{html.escape(tagline)}</p>'
            f'{body}{button}</section>')


def build(r):
    def rel(values):
        top = max(values, default=1) or 1
        return [v / top for v in values]

    fa = rel([v[0] for _, v in r["artists"]])
    fb = rel([v[0] for _, v in r["albums"]])
    fs = rel([x[0] for x in r["songs"]])
    artists = [row(i, n, f"{v[1]:,} songs", minutes(v[0]), "minutes", fa[i - 1]) for i, (n, v) in enumerate(r["artists"], 1)]
    albums = [row(i, k[1], k[0], minutes(v[0]), "minutes", fb[i - 1]) for i, (k, v) in enumerate(r["albums"], 1)]
    songs = [row(i, t, f"{a} · {al}", f"{p:,}", "play" if p == 1 else "plays", fs[i - 1])
             for i, (p, ms, t, a, al) in enumerate(r["songs"], 1)]
    top_rated = [row(i, k[1], k[0], f"{v[2] / v[3]:.2f}", f"avg of {v[3]} rated songs", v[2] / v[3] / 10)
                 for i, (k, v) in enumerate(r["top_rated"], 1)]
    top_page = "".join([
        section("artists", "violet", "Top artists", "Most minutes listened to", artists),
        section("albums", "orange", "Top albums", "Most minutes listened to", albums),
        section("songs", "lime", "Top songs", "Most plays", songs),
        section("rated", "pink", "Top rated albums",
                f"Average rating, at least {MIN_RATED} rated songs", top_rated),
    ])

    counts = [r["ratings"].get(i, 0) for i in range(2, 11)]
    peak = max(counts + [1])
    bars = "".join(
        f'<div class="col"><div class="area"><div class="bar" style="height:{c / peak * 100:.1f}%">'
        f'<span class="n">{c:,}</span></div></div><span class="lbl">{i}</span></div>'
        for i, c in zip(range(2, 11), counts))
    known = r["rated"] + r["unrated"]
    pct = r["rated"] / known * 100 if known else 0
    ratings_page = (
        '<section class="card dark wide"><h2>Ratings</h2><p class="tag">Songs per rating, 2 to 10</p>'
        f'<div class="chart" role="img" aria-label="Bar chart of songs per rating">{bars}</div></section>'
        '<section class="card dark"><h2>Rated songs</h2><p class="tag">Rating of 2 or higher</p>'
        f'<p class="huge">{r["rated"]:,}</p><div class="split"><i style="width:{pct:.1f}%"></i></div>'
        f'<p class="tag">{pct:.1f}% of rated and unrated songs</p></section>'
        '<section class="card dark"><h2>Unrated songs</h2><p class="tag">Rating of 0</p>'
        f'<p class="huge">{r["unrated"]:,}</p></section>')

    return (TEMPLATE.replace("__TOP__", top_page).replace("__RATINGS__", ratings_page)
            .replace("__SUB__", f'{r["total"]:,} songs · {minutes(r["ms"])} minutes listened'))


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>My music, wrapped</title>
<style>
:root{--bg:#0c0618;--ink:#fff;--muted:#b9aedb;
  --violet:#5b2bd6;--orange:#ff5a36;--lime:#c6ff3a;--pink:#ff9ad1}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);
  font:16px/1.35 "Helvetica Neue","Segoe UI",Arial,sans-serif;font-variant-numeric:tabular-nums}
.wrap{max-width:1240px;margin:0 auto;padding:0 clamp(14px,3vw,40px) 72px}
header{display:flex;flex-wrap:wrap;gap:14px 28px;align-items:center;justify-content:space-between;padding:32px 0 24px}
h1{margin:0;font-size:clamp(30px,5vw,56px);line-height:1;font-weight:900;letter-spacing:-.04em}
.sub{margin:6px 0 0;color:var(--muted)}
nav{display:flex;gap:8px}
nav a{padding:10px 20px;border-radius:999px;color:var(--ink);text-decoration:none;font-weight:800;border:2px solid #3a2c63}
nav a[aria-current=page]{background:var(--lime);border-color:var(--lime);color:#14240a}
nav a:focus-visible,.toggle:focus-visible{outline:3px solid #fff;outline-offset:3px}
.grid{display:grid;gap:clamp(14px,2vw,24px);grid-template-columns:repeat(auto-fit,minmax(min(100%,520px),1fr));align-items:start}
.card{border-radius:28px;padding:clamp(20px,3vw,34px)}
.card.wide{grid-column:1/-1}
.violet{background:var(--violet);--num:var(--lime);--fg:#fff;--soft:#d8cdfb;--bbg:var(--lime);--bfg:#1a0b4a;--ovl:#ff9ad1;--ovo:.5}
.orange{background:var(--orange);--num:#2a0d3d;--fg:#26090a;--soft:#4a1710;--bbg:#26090a;--bfg:#ffd2c4;--ovl:#ffd23a;--ovo:.6}
.lime{background:var(--lime);--num:var(--violet);--fg:#14240a;--soft:#3b5a16;--bbg:#14240a;--bfg:var(--lime);--ovl:#fff;--ovo:.6}
.pink{background:var(--pink);--num:#9b1d6e;--fg:#2b0a3d;--soft:#6a2b73;--bbg:#2b0a3d;--bfg:var(--pink);--ovl:#fff;--ovo:.55}
.dark{background:#1b1033;--num:var(--lime);--fg:#fff;--soft:var(--muted);--bbg:var(--lime);--bfg:#14240a}
.card{color:var(--fg)}
h2{margin:0;font-size:clamp(28px,4vw,44px);line-height:1;font-weight:900;letter-spacing:-.03em}
.tag{margin:6px 0 18px;color:var(--soft);font-weight:600}
ol{list-style:none;margin:0;padding:0}
.row{position:relative;isolation:isolate;display:grid;grid-template-columns:minmax(44px,76px) 1fr auto;gap:8px 14px;
  align-items:center;padding:10px 14px;margin-bottom:6px;border-radius:16px}
.row::before{content:"";position:absolute;inset:0 auto 0 0;width:var(--w);border-radius:inherit;z-index:-1;
  background:var(--ovl);opacity:var(--ovo,.5)}
.row:first-child{padding-top:14px;padding-bottom:14px}
.rank{font-size:clamp(34px,5vw,52px);font-weight:900;letter-spacing:-.05em;color:var(--num);line-height:1}
.row:first-child .rank{font-size:clamp(64px,9vw,104px)}
.name{min-width:0}
.name b{display:block;font-size:clamp(17px,2vw,21px);font-weight:800;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.name span,.val span{display:block;color:var(--soft);font-size:14px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.row:first-child .name b{font-size:clamp(24px,3.4vw,38px);letter-spacing:-.02em;white-space:normal}
.val{text-align:right}
.val b{display:block;font-size:clamp(18px,2.2vw,24px);font-weight:900}
.row:first-child .val b{font-size:clamp(26px,3.6vw,40px)}
.collapsed .more{display:none}
.toggle{all:unset;cursor:pointer;margin-top:14px;padding:12px 22px;border-radius:999px;font-weight:800;
  background:var(--bbg);color:var(--bfg)}
.toggle:hover{filter:brightness(1.15)}
.empty{color:var(--soft)}
.huge{margin:0;font-size:clamp(56px,9vw,112px);font-weight:900;letter-spacing:-.05em;line-height:1;color:var(--num)}
.split{height:14px;border-radius:7px;background:#3a2c63;overflow:hidden;margin:18px 0 10px}
.split i{display:block;height:100%;background:var(--lime)}
.chart{display:flex;gap:clamp(6px,1.6vw,22px);height:360px;padding-top:34px}
.col{flex:1;display:flex;flex-direction:column;align-items:center;min-width:0}
.area{flex:1;width:100%;display:flex;align-items:flex-end;justify-content:center}
.bar{position:relative;width:100%;max-width:84px;min-height:4px;background:var(--lime);border-radius:12px 12px 0 0}
.n{position:absolute;bottom:100%;left:50%;transform:translateX(-50%);padding-bottom:6px;font-weight:900;font-size:clamp(14px,1.8vw,20px)}
.lbl{margin-top:8px;color:var(--muted);font-weight:800;font-size:clamp(14px,1.8vw,20px)}
.page[hidden]{display:none}
@media (max-width:520px){.row{grid-template-columns:40px 1fr auto}.chart{height:280px}}
</style>
</head>
<body>
<div class="wrap">
<header>
  <div><h1>My music, wrapped</h1><p class="sub">__SUB__</p></div>
  <nav aria-label="Pages"><a href="#top" data-page="top">Top lists</a><a href="#ratings" data-page="ratings">Ratings</a></nav>
</header>
<main>
  <div id="page-top" class="page grid">__TOP__</div>
  <div id="page-ratings" class="page grid" hidden>__RATINGS__</div>
</main>
</div>
<script>
function route(){
  const p = location.hash === '#ratings' ? 'ratings' : 'top';
  for (const id of ['top', 'ratings']) document.getElementById('page-' + id).hidden = id !== p;
  document.querySelectorAll('nav a').forEach(a => a.dataset.page === p ? a.setAttribute('aria-current', 'page') : a.removeAttribute('aria-current'));
}
document.querySelectorAll('.toggle').forEach(b => b.addEventListener('click', () => {
  const list = document.getElementById(b.getAttribute('aria-controls'));
  const open = list.classList.toggle('collapsed') === false;
  b.setAttribute('aria-expanded', open);
  b.textContent = open ? b.dataset.less : b.dataset.more;
}));
window.addEventListener('hashchange', route);
route();
</script>
</body>
</html>
"""


def main():
    ap = argparse.ArgumentParser(description="Build an HTML music dashboard from a Rockbox database changelog.")
    ap.add_argument("changelog", help="path to database_changelog.txt")
    ap.add_argument("-o", "--output", default="music_dashboard.html", help="output HTML file")
    ap.add_argument("--no-open", action="store_true", help="do not open the browser")
    args = ap.parse_args()
    if not Path(args.changelog).is_file():
        sys.exit(f"File not found: {args.changelog}")
    result = analyse(args.changelog)
    if not result["total"]:
        sys.exit("No songs found. Is this a Rockbox database changelog?")
    out = Path(args.output)
    out.write_text(build(result), encoding="utf-8")
    print(f"{result['total']} songs -> {out.resolve()}")
    if not args.no_open:
        webbrowser.open(out.resolve().as_uri())


if __name__ == "__main__":
    main()