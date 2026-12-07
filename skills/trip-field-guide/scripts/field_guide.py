#!/usr/bin/env python3
# /// script
# requires-python = ">=3.10"
# dependencies = ["pyyaml>=6"]
# ///
"""Field Guide: a phone-first page for one trip, built from the trip folder.

Reads trip.yaml, places.yaml and Recommendations.md, plus guide.yaml for the
page extras, and optionally bookings.yaml, rates.yaml, weather.json and a second-leg file. Nothing is typed twice,
and every trip fact comes from those files: this script holds none.

  uv run field_guide.py <trip-folder>                    # private copy  -> <trip>/field-guide/index.html
  uv run field_guide.py <trip-folder> --audience family  # group copy    -> <trip>/field-guide-family/index.html
  uv run field_guide.py <trip-folder> --audience demo    # public sample -> <trip>/field-guide-demo/index.html

Add --single-file to put the photos inside index.html, for a host that takes one file only.

The group copy leaves out the money ledger, the private section and every place or line marked for a private crew.
Photos are read from <trip>/field-guide/img/<name>.jpg (credits in img/credits.json). Never hand-edit the output.
Passes, tickets and other papers listed under `documents:` in guide.yaml get a Docs tab. A PDF is shown as a picture of
its first page when PyMuPDF is there (add `--with pymupdf`); a document stays out of the group copy unless it says `share: group`.
The demo copy is for strangers: the group copy, minus documents, flights that are not everyone's, booking notes, owners,
calendar links, suggestions and anything that needs the page's database. guide.yaml `demo:` renames people (`replace`),
leaves out lines (`drop`) and lists words that must never appear (`never`); the build stops if a real name, a `never`
word or a confirmation number from bookings.yaml is still on the page.
"""
import argparse, base64, os, re, json, math, html, datetime as dt, urllib.parse, shutil
from zoneinfo import ZoneInfo
import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN, SECOND = "main", "second"   # leg ids used in the page (data-leg), the script and the stylesheet
E = lambda s: html.escape(str(s if s is not None else ""), quote=True)
def md(s):
    s = E(s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)\s]+)\)", r'<a href="\2" target="_blank" rel="noopener">\1</a>', s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", s)
    return s
def slug(s): return re.sub(r"[^a-z0-9]+", "-", str(s).lower()).strip("-")
def cap(t): return t[:1].upper() + t[1:]
def read(path):
    with open(path, encoding="utf-8") as fh: return fh.read()
def load_yaml(path): return (yaml.safe_load(read(path)) or {}) if os.path.exists(path) else {}
def mday(d): return f"{d:%b} {d.day}"            # "Mar 4" (no %-d: it is not portable)
def wday(d): return f"{d:%a} {d:%b} {d.day}"     # "Tue Mar 4"
def gmaps(name, city, country=""): return "https://www.google.com/maps/search/?api=1&query=" + urllib.parse.quote(", ".join(a for a in (name, city, country) if a))
DOW = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
EVERYONE = {2: "Both", 3: "All three", 4: "All four", 5: "All five", 6: "All six", 7: "All seven", 8: "All eight"}
SYM = {"USD": "$", "EUR": "€", "GBP": "£", "JPY": "¥", "CNY": "¥", "ILS": "₪", "INR": "₹", "KRW": "₩", "THB": "฿", "VND": "₫", "PHP": "₱", "TRY": "₺", "PLN": "zł", "BRL": "R$", "CHF": "CHF"}
LABELCLASS = {"sea": "sealbl", "sea-small": "sealbl sm", "area": "arealbl"}
FILTERS = {"bars": "Bars", "sights": "Sights"}

def parse_recs(path, cities, fix=lambda t: t):
    """Recommendations.md -> {city_key: {history, musttry[], bring[], tips[], night(html), excursions[rows]}}
    A city takes the block whose heading names it; only when the counts match do the rest pair up in order."""
    out = {}
    if not os.path.exists(path): return out
    blocks = re.split(r"\n(?=# [^#])", fix(read(path)))[1:]
    heads = [re.sub(r"[^a-z0-9 ]+", " ", b.split("\n")[0].lower()) for b in blocks]; pairs = []; left = list(range(len(blocks)))
    for c in cities:
        name = re.sub(r"[^a-z0-9 ]+", " ", c["label"].split(" &")[0].lower()).strip()
        i = next((i for i in left if re.search(r"\b" + re.escape(name) + r"\b", heads[i])), None)
        if i is not None: left.remove(i)
        pairs.append((c, i))
    if len(blocks) == len(cities): pairs = [(c, i if i is not None else left.pop(0)) for c, i in pairs]
    for c, b in [(c, blocks[i]) for c, i in pairs if i is not None]:
        secs = {}
        for part in re.split(r"\n(?=### )", b):
            m = re.match(r"### (.+)\n", part)
            if m: secs[m.group(1)] = part[m.end():].strip()
        def sec(word):
            for k, v in secs.items():
                if word in k: return v.split("\n---")[0].strip()
            return ""
        bullets = lambda t: [l[2:].strip() for l in t.split("\n") if l.startswith("- ")]
        ex = [[x.strip() for x in l.strip("|").split("|")] for l in sec("Excursions").split("\n") if l.startswith("|") and not l.startswith("|---") and "Destination" not in l]
        out[c["key"]] = dict(history=sec("Quick History"), musttry=bullets(sec("Must Try")), bring=bullets(sec("Bring Home")), tips=bullets(sec("Local Tips")),
                             night=[p for p in sec("Nightlife").split("\n\n") if p.strip()], excursions=ex)
    return out


def find_geo(name, folder):
    """An outline file: <trip>/geo/<name>.json first, then the ones shipped beside this script."""
    for base in (folder, HERE):
        p = os.path.join(base, "geo", str(name) + ".json")
        if os.path.exists(p): return p
    return None

def route_map(m, stops, spurs, leg_times, folder):
    """Route map over Natural Earth outlines (geo/<name>.json, public domain). m is a `map:` block. Returns "" when it cannot be drawn."""
    box = m.get("box") or {}
    geo_path = find_geo(m.get("geo"), folder) if m.get("geo") else None
    if not geo_path or len(stops) < 1 or not all(k in box for k in ("west", "east", "north", "south")): return ""
    geo = json.loads(read(geo_path))
    lon0, lon1, lat0, lat1, W = box["west"], box["east"], box["north"], box["south"], 440
    mid = m.get("mid", (lat0 + lat1) / 2); bends = m.get("bends"); closed = m.get("closed", False)
    k = W / ((lon1 - lon0) * math.cos(math.radians(mid))); H = (lat0 - lat1) * k
    P = lambda la, lo: ((lo - lon0) * math.cos(math.radians(mid)) * k, (lat0 - la) * k)
    cid = "clip-" + slug(m["geo"])
    path = lambda r: "M" + " L".join(f"{P(b, a)[0]:.1f},{P(b, a)[1]:.1f}" for a, b in r) + "Z"
    s = [f'<svg class="routemap" viewBox="0 0 {W} {H:.0f}" role="img" aria-label="{E(m.get("aria", "Map of the route"))}">',
         f'<defs><clipPath id="{cid}"><rect width="{W}" height="{H:.0f}" rx="12"/></clipPath></defs><g clip-path="url(#{cid})"><rect class="sea" width="{W}" height="{H:.0f}"/>']
    s += [f'<path class="land" d="{path(l["r"])}"/>' for l in geo.get("land", [])]
    s += [f'<path class="lake" d="{path(l["r"])}"/>' for l in geo.get("lakes", [])]
    for lb in m.get("labels") or []:
        x, y = P(lb["lat"], lb["lon"]); s.append(f'<text class="{LABELCLASS.get(lb.get("kind"), "arealbl")}" x="{x:.0f}" y="{y:.0f}">{E(lb["text"])}</text>')
    for t in m.get("towns") or []:
        x, y = P(t["lat"], t["lon"]); s.append(f'<circle class="town" cx="{x:.0f}" cy="{y:.0f}" r="2.5"/><text class="townlbl" x="{x+6:.0f}" y="{y+4:.0f}">{E(t["name"])}</text>')
    for sp in spurs:
        x, y = P(sp["lat"], sp["lon"]); fx, fy = P(*sp["from"])
        s.append(f'<line class="spur" x1="{fx:.0f}" y1="{fy:.0f}" x2="{x:.0f}" y2="{y:.0f}"/><circle class="spur-dot" cx="{x:.0f}" cy="{y:.0f}" r="4.5"/><text class="spur-label halo" x="{x+9:.0f}" y="{y+4:.0f}">{E(sp["name"])}</text>')
    pts = [P(a["lat"], a["lon"]) for a in stops]
    for i in range(len(pts) - 1):
        (x1, y1), (x2, y2) = pts[i], pts[i + 1]; mx, my = (x1 + x2) / 2, (y1 + y2) / 2
        dx, dy = x2 - x1, y2 - y1; L = math.hypot(dx, dy) or 1; bend = (bends[i] if bends and i < len(bends) else 0.16 * (1 if i % 2 else -1)) * L
        cx, cy = mx - dy / L * bend, my + dx / L * bend
        s.append(f'<path class="leg c-{stops[i+1].get("color", "slate")}" d="M{x1:.0f},{y1:.0f} Q{cx:.0f},{cy:.0f} {x2:.0f},{y2:.0f}"/>')
        if i < len(leg_times) and leg_times[i]:
            lx, ly = (mx + cx) / 2, (my + cy) / 2
            s.append(f'<text class="leglbl halo" x="{lx:.0f}" y="{ly+3:.0f}" text-anchor="middle">{E(leg_times[i])}</text>')
    if closed: stops, pts = stops[:-1], pts[:-1]
    for i, (a, (x, y)) in enumerate(zip(stops, pts)):
        dx, dy, anchor = a.get("dx", 16), a.get("dy", 4), a.get("anchor", "start")
        s.append(f'<g class="stop c-{a.get("color", "slate")}"><circle cx="{x:.0f}" cy="{y:.0f}" r="12"/><text class="stop-n" x="{x:.0f}" y="{y+4.5:.0f}">{i+1}</text>'
                 f'<text class="stop-label halo" x="{x+dx:.0f}" y="{y+dy:.0f}" text-anchor="{anchor}">{E(a["label"])}</text>'
                 f'<text class="stop-sub halo" x="{x+dx:.0f}" y="{y+dy+14:.0f}" text-anchor="{anchor}">{E(a.get("sub",""))}</text></g>')
    s.append(f'<g class="scale" transform="translate(16,{H-18:.0f})"><line x1="0" y1="0" x2="{50/111.32*k:.0f}" y2="0"/><text x="0" y="-6">50 km</text></g>')
    s.append(f'<g class="compass" transform="translate({W-26},34)"><path d="M0,-16 L5,6 L0,2 L-5,6Z"/><text y="20" text-anchor="middle">N</text></g></g></svg>')
    return "".join(s)

def gcal(title, start, end, tz=None, where="", details=""):
    """Google Calendar template link. start/end: date (all-day, end exclusive) or aware datetime."""
    if isinstance(start, dt.datetime):
        f = lambda d: d.astimezone(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    else:
        f = lambda d: d.strftime("%Y%m%d")
    q = {"action": "TEMPLATE", "text": title, "dates": f(start) + "/" + f(end)}
    if where: q["location"] = where
    if details: q["details"] = details
    return "https://calendar.google.com/calendar/render?" + urllib.parse.urlencode(q)

def walk_map(w):
    st = w["stops"]; lats = [s["lat"] for s in st]; lons = [s["lon"] for s in st]
    mlat = sum(lats) / len(lats); cosl = math.cos(math.radians(mlat))
    W, H, pad = 340, 260, 30
    wx = (max(lons) - min(lons)) * cosl or 1e-4; wy = (max(lats) - min(lats)) or 1e-4
    k = min((W - 2 * pad) / wx, (H - 2 * pad) / wy)
    ox = (W - wx * k) / 2; oy = (H - wy * k) / 2
    P = lambda s: ((s["lon"] - min(lons)) * cosl * k + ox, (max(lats) - s["lat"]) * k + oy)
    pts = [P(s) for s in st]
    m_per_unit = 111320 / k; target = 300 * (1 if m_per_unit * 80 < 600 else 2 if m_per_unit * 80 < 1500 else 5)
    for t in (100, 200, 300, 500, 1000):
        if t / m_per_unit <= 110: target = t
    dist = sum(math.hypot((b["lon"] - a["lon"]) * cosl, b["lat"] - a["lat"]) * 111.32 for a, b in zip(st, st[1:]))
    o = [f'<svg class="walkmap" viewBox="0 0 {W} {H}" role="img" aria-label="Route sketch for {E(w["title"])}">',
         '<defs><pattern id="g{0}" width="20" height="20" patternUnits="userSpaceOnUse"><path d="M20 0H0V20" class="grid"/></pattern></defs>'.format(slug(w["id"])),
         f'<rect width="{W}" height="{H}" fill="url(#g{slug(w["id"])})"/>',
         '<polyline class="wroute" points="' + " ".join(f"{x:.1f},{y:.1f}" for x, y in pts) + '"/>']
    for i, (x, y) in enumerate(pts):
        cls = "wstop first" if i == 0 else "wstop last" if i == len(pts) - 1 else "wstop"
        o.append(f'<g class="{cls}"><circle cx="{x:.1f}" cy="{y:.1f}" r="9"/><text x="{x:.1f}" y="{y+3.5:.1f}">{i+1}</text></g>')
    o.append(f'<g class="scale" transform="translate(12,{H-10})"><line x1="0" y1="0" x2="{target/m_per_unit:.0f}" y2="0"/><text x="0" y="-5">{target} m</text></g>')
    o.append(f'<g class="compass" transform="translate({W-18},22)"><path d="M0,-12 L4,5 L0,2 L-4,5Z"/><text y="17" text-anchor="middle">N</text></g></svg>')
    return "".join(o), dist

def dir_link(w):
    st = w["stops"]; ll = lambda s: f'{s["lat"]},{s["lon"]}'
    mid = st[1:-1]
    if len(mid) > 9: mid = [mid[round(i * (len(mid) - 1) / 8)] for i in range(9)]
    return ("https://www.google.com/maps/dir/?api=1&travelmode=" + w.get("mode", "walking") + "&origin=" + ll(st[0]) + "&destination=" + ll(st[-1])
            + ("&waypoints=" + urllib.parse.quote("|".join(ll(s) for s in mid)) if mid else ""))

NIGHTWORD = {5: "Big night", 4: "Good night", 3: "Quiet", 2: "Quiet", 1: "Nothing open", 0: ""}
CATS = ["Food & Drink", "Nightlife & Bars", "History & Culture", "Neighborhoods", "Outdoors", "Activities", "Shopping", "Day Trip", "Landmark"]
UNITS = '<span class="units" role="group" aria-label="Temperature unit"><button type="button" data-unit="F">°F</button><button type="button" data-unit="C">°C</button></span>'

IMG_EXT = (".png", ".jpg", ".jpeg", ".webp", ".gif")
def doc_image(src):
    """A PDF becomes a PNG of its first page, with the white margins cut off, saved beside it. Needs PyMuPDF; without it the PDF is linked as it is."""
    if not src.lower().endswith(".pdf"): return src
    png = src[:-4] + ".png"
    if os.path.exists(png) and os.path.getmtime(png) >= os.path.getmtime(src): return png
    try: import pymupdf
    except ImportError:
        print(f"  note: {os.path.basename(src)} is linked, not shown. Run with `--with pymupdf` to show it on the page."); return src
    with pymupdf.open(src) as doc:
        p = doc[0]; low = p.get_pixmap(dpi=36, alpha=False); w, h, n, px = low.width, low.height, low.n, low.samples
        ink = [(i % w, i // w) for i in range(w * h) if min(px[i * n:i * n + 3]) < 235]    # every pixel that is not white paper
        k = 2.0; clip = (pymupdf.Rect(min(x for x, _ in ink) * k - 8, min(y for _, y in ink) * k - 8, (max(x for x, _ in ink) + 1) * k + 8, (max(y for _, y in ink) + 1) * k + 8) & p.rect) if ink else p.rect
        p.get_pixmap(dpi=200, clip=clip).save(png)
    return png

def lead_rest(t):
    m = re.match(r"(.+?[.!?])\s+(.+)", t or "", re.S)
    return (m.group(1), m.group(2)) if m and len(m.group(1)) > 25 else (t or "", "")

def build(folder, audience="private", single=False):
    folder = folder.rstrip("/\\") or folder
    R = lambda f: os.path.join(folder, f)
    trip = load_yaml(R("trip.yaml")); places = load_yaml(R("places.yaml")); g = load_yaml(R("guide.yaml"))
    fam = audience != "private"; demo = audience == "demo"; dm = (g.get("demo") or {}) if demo else {}
    swaps = [(re.compile(r"(?<![A-Za-z])" + re.escape(str(a)) + r"(?![A-Za-z])"), str(b)) for a, b in (dm.get("replace") or {}).items()]
    wordrx = lambda w: re.compile(("(?<![a-z0-9])" if w[:1].isalnum() else "") + re.escape(w.lower()) + ("(?![a-z0-9])" if w[-1:].isalnum() else ""))
    drops = [wordrx(str(x)) for x in dm.get("drop") or []]
    def fix(t):
        for rx, b in swaps: t = rx.sub(b, t)
        return t
    DROPIN = {"plan", "eat", "night", "notes", "options", "booked", "practical", "packing", "actions", "todo", "decisions"}
    def scrub(o, drop=False, key=None):
        """Demo copy: rename people in every string. With drop, also leave out the lines of a day, the tips, the packing
        list and the to-do list that hold a `drop` word."""
        if isinstance(o, str): return fix(o)
        if isinstance(o, dict): return {k: scrub(v, drop, k) for k, v in o.items()}
        if isinstance(o, list):
            flat = lambda x: " ".join(str(v) for v in (x.values() if isinstance(x, dict) else [x])).lower()
            return [scrub(x, drop) for x in o if not (drop and key in DROPIN and any(w.search(flat(x)) for w in drops))]
        return o
    if demo:
        ids = [t_.get("id") for t_ in trip.get("travelers") or []]
        trip = {**scrub({k: v for k, v in trip.items() if k != "travelers"}, True),
                "travelers": [{k: scrub(t_[k]) for k in ("id", "name", "short") if t_.get(k)} | {k: {"date": t_[k]["date"]} for k in ("arrive", "depart") if isinstance(t_.get(k), dict)} for t_ in trip.get("travelers") or []]}
        places = scrub(places); g = scrub(g)
    T = trip.get("trip") or {}; days = trip.get("days") or []; tz = T.get("tz", "UTC")
    if not days: raise SystemExit(f"{folder}/trip.yaml has no days: nothing to build")
    outdir = R({"private": "field-guide", "demo": "field-guide-demo"}.get(audience, "field-guide-family")); os.makedirs(outdir, exist_ok=True)
    imgdir = R(os.path.join("field-guide", "img")); have = {f[:-4] for f in os.listdir(imgdir) if f.endswith(".jpg")} if os.path.isdir(imgdir) else set()
    if fam and os.path.isdir(imgdir): shutil.copytree(imgdir, os.path.join(outdir, "img"), dirs_exist_ok=True, ignore=shutil.ignore_patterns("own"))
    # The travellers' own photos: <trip>/photos/<name>.jpg replace the stock photo of the same name. A demo copy uses them only with `demo: own_photos: true`.
    owndir = R("photos"); own = set(); out_own = os.path.join(outdir, "img", "own")
    if os.path.isdir(owndir) and (not demo or dm.get("own_photos")):
        own = {f[:-4] for f in os.listdir(owndir) if f.endswith(".jpg")}
        shutil.copytree(owndir, out_own, dirs_exist_ok=True)
    elif os.path.isdir(out_own):
        shutil.rmtree(out_own)
    have = have | own
    credits = json.loads(read(os.path.join(imgdir, "credits.json"))) if os.path.exists(os.path.join(imgdir, "credits.json")) else {}
    weather = json.loads(read(R("weather.json"))) if os.path.exists(R("weather.json")) else {}
    rates = load_yaml(R("rates.yaml")); fx = {**((trip.get("trip") or {}).get("fx") or {}), **(rates.get("fx") or {})}   # trip.yaml's own rate, unless rates.yaml has a newer one
    fxall = {k_: v for k_, v in {**fx, **(g.get("fx_extra") or {})}.items() if v}
    sym = {**SYM, **(g.get("symbols") or {})}
    sl = g.get("second_leg") or {}; ml = g.get("main_leg") or {}; fg = {**(g.get("family") or {}), **dm}
    G = load_yaml(R(sl["file"])) if sl.get("file") and os.path.exists(R(sl["file"])) else None
    if G and demo: G = scrub(G, True)
    gs = {x["key"]: x for x in G.get("stops", [])} if G else {}
    country = g.get("country", ""); gcountry = (G or {}).get("country", "")
    cities = places.get("cities") or []; ckey = {c["key"]: c for c in cities}; recs = parse_recs(R("Recommendations.md"), cities, fix)
    if demo:
        keep = lambda t: t.lstrip().startswith("|") or not any(w.search(t.lower()) for w in drops)
        for rc_ in recs.values():
            for k_ in ("musttry", "bring", "tips", "night"): rc_[k_] = [t for t in rc_[k_] if keep(t)]
            rc_["excursions"] = [r for r in rc_["excursions"] if keep(" ".join(r))]
    walks = {w["id"]: w for w in places.get("walks", [])}; reg = g.get("regions") or {}
    rget = lambda k, f, default="": (reg.get(k) or {}).get(f, default)
    rcol = lambda k: rget(k, "color", "slate")
    cshort = lambda c: c["label"].split(" &")[0]
    gd = {(k if isinstance(k, str) else k.isoformat()): v for k, v in (g.get("days") or {}).items()}
    img = lambda k, cls="", alt="": f'<img class="{cls}" src="img/{"own/" if k in own else ""}{k}.jpg" alt="{E(alt)}" loading="lazy">' if k in have else ""
    start, end = T.get("start") or days[0]["date"], T.get("end") or days[-1]["date"]; ndays = len(days)
    travelers = trip.get("travelers") or []; me = g.get("me") or (travelers[0]["id"] if travelers else "")
    me_name = str(me).capitalize(); everyone = EVERYONE.get(len(travelers), "Everyone")
    word = g.get("group_word", "Group")
    crews = g.get("crews") or {}; private_crews = {k for k, v in crews.items() if v.get("private")}
    strip = g.get("strip") or {}

    def wx(k):
        w = weather.get(k)
        if not w: return ""
        wet = "mostly dry" if w["wet_pct"] <= 15 else f'rain about {round(w["wet_pct"]/10)} days in 10'
        return f'<span class="wx">{w["lo"]}–{w["hi"]}°C · {wet}</span>'

    # ---------- calendar ----------
    first = days[0]["date"]
    calhead = "".join(f"<span>{DOW[(first.weekday() + i) % 7]}</span>" for i in range(7))
    cells = []
    for d in days:
        iso = d["date"].isoformat(); x = gd.get(iso, {}); n = (x.get("night") or {}).get("score", 0)
        f = x.get("together", "none"); tbd = "TBD" in x.get("together_note", "")
        marks = ""
        if f in ("all", "am", "pm"): marks += f'<i class="mk fam{" tbd" if tbd else ""}" title="{E(word)} time"></i>'
        if n >= 4: marks += '<i class="mk night" title="Good night out"></i>'
        cells.append(f'<a class="cell c-{rcol(x.get("region"))}" href="#d-{iso}" data-date="{iso}"><b>{d["date"].day}</b><span class="lbl">{E(x.get("short",""))}</span><span class="mks">{marks}</span></a>')
    cal = f'<div class="cal"><div class="calhead">{calhead}</div><div class="calgrid">{"".join(cells)}</div></div>'

    # ---------- days ----------
    crew_re = re.compile("^(" + "|".join(re.escape(v["label"]) for v in crews.values()) + r")([^:]{0,30})?:\s*") if crews else None
    def crew_line(s):
        """A night line belongs to a crew when it starts with the crew's label (or mentions a non-private one)."""
        c = (next((k for k, v in crews.items() if k not in private_crews and v["label"] in s), None)
             or next((k for k, v in crews.items() if s.startswith(v["label"])), "all"))
        txt = crew_re.sub(lambda mm: ((mm.group(2) or "").strip(" ,").capitalize() + ": ") if (mm.group(2) or "").strip(" ,") else "", s) if crew_re else s
        return c, cap(txt)
    def day_title(t):
        for p in strip.get("day_title") or []:
            if t.startswith(p): return cap(t[len(p):])
        return cap(t)
    def plan_text(t):
        for p in strip.get("plan") or []: t = t.replace(p, "")
        return cap(t)
    BADGE = {"all": f"{word} day", "am": f"{word} AM", "pm": f"{word} PM", "eve": f"{word} dinner", "flex": "Free day", "none": ""}
    dayhtml = []; lastreg = None; nights_html = {}
    for i, d in enumerate(days):
        iso = d["date"].isoformat(); x = gd.get(iso, {}); rk = x.get("region"); n = x.get("night") or {}; col = rcol(rk)
        if rk != lastreg:
            lastreg = rk
            dayhtml.append(f'<h3 class="grp c-{col}"><span>{E(rget(rk, "label"))}</span>{wx(rk)}</h3>')
        fn = x.get("together_note", ""); tbd = "TBD" in fn; fbadge = BADGE.get(x.get("together", "none"), "")
        sub = [f'<span class="st fam{" tbd" if tbd else ""}">{E(fbadge)}{" · times needed" if tbd else ""}</span>' if fbadge else "",
               f'<span class="st night n{n.get("score",0)}">{NIGHTWORD[n.get("score",0)]}</span>' if n else ""]
        body = []
        facts = [x.get("notice"), x.get("note"), f'Sunset {x["sunset"]}' if x.get("sunset") else "", f'Moon {round(x.get("moon",0)*100)}%' if x.get("sunset") else ""]
        facts_txt = " · ".join(E(a) for a in facts if a)
        if facts_txt: body.append(f'<p class="facts mono">{facts_txt}</p>')
        if fn: body.append(f'<p class="famnote{" tbd" if tbd else ""}">{E(fn)}</p>')
        if d.get("plan"):
            body.append('<ul class="plan">' + "".join(f'<li><span class="when">{E(p.get("when",""))}</span><span>{md(plan_text(p["what"]))}</span></li>' for p in d["plan"]) + "</ul>")
        if d.get("booked"):
            body.append('<h4>Booked</h4><ul class="plan booked">' + "".join(f'<li><span class="when">{E(b_.get("time",""))}</span><span>{md(b_["what"])}' + (f'<small class="muted">{md(b_["notes"])}</small>' if b_.get("notes") and not fam else "") + "</span></li>" for b_ in d["booked"]) + "</ul>")
        if d.get("walk") and d["walk"] in walks:
            w = walks[d["walk"]]; body.append(f'<a class="walklink" href="#w-{slug(w["id"])}">Today\'s walk: {E(w["title"].split(":")[0])} →</a>')
        if d.get("eat"): body.append('<h4>Eat</h4><ul class="dots">' + "".join(f"<li>{md(e)}</li>" for e in d["eat"]) + "</ul>")
        nl = []
        for s in d.get("night", []):
            c, txt = crew_line(s)
            if fam and c in private_crews: continue
            who = crews[c]["label"] if c in crews else ""
            nl.append(f'<li class="who-{c}{" priv" if c in private_crews else ""}">' + (f'<span class="who">{E(who)}</span> ' if who else "") + f"{md(txt)}</li>")
        nights_html[iso] = "".join(nl)
        if nl: body.append(f'<div class="nightbox"><h4>Tonight · {E(n.get("label",""))}</h4><ul class="nights">' + "".join(nl) + "</ul></div>")
        more = []
        for key, lab in (("options", "If there is time"), ("notes", "Notes")):
            if d.get(key): more.append(f'<h4>{lab}</h4><ul class="dots">' + "".join(f"<li>{md(e)}</li>" for e in d[key]) + "</ul>")
        if d.get("rain"): more.append(f'<h4>If it rains</h4><p>{md(d["rain"] if isinstance(d["rain"], str) else "; ".join(d["rain"]))}</p>')
        if more: body.append('<details class="more"><summary>Options, notes, rain plan</summary>' + "".join(more) + "</details>")
        dayhtml.append(f'<details class="day c-{col}" id="d-{iso}" data-date="{iso}"><summary><span class="dnum"><i>{DOW[d["date"].weekday()]}</i><b>{d["date"].day}</b></span>'
                       f'<span class="dt"><strong>{E(day_title(d.get("title","")))}</strong><span class="sts">{"".join(sub)}</span></span></summary><div class="daybody">{"".join(body)}</div></details>')

    # ---------- map (main leg) ----------
    m = g.get("map") or {}
    rmap = route_map(m, m.get("stops") or [], m.get("spurs") or [], m.get("leg_times") or [], folder) if m else ""
    route_legs = "".join(f'<li class="c-{E(l.get("color", "slate"))}"><span class="lnum">{E(l.get("n", ""))}</span><div><span class="mono muted">{E(l.get("when", ""))}</span><b>{E(l.get("title", ""))}</b><span class="muted">{E(l.get("note", ""))}</span></div></li>' for l in g.get("route_legs") or [])
    mapmain = ""
    if rmap or route_legs:
        fig = f'<figure>{rmap}<figcaption>{E(m.get("caption", "Dotted lines are side trips. Outlines: Natural Earth."))}</figcaption></figure>' if rmap else ""
        mapmain = f'<h2>The route</h2><div class="routegrid">{fig}\n<ol class="legs">{route_legs}</ol></div>'

    # ---------- places ----------
    PRI = {"red": "Must", "yellow": "Good", "green": "If time"}
    def price(local):
        cur = next((c_ for c_ in fxall if sym.get(c_) and sym[c_] in (local or "")), None)
        if not cur: return local or ""
        nums = [float(n.replace(",", "")) * fxall[cur] for n in re.findall(r"\d[\d,]*", local)][:2]
        return local + (" (about $" + "–".join(f"{n:,.0f}" for n in nums) + ")" if nums else "")
    allc = []
    for x in (G.get("stops", []) if G else []):
        gg = (G.get("guides") or {}).get(x["key"], {}); st_ = next((s_ for s_ in G.get("stays", []) if s_.get("stop") == x["key"] and not s_.get("open")), None)
        allc.append(dict(key=x["key"], label=x["label"], cname=x["label"], color=x.get("color", "slate"), photo=x.get("photo"), nights=" · ".join(a for a in (x.get("nights"), x.get("sub")) if a), tagline=gg.get("tagline", ""), wear=x.get("wear", ""), rc=gg,
                         stay=(st_["name"], st_.get("address", "")) if st_ else None, places=[p for p in G.get("places", []) if p["city"] == x["key"]], leg=SECOND, country=gcountry, filters=G.get("filters", ["sights", "bars"])))
    stays_all = trip.get("stays") or []
    for c in cities:
        k = c["key"]; cname = cshort(c)
        stay = next((s for s in stays_all if s.get("id") == rget(k, "stay")), None) if rget(k, "stay") else next((s for s in stays_all if (s.get("short") or s["city"]).split(" (")[0] in c["label"] or cname in s["city"]), None)
        allc.append(dict(key=k, label=c["label"], cname=cname, color=rcol(k), photo=rget(k, "photo", None), nights=rget(k, "nights"), tagline=rget(k, "tagline"), wear=rget(k, "wear"), rc=recs.get(k, {}),
                         stay=(stay["name"], stay.get("address", "").split(" · ")[0]) if stay else None, leg=MAIN, country=country, filters=g.get("filters", ["sights", "bars"]),
                         places=[p for p in places.get("places", []) if p["city"] == k and p.get("pri") != "hotel" and not (fam and p.get("crew") in private_crews)]))
    csec = []
    fold = lambda title, inner: f'<details class="fold"><summary>{title}</summary><div>{inner}</div></details>' if inner else ""
    pick_label = g.get("pick_label", "Top pick")
    for ci, c in enumerate(allc):
        k = c["key"]; rc = c["rc"]; cname = c["cname"]
        ps = sorted(c["places"], key=lambda p: (["red", "yellow", "green"].index(p["pri"]), CATS.index(p.get("cat")) if p.get("cat") in CATS else 9))
        cards = []
        for p in ps:
            lead, rest = lead_rest(p.get("desc", "")); crew = p.get("crew", "all"); cw = crews.get(crew) or {}
            meta = " · ".join(a for a in [p.get("cat", ""), cw.get("place_label") or cw.get("label", ""), price(p.get("local", ""))] if a)
            cards.append(f'<article class="place p-{p["pri"]}" data-pri="{p["pri"]}" data-crew="{E(crew)}" data-cat="{E(p.get("cat",""))}" data-id="{slug(k+"-"+p["name"])}">'
                         f'<header><h4>{E(p["name"])}</h4><button class="star" type="button" aria-label="Shortlist {E(p["name"])}" aria-pressed="false">☆</button></header>'
                         + ("" if fam else f'<button class="went" type="button" data-name="{E(p["name"])}" data-where="{E(cname)}" aria-pressed="false">Went here</button>') +
                         f'<p class="meta"><span class="pri">{PRI[p["pri"]]}</span> ' + (f'<span class="pick">{E(pick_label)}</span> ' if p.get("pick") else "") + f'{E(meta)}</p><p>{E(lead)}</p>'
                         + (f'<p class="hours"><b>Open</b> {E(p["hours"])}</p>' if p.get("hours") else "")
                         + (f'<details><summary>More</summary><p>{E(rest)}</p></details>' if rest else "")
                         + f'<a class="maplink" href="{gmaps(p["name"], cname, c["country"])}" target="_blank" rel="noopener">Open in Maps ↗</a></article>')
        hist = f'<p class="history">{md(rc.get("history",""))}</p>' if rc.get("history") else ""
        must = '<ul class="dots">' + "".join(f"<li>{md(m_)}</li>" for m_ in rc.get("musttry", [])) + "</ul>" if rc.get("musttry") else ""
        bring = '<ul class="dots">' + "".join(f"<li>{md(m_)}</li>" for m_ in rc.get("bring", [])) + "</ul>" if rc.get("bring") else ""
        tips = '<ul class="dots">' + "".join(f"<li>{md(m_)}</li>" for m_ in rc.get("tips", [])) + "</ul>" if rc.get("tips") else ""
        exc = ""
        if rc.get("excursions"):
            exc = '<ul class="exc">' + "".join(f'<li><strong>{E(x[1])}</strong> <span class="muted">{E(x[2])}</span><br>{E(x[3])} <span class="muted">{E(x[4])}</span></li>' for x in rc["excursions"] if len(x) >= 5) + "</ul>"
        w = weather.get(k, {})
        facts = ('<div class="cityfacts">' + (f'<div><h4>Weather</h4><p><b class="big">{w["lo"]}–{w["hi"]}°C</b><br><span class="muted">{E(c["wear"])}</span></p></div>' if w else f'<div><h4>What to wear</h4><p>{E(c["wear"])}</p></div>' if c["wear"] else "")
                 + (f'<div><h4>Sleeping at</h4><p><b>{E(c["stay"][0])}</b><br><span class="muted">{E(c["stay"][1])}</span></p></div>' if c["stay"] else "") + "</div>")
        fb = [("must", "Musts"), ("any", "All"), ("food", "Food")] + [(f_, FILTERS[f_]) for f_ in c["filters"] if f_ in FILTERS]
        if c["leg"] == MAIN: fb += [(ck, cv.get("filter") or cv["label"]) for ck, cv in crews.items() if not (fam and ck in private_crews)]
        fb += [("star", "★ Mine")] + ([] if fam else [("went", "Went")])
        fbar = "".join('<button type="button"' + (' class="on"' if a == "must" else "") + f' data-pf="{E(a)}">{E(b_)}</button>' for a, b_ in fb)
        csec.append(f'<section class="city c-{c["color"]}" id="c-{slug(c["label"])}" data-city="{ci}" data-leg="{c["leg"]}"><div class="cityhead">{img(c["photo"], "cityphoto", c["label"])}<div class="cityhead-txt"><p class="eyebrow">{E(c["nights"])}</p><h2>{E(c["label"])}</h2><p class="tagline">{E(c["tagline"])}</p></div></div>'
                    f'{facts}{fold("Brief history", hist)}{fold("Must try here", must)}{fold("What to bring home", bring)}{fold("Local tips", tips)}{fold("Excursions and day trips", exc)}'
                    '<div class="filterbar" role="group" aria-label="Filter places">' + fbar + '<span class="count mono"></span></div>'
                    f'<div class="places">{"".join(cards)}</div><p class="empty muted" hidden>Nothing here yet.</p></section>')
    citytabs = "".join(f'<button type="button" class="c-{c["color"]}" data-citytab="{i}" data-leg="{c["leg"]}">{E(c["cname"])}</button>' for i, c in enumerate(allc))

    # ---------- walks ----------
    wsec_main = []; wsec_second = []
    gdaywalk = {d["walk"]: d["date"] for d in (G.get("days", []) if G else []) if d.get("walk")}
    wl = [(w, gs[w["city"]]["label"], gs[w["city"]].get("color", "slate"), gdaywalk.get(w["id"]), SECOND) for w in (G.get("walks", []) if G else [])]
    wl += [(w, rget(w["city"], "label", (ckey.get(w["city"]) or {}).get("label", "")), rcol(w["city"]), next((d["date"] for d in days if d.get("walk") == w["id"]), None), MAIN) for w in places.get("walks", [])]
    for w, wlabel, wcol, when, wleg in wl:
        svg, dist = walk_map(w); drive = w.get("mode") == "driving"
        stops_html = "".join(
            f'<li><div><h4>{E(s["name"])}</h4><p>{E(s.get("note",""))}</p>'
            + (f'<p class="closed">Closed {", ".join(s["closed"])}{". " + E(s["if_closed"]) if s.get("if_closed") else ""}</p>' if s.get("closed") else "")
            + f'<a href="https://www.google.com/maps/dir/?api=1&travelmode={w.get("mode", "walking")}&destination={s["lat"]},{s["lon"]}" target="_blank" rel="noopener">{"Drive" if drive else "Walk"} here ↗</a></div></li>' for s in w["stops"])
        km = "" if drive else f" · about {dist:.1f} km"
        card = (f'<details class="walk c-{wcol}" id="w-{slug(w["id"])}" data-leg="{wleg}"><summary><span class="wt"><span class="eyebrow">{E(wlabel)}{" · " + DOW[when.weekday()] + " " + mday(when) if when else ""}{" · by car" if drive else ""}</span><strong>{E(w["title"])}</strong>'
                f'<span class="muted">{len(w["stops"])} stops{km}</span></span></summary><div class="walkbody"><p>{E(w.get("summary",""))}</p><p class="muted">Best time: {E(w.get("best_time",""))}</p>'
                f'<a class="btn" href="{dir_link(w)}" target="_blank" rel="noopener">Open the whole route in Google Maps ↗</a>'
                f'<div class="walkgrid"><figure>{svg}<figcaption>Sketch, north up.</figcaption></figure><ol class="stops">{stops_html}</ol></div></div></details>')
        (wsec_second if wleg == SECOND else wsec_main).append(card)
    wsec = wsec_second + wsec_main

    # ---------- going out ----------
    nbars = []; nrows = []
    for d in days:
        iso = d["date"].isoformat(); x = gd.get(iso, {}); n = x.get("night")
        if not n: continue
        col = rcol(x.get("region")); where = n.get("where", "") + (" · " + n["private"] if n.get("private") and not fam else "")
        nbars.append(f'<a class="nbar c-{col} n{n["score"]}" href="#n-{iso}" title="{E(NIGHTWORD[n["score"]])}"><i style="height:{n["score"]*20}%"></i><b>{d["date"].day}</b><span>{DOW[d["date"].weekday()]}</span></a>')
        nrows.append(f'<details class="nrow n{n["score"]} c-{col}" id="n-{iso}"><summary><span class="dnum"><i>{DOW[d["date"].weekday()]}</i><b>{d["date"].day}</b></span>'
                     f'<span class="dt"><strong>{E(n.get("label", ""))}</strong><span class="sts"><span class="st night n{n["score"]}">{NIGHTWORD[n["score"]]}</span><span class="muted small">{E(rget(x.get("region"), "label"))}</span></span></span></summary>'
                     f'<div class="daybody"><p class="route">{" <i>→</i> ".join(E(a.strip()) for a in where.split("→"))}</p><ul class="nights">{nights_html.get(iso,"")}</ul>'
                     + (f'<p class="facts mono">{E(x["notice"])}</p>' if x.get("notice") else "") + "</div></details>")
    nlegend = "".join(f'<span class="c-{rcol(c["key"])}"><i></i>{E(cshort(c))}</span>' for c in cities)
    nchart = f'<div class="nchart" role="group" aria-label="How good each night is">{"".join(nbars)}</div><p class="legend nleg">{nlegend}<span class="muted">Taller is better. Tap a night.</span></p>'
    hidden = lambda p: fam and any(p.startswith(h) for h in fg.get("hide_paragraphs") or [])
    def night_par(p):
        """A nightlife paragraph, or a Markdown table of bars (priority, name, kind, note, local price) as a list."""
        if not p.lstrip().startswith("|"): return f"<p>{md(p)}</p>"
        rows = [[x.strip() for x in l.strip().strip("|").split("|")] for l in p.split("\n") if l.strip().startswith("|") and not re.match(r"\s*\|[\s:|-]+$", l)]
        rows = [r for r in rows[1:] if len(r) >= 4 and not (demo and any(w.search(" ".join(r[:5]).lower()) for w in drops))]
        return '<ul class="exc">' + "".join(f'<li><strong>{md(r[1])}</strong> <span class="muted">{E(" · ".join(a for a in (r[2], price(r[4]) if len(r) > 4 else "") if a))}</span><br>{md(r[3])}</li>' for r in rows) + "</ul>"
    nguides = "".join(f'<details class="fold c-{rcol(c["key"])}"><summary>{E(c["label"])}: how the nights work</summary><div>' + "".join(night_par(p) for p in recs.get(c["key"], {}).get("night", []) if not hidden(p)) + "</div></details>" for c in cities)
    nightsview = f'<section id="nights" class="view"><h2>Going out</h2>{nchart}<div class="nrows">{"".join(nrows)}</div><h3>By city</h3>{nguides}</section>' if nrows else ""

    # ---------- dating (private copy only) ----------
    dating = ""
    if not fam and g.get("dating"):
        D = g["dating"]; FIT = {5: "Best", 4: "Good", 3: "Possible", 2: "Long shot", 1: "No"}
        rows = "".join(f'<li class="win f{w["fit"]}"><span class="mono">{DOW[w["date"].weekday()]} {mday(w["date"])} · {E(w["city"])} · {E(w["kind"])}</span><span class="st fit f{w["fit"]}">{FIT[w["fit"]]}</span><p>{E(w["note"])}</p></li>' for w in D.get("windows", []))
        spots = "".join(f'<li><a href="#c-{slug(ckey[p["city"]]["label"])}">{E(p["name"])}</a> <span class="muted">{E(ckey[p["city"]]["label"])}</span></li>' for p in places.get("places", []) if p.get("crew") in private_crews)
        dating = (f'<section id="me" class="view private"><h2>Date windows</h2><p class="lede">{E(D.get("intro", ""))} Only in this copy, not in the family version.</p><ul class="wins">{rows}</ul>'
                  f'<details class="fold" open><summary>Apps and approach</summary><div><ul class="dots">{"".join("<li>%s</li>" % E(a) for a in D.get("apps", []))}</ul><p class="muted">{E(D.get("none_here", ""))}</p></div></details>'
                  f'<details class="fold"><summary>Date spots in this guide</summary><div><ul class="dots">{spots}</ul></div></details></section>')

    # ---------- prep ----------
    hide_act = [h.lower() for h in fg.get("hide_actions") or []]
    acts = [a for a in sorted(trip.get("actions", []), key=lambda a: (a.get("status") == "done", a.get("by") or dt.date.max)) if not (fam and any(h in a["what"].lower() for h in hide_act))]
    todo = "".join(
        f'<li><label><input type="checkbox" id="a-{i}" data-k="a-{slug(a["what"])[:40]}" {"checked" if a.get("status")=="done" else ""}><span><b>{E(a["what"])}</b>'
        + ("" if demo else "<small>" + " · ".join(x_ for x_ in (E(", ".join(str(o_).capitalize() for o_ in (a["owner"] if isinstance(a.get("owner"), list) else [a.get("owner") or ""]))), "by " + mday(a["by"]) if a.get("by") else "") if x_) + "</small>") + "</span></label>"
        + (f'<a href="{E(a["url"])}" target="_blank" rel="noopener">Open ↗</a>' if a.get("url") else "") + "</li>" for i, a in enumerate(acts))
    if g.get("packing"):
        pack = '<div class="packgrid">' + "".join(f'<section class="packcard"{" data-leg=" + SECOND if grp.get("leg") == SECOND else ""}><h4>{E(grp["group"])}</h4><ul class="todo pack">' + "".join(f'<li><label><input type="checkbox" id="pk-{gi}-{i}" data-k="pk-{slug(grp["group"])[:16]}-{slug(it)[:28]}"><span>{E(it)}</span></label></li>' for i, it in enumerate(grp["items"])) + "</ul></section>" for gi, grp in enumerate(g["packing"]) if G or grp.get("leg") != SECOND) + "</div>"
    elif T.get("packing"):
        pack = '<ul class="todo pack">' + "".join(f'<li><label><input type="checkbox" id="p-{i}" data-k="p-{i}"><span>{E(p)}</span></label></li>' for i, p in enumerate(T["packing"])) + "</ul>"
    else:
        pack = ""
    prac = '<div class="tipgrid">' + "".join(f'<article class="tip"><h4>{E(p["topic"])}</h4><p>{E(p["text"])}</p></article>' if isinstance(p, dict) else f'<article class="tip"><p>{E(p)}</p></article>' for p in T.get("practical", [])) + "</div>" if T.get("practical") else ""
    def fcard(l, small=False):
        nxt = " <sup>+1</sup>" if l.get("arrive_date") else ""
        who = ", ".join(x.capitalize() for x in l["who"]) if isinstance(l.get("who"), list) else everyone
        return (f'<article class="pass{" sm" if small else ""}"><header><span class="mono">{wday(l["date"])}</span><b>{E(l.get("carrier",""))}</b></header>'
                f'<div class="od"><div><b>{E(l["from"])}</b><span class="mono">{E(l.get("depart",""))}</span></div><i></i><div><b>{E(l["to"])}</b><span class="mono">{E(l.get("arrive",""))}{nxt}</span></div></div>'
                + ("" if demo else f'<p class="muted small">{E(who)}{" · " + E(l["notes"]) if l.get("notes") and not small else ""}</p>') + "</article>")
    legs_all = trip.get("legs") or []
    fl = [l for l in legs_all if l.get("mode") == "flight" and not (demo and l.get("who", "all") != "all")]
    mine = lambda l: l.get("who", "all") == "all" or me in l["who"]
    flights_mine = "".join(fcard(l) for l in fl if mine(l)); flights_other = "".join(fcard(l, True) for l in fl if not mine(l))
    transfers = "".join(
        f'<li class="c-{rcol(gd.get(l["date"].isoformat(), {}).get("region"))}"><span class="lnum">{mday(l["date"])}</span><div><span class="mono muted">'
        + " · ".join(E(a) for a in (l.get("depart", ""), l.get("mode", "").capitalize(), "not confirmed" if l.get("status") == "pending" else "") if a)
        + f'</span><b>{E(l["from"])} → {E(l["to"])}</b><span class="muted">{E(l.get("carrier",""))}</span></div></li>'
        for l in legs_all if l.get("mode") != "flight")
    no_map_stays = {str(x).lower() for x in (dm.get("no_map_stays") or [])}
    def scard(s_):
        k_ = next((c["key"] for c in cities if (s_.get("short") or s_["city"]).split(" (")[0] in c["label"] or cshort(c) in s_["city"]), None)
        nts = (s_["check_out"] - s_["check_in"]).days; addr = s_.get("address", "").split(" · ")
        times = " · ".join(a for a in (f'Check-in {E(s_["in_time"])}' if s_.get("in_time") else "", f'out {E(s_["out_time"])}' if s_.get("out_time") else "") if a)
        map_where = addr[0] or s_.get("short") or s_["city"]
        show_map = not (demo and (s_.get("id") in no_map_stays or s_["name"].lower() in no_map_stays))
        return (f'<article class="stay c-{rcol(k_)}"><p class="eyebrow">{wday(s_["check_in"])} → {wday(s_["check_out"])}</p><h4>{E(s_["name"])}</h4><p class="nts"><b>{nts}</b> {"night" if nts == 1 else "nights"} · {E(s_.get("short") or s_["city"])}</p>'
                + (f'<p class="small">{E(addr[0])}{"<br>" + E(addr[1]) if len(addr) > 1 else ""}</p>' if addr[0] else "")
                + (f'<p class="small muted">{times}</p>' if times else "")
                + (f'<details><summary>Notes</summary><p class="small">{E(s_["notes"])}</p></details>' if s_.get("notes") and not demo else "")
                + (f'<a class="maplink" href="{gmaps(s_["name"], map_where, country)}" target="_blank" rel="noopener">Open in Maps ↗</a>' if show_map else "") + "</article>")
    stays = "".join(scard(s_) for s_ in stays_all if not (demo and s_.get("status") == "na"))
    # add-to-calendar links: the page owner's own legs, every stay, and the all-day events listed under `calendar:`
    ev = []
    def at(date, hm, tz_): h, m_ = map(int, hm.split(":")); return dt.datetime(date.year, date.month, date.day, h, m_, tzinfo=ZoneInfo(tz_))
    for l in legs_all:
        if not mine(l) or not l.get("depart"): continue
        s_ = at(l["date"], l["depart"], l.get("tz", tz))
        e_ = at(l.get("arrive_date", l["date"]), l["arrive"], l.get("arrive_tz", l.get("tz", tz))) if l.get("arrive") else s_ + dt.timedelta(hours=1)
        name = (l["carrier"].split(",")[0] + ": " if l.get("mode") == "flight" and l.get("carrier") else "") + f'{l["from"]} → {l["to"]}'
        ev.append((s_, name, gcal(name, s_, e_, where=str(l["from"]), details=l.get("notes", ""))))
    for s in stays_all:
        ev.append((at(s["check_in"], "15:00", tz), "Stay: " + s["name"], gcal("Stay: " + s["name"], s["check_in"], s["check_out"], where=s.get("address", "").split(" · ")[0], details=s.get("notes", ""))))
    for c_ in g.get("calendar") or []:
        details = c_.get("details") or gd.get(c_["date"].isoformat(), {}).get("together_note", "")
        ev.append((at(c_["date"], "09:00", tz), c_["title"], gcal(c_["title"], c_["date"], c_["date"] + dt.timedelta(days=1), details=details)))
    if demo: ev = []
    ev.sort(key=lambda e: e[0])
    cal_links = "".join(f'<li><span class="mono muted">{wday(e[0])}</span> <b>{E(e[1])}</b><a href="{E(e[2])}" target="_blank" rel="noopener">Add ↗</a></li>' for e in ev)
    # weather + money graphics
    def make_wxrows(entries):
        sub_wxs = [w for _, _, _, _, w in entries]
        if not sub_wxs: return ""
        tlo = min(w["lo_min"] for w in sub_wxs); thi = max(w["hi_max"] for w in sub_wxs)
        pos = lambda t: 100 * (t - tlo) / ((thi - tlo) or 1)
        return "".join(
            f'<div class="wxrow c-{E(col)}"><span class="wxn"><b>{E(name)}</b><small>{E(sub)}</small></span>'
            f'<span class="wxbar"><i class="rng" style="left:{pos(w["lo_min"]):.0f}%;width:{pos(w["hi_max"])-pos(w["lo_min"]):.0f}%"></i><i class="avg" style="left:{pos(w["lo"]):.0f}%;width:{pos(w["hi"])-pos(w["lo"]):.0f}%"></i>'
            f'<em style="left:{pos(w["lo"]):.0f}%"><span class="tmp short" data-c="{w["lo"]}">{w["lo"]}°</span></em><em class="hi" style="left:{pos(w["hi"]):.0f}%"><span class="tmp short" data-c="{w["hi"]}">{w["hi"]}°</span></em></span>'
            f'<span class="wxr">{"dry" if w["wet_pct"] <= 15 else str(round(w["wet_pct"]/10)) + " in 10 days wet"}</span><p>{E(wear)}</p></div>'
            for name, sub, col, wear, w in entries)
    nights_sub = lambda k: (rget(k, "nights").split(" · ") + [""])[1]
    wxrows = make_wxrows([(cshort(c), nights_sub(c["key"]), rcol(c["key"]), rget(c["key"], "wear"), weather[c["key"]]) for c in cities if weather.get(c["key"])])
    gwxrows = make_wxrows([(x["label"], x.get("sub", ""), x.get("color", "slate"), x.get("wear", ""), weather[x["key"]]) for x in (G.get("stops", []) if G else []) if weather.get(x["key"])])
    midtrip = start + (end - start) / 2
    season = ("early " if midtrip.day <= 10 else "mid-" if midtrip.day <= 20 else "late ") + f"{midtrip:%B}"
    wx_note = g.get("weather_note", "Average daily low and high for our dates over the last five years (Open-Meteo archive). The pale bar is the coldest night to the warmest day.")
    gwx_note = (G or {}).get("weather_note") or wx_note
    costs = g.get("costs") or {}; ccur = costs.get("currency"); rate = fxall.get(ccur); money = ""
    if rate and costs.get("items"):
        cs = E(costs.get("symbol") or sym.get(ccur, ccur + " "))
        rated = rates.get("updated") if ccur in fx else None
        rated = dt.date.fromisoformat(rated) if isinstance(rated, str) else rated if isinstance(rated, dt.date) else dt.date.today()
        money = ('<div class="money">' + "".join(f'<div><b>{cs}{it["amount"]}</b><span>${it["amount"]*rate:,.0f}</span><small>{E(it["label"])}</small></div>' for it in costs["items"])
                 + f'</div><p class="muted">{cs}1 = ${rate:.2f}, so {cs}100 is about ${100*rate:.0f}. {E(costs["rule"]) + " " if costs.get("rule") else ""}Rate from {mday(rated)}.</p>')
    cred = "".join(f'<li>{E(v["title"])}: {E(v["artist"])}, {E(v["license"])}, <a href="{E(v["page"])}" target="_blank" rel="noopener">{E(v.get("source", "Wikimedia Commons"))}</a></li>' for k_, v in credits.items() if k_ in have and k_ not in own)

    # ---------- second leg ----------
    gplan = gmapv = gbook = ""
    if G:
        gm = G.get("map") or {}
        gstops = [dict(gs[k_]) for k_ in G.get("route", [])]; gtimes = G.get("leg_labels") or []
        gspurs = [dict(name=x["name"], lat=x["lat"], lon=x["lon"], **{"from": (gs[x["from"]]["lat"], gs[x["from"]]["lon"])}) for x in G.get("spurs", [])]
        gmap = route_map(gm, gstops, gspurs, gtimes, folder) if gm else ""
        gwalks = {w["id"]: w for w in G.get("walks", [])}
        gdays = []; last = None
        for d in G.get("days", []):
            st_ = gs.get(d.get("stop")); col = st_.get("color", "slate") if st_ else "slate"; iso = d["date"].isoformat()
            if d.get("stop") != last and st_:
                last = d["stop"]; gdays.append(f'<h3 class="grp c-{col}"><span>{E(st_["label"])}</span>{wx(d["stop"])}</h3>')
            links = (f'<a class="walklink" href="#w-{slug(d["walk"])}">Today\'s walk: {E(gwalks[d["walk"]]["title"].split(": ")[-1])} →</a> ' if d.get("walk") in gwalks else "") + (f'<a class="walklink" href="#c-{slug(st_["label"])}">Places in {E(st_["label"])} →</a>' if st_ else "")
            gdays.append(f'<details class="day c-{col}" id="g-{iso}" data-date="{iso}"><summary><span class="dnum"><i>{DOW[d["date"].weekday()]}</i><b>{d["date"].day}</b></span><span class="dt"><strong>{E(d.get("title", ""))}</strong></span></summary>'
                         f'<div class="daybody"><p>{E(d.get("plan", ""))}</p>' + (f'<h4>Eat</h4><p>{E(d["eat"])}</p>' if d.get("eat") else "") + f'<p>{links}</p></div></details>')
        gcards = "".join(f'<a class="gstop c-{x.get("color", "slate")}" href="#c-{slug(x["label"])}">{img(x.get("photo"), "thumb", x["label"])}<div><h4>{E(x["label"])}</h4><p class="small muted">{E(" · ".join(a for a in (x.get("nights"), x.get("sub")) if a))}</p>{wx(x["key"])}</div></a>' for x in G.get("stops", []))
        gfl = "".join(f'<article class="pass"><header><span class="mono">{wday(l["date"])}</span><b>{E(l.get("carrier", ""))}</b></header><div class="od"><div><b>{E(l["from"])}</b><span class="mono">{E(l.get("depart", ""))}</span></div><i></i><div><b>{E(l["to"])}</b><span class="mono">{E(l.get("arrive", ""))}{" <sup>+1</sup>" if l.get("next_day") else ""}</span></div></div><p class="muted small">{E(l.get("note",""))}</p></article>' for l in G.get("flights", []))
        def gstay(x):
            nts = (x["check_out"] - x["check_in"]).days; col = (gs.get(x.get("stop")) or {}).get("color", "slate")
            return (f'<article class="stay c-{col}"><p class="eyebrow">{wday(x["check_in"])} → {wday(x["check_out"])}</p><h4>{E(x["name"])}</h4><p class="nts"><b>{nts}</b> {"night" if nts == 1 else "nights"} · {E(x.get("city", ""))}</p>'
                    + '<p class="small">' + ("<span class='st night n5'>Still to book</span>" if x.get("open") else E(x.get("address", ""))) + ("<br>" + E(x["phone"]) if x.get("phone") else "") + f'</p><p class="small muted">{E(x.get("note",""))}</p>'
                    + ("" if x.get("open") else f'<a class="maplink" href="{gmaps(x["name"], x.get("city", ""), gcountry)}" target="_blank" rel="noopener">Open in Maps ↗</a>') + "</article>")
        gst = "".join(gstay(x) for x in G.get("stays", []))
        gtodo = "".join(f'<li><label><input type="checkbox" id="g-{i}" data-k="g-{i}"><span><b>{E(a["what"])}</b><small>{"by " + mday(a["by"]) if a.get("by") else ""}</small></span></label></li>' for i, a in enumerate(G.get("todo", [])))
        leg_note = (" " + G["leg_note"]) if G.get("leg_note") else ""
        glegs = "".join(f'<li class="c-{gstops[i+1].get("color", "slate")}"><span class="lnum">{i+1}→{(i+2) if i+2 <= len(G.get("stops", [])) else 1}</span><div><b>{E(gstops[i]["label"])} → {E(gstops[i+1]["label"])}</b><span class="muted">{E(t_ + leg_note)}</span></div></li>' for i, t_ in enumerate(gtimes) if i + 1 < len(gstops))
        lede = ", ".join(a for a in (G.get("who"), G.get("dates")) if a)
        has_gwx = any(weather.get(x["key"]) for x in G.get("stops", []))
        gplan = ((f'<h2 class="withtoggle">The plan {UNITS}</h2>' if has_gwx else '<h2>The plan</h2>')
                 + f'<p class="lede">{E(lede)}{". " if lede else ""}{E(G.get("tagline", ""))}</p><div class="gstops">{gcards}</div><div class="daylist">{"".join(gdays)}</div><p class="muted small">Tap a day to open it.</p>'
                 + (f'<h3>Still to do</h3><ul class="todo">{gtodo}</ul>' if gtodo else "") + (f'<p class="muted small">{E(G["source_note"])}</p>' if G.get("source_note") else ""))
        if gmap or glegs:
            gfig = f'<figure>{gmap}<figcaption>{E(gm.get("caption", "Dotted lines are side trips. Outlines: Natural Earth."))}</figcaption></figure>' if gmap else ""
            gmapv = f'<h2>The route</h2><div class="routegrid">{gfig}<ol class="legs">{glegs}</ol></div>'
        gbook = ('<h2>Bookings</h2>' + (f'<h3>Flights</h3><div class="passes">{gfl}</div>' if gfl else "") + (f'<h3>{E(G.get("stays_title", "Where to sleep"))}</h3><div class="stays">{gst}</div>' if gst else "")
                 + (f'<h3>The car</h3><p>{E(G["car"])}</p>' if G.get("car") else "") + (f'<p class="muted small">{E(G["bookings_note"])}</p>' if G.get("bookings_note") else ""))

    # ---------- money ----------
    def settle_block(lg):
        """The final transfers from bookings.yaml `settlement_to_date`, for a trip whose money is settled."""
        B_ = load_yaml(R("bookings.yaml")) if os.path.exists(R("bookings.yaml")) else {}
        stl = B_.get("settlement_to_date") or {}
        if not stl.get("transfers"): return ""
        # check the stored transfers against every cost in the file (each list of items with payer, beneficiaries, amount_usd)
        net = {}
        for k_, v_ in B_.items():
            if k_ in ("pending", "settled_directly") or not isinstance(v_, list): continue
            for x in v_:
                if isinstance(x, dict) and isinstance(x.get("amount_usd"), (int, float)) and x.get("payer") and x.get("beneficiaries"):
                    net[x["payer"]] = net.get(x["payer"], 0) + x["amount_usd"]
                    for b_ in x["beneficiaries"]: net[b_] = net.get(b_, 0) - x["amount_usd"] / len(x["beneficiaries"])
        for t_ in stl["transfers"]: net[t_["from"]] = net.get(t_["from"], 0) + t_["usd"]; net[t_["to"]] = net.get(t_["to"], 0) - t_["usd"]
        off = {k_: round(v_, 2) for k_, v_ in net.items() if abs(v_) > 1}
        if off: print(f"  warning: settlement_to_date in bookings.yaml does not square the costs (left over: {off}). Re-run the settle-up before showing it.")
        nm = lambda i: fix(str(i).capitalize())
        copy_lines = "\n".join(f'{nm(t_["from"])} -> {nm(t_["to"])}: ${t_["usd"]:,.2f}' for t_ in stl["transfers"])
        return (f'<div class="withtoggle"><h3>{E(lg.get("settle_title", "Final settle-up"))}</h3><button type="button" class="copybtn" data-copy="{E(copy_lines)}">Copy settle-up</button></div>'
                + (f'<p class="lede">{E(lg["settle_note"])}</p>' if lg.get("settle_note") else "")
                + '<div class="owes">' + "".join(f'<p><b>{E(nm(t_["from"]))}</b> pays <b>{E(nm(t_["to"]))}</b> <span class="mono">${t_["usd"]:,.2f}</span></p>' for t_ in stl["transfers"]) + "</div>"
                + (f'<p class="muted small">Everything the group spent: ${stl["total_incurred_usd"]:,.2f}. Worked out from the trip\'s money file, each cost split between the people it was for.</p>' if stl.get("total_incurred_usd") else ""))
    def spend_ui(ppl, sandbox=False, seed=None, default_date=""):
        payer = me_name if me_name in ppl else ppl[0]
        curs = list(fxall) + (["USD"] if "USD" not in fxall else [])
        attrs = f'data-people="{E(json.dumps(ppl))}"'
        if sandbox:
            attrs += f' data-sandbox="1" data-seed="{E(json.dumps(seed or []))}"'
            if default_date: attrs += f' data-default-date="{E(default_date)}"'
        reset_btn = ' <button type="button" class="copybtn" id="sp-reset">Reset sample</button>' if sandbox else ""
        return ('<div class="withtoggle"><h3>Who owes who</h3><div class="btngrp"><button type="button" class="copybtn" id="sp-copy">Copy settle-up</button>' + reset_btn + '</div></div>'
                '<div class="owes" id="sp-owes"></div><div class="bal" id="sp-bal"></div><p class="muted small"><span id="sp-status"></span></p>'
                '<h3>Add a cost</h3>'
                f'<form class="spendform" id="spendform" {attrs}><input id="sp-what" type="text" placeholder="What was it" aria-label="What was it" required>'
                '<input id="sp-amt" type="number" inputmode="decimal" step="any" placeholder="Amount" aria-label="Amount" required>'
                '<select id="sp-cur" aria-label="Currency">' + "".join(f"<option>{E(c_)}</option>" for c_ in curs) + '</select>'
                '<input id="sp-date" type="date" aria-label="Date">'
                '<fieldset class="split one"><legend>Paid by</legend>' + "".join(f'<label><input type="radio" name="sp-who" value="{E(n_)}"{" checked" if n_ == payer else ""}><span>{E(n_)}</span></label>' for n_ in ppl) + '</fieldset>'
                '<fieldset class="split"><legend>Split between</legend>' + "".join(f'<label><input type="checkbox" name="sp-split" value="{E(n_)}" checked><span>{E(n_)}</span></label>' for n_ in ppl) + '</fieldset>'
                '<button class="btn" type="submit">Add</button></form>'
                '<h3>Everything paid so far</h3><ul class="ledger" id="sp-list"></ul><p id="sp-total" class="muted"></p><details class="fold"><summary>Copy the list</summary><div><textarea id="sp-text" readonly rows="6" aria-label="Cost list"></textarea></div></details>')
    ledger = spend = wentbox = ""
    ppl_all = [fix(str(t_["id"]).capitalize()) for t_ in travelers]
    if not fam:
        ppl = ppl_all; npl = len(ppl)
        if os.path.exists(R("bookings.yaml")):
            B = load_yaml(R("bookings.yaml"))
            usd = lambda x: x.get("amount_usd") or 0
            paid = [x for x in (B.get("bookings") or []) + (B.get("in_trip_expenses") or []) if x.get("payer") == me]
            pend = B.get("pending") or []; lg = g.get("ledger") or {}
            row = lambda x, tag="": f'<li><div><b>{E(x["item"].split(":")[0].split(" (")[0])}</b><small>{E(tag)}</small></div><span class="mono">${usd(x):,.0f}</span></li>'
            STAT = {"booked_paid": "paid", "committed_unpaid": "booked, pay on arrival"}
            ptot = sum(usd(x) for x in pend)
            ledger = ("<h3>What you paid</h3>" if lg.get("closed") else "<h3>Booked before the trip</h3><h4>Paid by you</h4>") + f'<ul class="ledger">{"".join(row(x, STAT.get(x.get("status"), "")) for x in paid)}<li class="tot"><div><b>Total</b></div><span class="mono">${sum(usd(x) for x in paid):,.0f}</span></li></ul>'
            if pend and not lg.get("closed"):
                ledger += (f'<h4>{E(lg.get("pending_title", "Not split yet"))}</h4><ul class="ledger">{"".join(row(x, STAT.get(x.get("status"), "")) for x in pend)}<li class="tot"><div><b>Total</b></div><span class="mono">${ptot:,.0f}</span></li></ul>'
                           f'<p class="famnote">No split has been agreed, so you owe nothing yet. For scale: split evenly by {npl} it would be <b>${ptot/max(npl, 1):,.0f} each</b>.{" " + E(lg["pending_note"]) if lg.get("pending_note") else ""}</p>')
            ledger = settle_block(lg) + ledger
        if ppl and not (g.get("ledger") or {}).get("closed"):
            spend = spend_ui(ppl)
        wentbox = (f'<details class="fold wentbox"><summary>{E(g.get("went_label", "Where you went"))}</summary><div><p class="muted small">Tap “Went here” on a place and it lands in this list.</p><ul class="ledger" id="went-list"></ul><p id="went-none" class="muted">Nothing yet.</p>'
                   '<textarea id="went-text" readonly rows="5" aria-label="Places you went"></textarea></div></details>')
    moneyview = f'<section id="money" class="view"><h2>Money</h2>{spend}{ledger}</section>' if spend or ledger else ""
    if demo and (dm.get("settle") or dm.get("sample_expenses")):
        intro_p = "".join(f"<p>{md(p_)}</p>" for p_ in ([dm["settle"]] if isinstance(dm.get("settle"), str) else (dm.get("settle") or [])))
        sandbox_html = ""
        if dm.get("sample_expenses") and ppl_all:
            seed = []
            for idx, sx in enumerate(dm["sample_expenses"]):
                seed.append({
                    "id": f"s{idx+1}",
                    "what": sx["what"],
                    "amt": sx["amt"],
                    "cur": sx.get("cur", "USD"),
                    "who": fix(str(sx["who"]).capitalize()),
                    "split": [fix(str(sp_).capitalize()) for sp_ in (sx.get("split") or ppl_all)],
                    "date": str(sx.get("date") or end.isoformat())[:10],
                    "at": idx + 1,
                })
            sandbox_html = spend_ui(ppl_all, sandbox=True, seed=seed, default_date=end.isoformat())
        real_stl = settle_block(g.get("ledger") or {}) if dm.get("show_settle") else ""
        if real_stl and sandbox_html:
            sandbox_html = '<hr class="sep">' + sandbox_html
        moneyview = f'<section id="money" class="view"><h2>Money</h2>{intro_p}{real_stl}{sandbox_html}</section>'

    # ---------- documents ----------
    # Each entry: title, and any of file (image or PDF, path inside the trip folder), kind, holder, note, share, group_note.
    # A document is private unless it says `share: group`. A private one appears in the group copy only as its group_note, never its file or note.
    docdir = os.path.join(outdir, "docs"); dcards = []
    if os.path.isdir(docdir): shutil.rmtree(docdir)
    for x in ([] if demo else g.get("documents") or []):
        shared = x.get("share") in ("group", "family", "all"); full = shared or not fam
        if not full and not x.get("group_note"): continue
        media = ""
        if full and x.get("file"):
            if not os.path.exists(R(x["file"])): raise SystemExit(f'{folder}/guide.yaml documents: no file {x["file"]}')
            src = doc_image(R(x["file"])); stem, ext = os.path.splitext(os.path.basename(src)); name = slug(stem) + ext.lower()
            os.makedirs(docdir, exist_ok=True); shutil.copy2(src, os.path.join(docdir, name))
            media = (f'<button type="button" class="docimg" aria-label="Enlarge {E(x["title"])}"><img src="docs/{E(name)}" alt="{E(x["title"])}" loading="lazy"></button><p class="muted small">Tap it to fill the screen, tap again to zoom in on a code.</p>'
                     if ext.lower() in IMG_EXT else f'<a class="btn" href="docs/{E(name)}" target="_blank" rel="noopener">Open the file ↗</a>')
        meta = " · ".join(a for a in (x.get("kind", ""), "Held by " + str(x["holder"]) if x.get("holder") else "", "Only in this copy" if not shared and not fam else "") if a)
        note = x.get("note", "") if full else x["group_note"]
        dcards.append(f'<article class="doc"><h4>{E(x["title"])}</h4>' + (f'<p class="meta mono muted">{E(meta)}</p>' if meta else "") + media + (f"<p>{md(note)}</p>" if note else "") + "</article>")
    docsview = (f'<section id="docs" class="view"><h2>Docs</h2><p class="lede">{E(g.get("documents_note", "Passes, tickets and papers for the trip, so nobody has to dig through email at a gate."))}</p><div class="docs">{"".join(dcards)}</div></section>') if dcards else ""

    # ---------- page ----------
    L = lambda leg, inner: f'<div data-leg="{leg}">{inner}</div>' if G else (inner if leg == MAIN else "")
    walks_block = lambda items, has_map: (f'{"<h3>Self-guided walks</h3>" if has_map else "<h2>Walks</h2>"}<p class="lede">Self-guided routes. Open one for the route sketch and the story at each stop.</p>{"".join(items)}' if items else "")
    map_full_main = mapmain + walks_block(wsec_main, bool(mapmain))
    map_full_second = gmapv + walks_block(wsec_second, bool(gmapv))
    has_map_tab = bool(map_full_main or map_full_second)
    map_tab_label = "Map" if (mapmain or gmapv) else "Walks"
    tabs = ([("plan", "Plan", "")] + ([("map", map_tab_label, "")] if has_map_tab else []) + [("places", "Places", "")] + ([("nights", "Going out", MAIN)] if nightsview else [])
            + ([("me", "Dates", MAIN)] if dating else []) + [("bookings", "Bookings", "")] + ([("docs", "Docs", "")] if docsview else []) + ([("money", "Money", "")] if moneyview else []) + [("prep", "Prep", "")])
    legsw = ('<div class="legsw" id="legsw" role="group" aria-label="Which part of the trip">'
             f'<button type="button" data-legbtn="{SECOND}"><b>{E(sl.get("label") or G.get("title", "Before"))}</b><small>{E(sl.get("sub", ""))}</small></button>'
             f'<button type="button" data-legbtn="{MAIN}"><b>{E(ml.get("label") or country or "Main trip")}</b><small>{E(ml.get("sub", ""))}</small></button></div>') if G else ""
    sugg = (f'<div class="sugg" id="sugg" data-owner="{E(me_name)}" hidden><h3>Suggest something</h3><ul class="ledger" id="sugg-list"></ul><form id="sugg-form" class="suggform"><input id="sugg-text" maxlength="500" autocomplete="off" aria-label="Your suggestion" placeholder="A place, a tip or a Google Maps link"><button class="btn" type="submit">Suggest</button></form>'
            f'<p class="muted small" id="sugg-note">Everyone with this page sees the list. Nothing is added to the plan without a yes from {E(me_name) or "the trip owner"}.</p></div>')
    css = read(os.path.join(HERE, "field_guide.css")); js = read(os.path.join(HERE, "field_guide.js"))
    title = g.get("title") or T.get("name") or os.path.basename(folder)
    h1 = fg.get("title", title) if fam else title
    page_title = fg.get("page_title", h1) if fam else title + " Field Guide"
    span = mday(start) + "–" + (str(end.day) if (start.year, start.month) == (end.year, end.month) else mday(end))
    hero_line = (fg.get("hero_line") if fam else None) or g.get("hero_line") or " · ".join(a for a in (span, ", ".join(rget(c["key"], "label", cshort(c)) for c in cities)) if a)
    prefix = (g.get("storage_prefix") or slug(os.path.basename(os.path.abspath(folder))) + "-") + ("demo-" if demo else "")
    people = g.get("people") or {}
    def who_card(t_):
        nm = t_.get("name") or str(t_["id"]).capitalize(); sh = t_.get("short")
        full = f'{nm} “{sh}”' if sh and sh != nm else nm
        a_, d_ = (t_.get("arrive") or {}), (t_.get("depart") or {})
        span_ = " → ".join(mday(x["date"]) for x in (a_, d_) if x.get("date"))
        how = "" if fam else " · ".join(E(x["how"]) for x in (a_, d_) if x.get("how"))
        return (f'<li><b>{E(full)}</b> <span class="mono muted small">{E(span_)}</span>' + (f"<br>{md(people[t_['id']])}" if people.get(t_["id"]) else "")
                + (f'<br><small class="muted">{how}</small>' if how else "") + "</li>")
    past = end < dt.date.today()
    who_heading = g.get("people_title") or ("Who went" if past else "Who is coming")
    whoview = (f'<details class="fold whofold"><summary>{E(who_heading)} ({len(travelers)})</summary><div><ul class="dots">{"".join(who_card(t_) for t_ in travelers)}</ul></div></details>'
               if people and len(travelers) > 1 else "")
    has_wx = any(weather.get(c["key"]) for c in cities)
    planmain = ((f'<h2 class="withtoggle">The plan {UNITS}</h2>' if has_wx else '<h2>The plan</h2>') + f'\n{whoview}{cal}\n'
                + '<p class="legend">' + (f'<span><i class="mk fam"></i>{E(word)} time</span>' if any(x_.get("together") in ("all", "am", "pm") for x_ in gd.values()) else "")
                + (f'<span><i class="mk fam tbd"></i>{E(word)}, times not known yet</span>' if any("TBD" in x_.get("together_note", "") for x_ in gd.values()) else "")
                + ('<span><i class="mk night"></i>Good night out</span>' if any((x_.get("night") or {}).get("score", 0) >= 4 for x_ in gd.values()) else "") + '</p>\n'
                f'<div class="daylist">{"".join(dayhtml)}</div>\n<p class="muted small">Tap a day to open it.</p>')
    bookmain = ('<h2>Bookings</h2>\n'
                + (f'<h3>{"Flights" if demo else "Your flights"}</h3><div class="passes">{flights_mine}</div>\n' if flights_mine else "")
                + (f'<details class="fold"><summary>Everyone else\'s flights</summary><div class="passes">{flights_other}</div></details>\n' if flights_other else "")
                + (f'<h3>Where we sleep</h3><div class="stays">{stays}</div>\n' if stays else "")
                + (f'<h3>Getting between places</h3><ol class="legs">{transfers}</ol>\n' if transfers else "")
                + (f'<h3>Add to your calendar</h3><p class="lede">Each link opens Google Calendar with the event filled in.</p><ul class="callinks">{cal_links}</ul>\n' if cal_links else "")
                + ("" if demo else '<p class="muted small">Confirmation numbers and the money ledger are in the trip workbook, not on this page.</p>'))
    todo_heading = "Pre-trip checklist" if (demo or past) else "To do before we fly"
    wx_main_block = f'<h3 class="withtoggle">Weather, {season} {UNITS}</h3><div class="wxchart">{wxrows}</div><p class="muted small">{E(wx_note)}</p>\n' if wxrows else ""
    wx_sec_block = f'<h3 class="withtoggle">Weather, {E((G or {}).get("dates") or season)} {UNITS}</h3><div class="wxchart">{gwxrows}</div><p class="muted small">{E(gwx_note)}</p>\n' if gwxrows else ""
    wx_prep = (L(SECOND, wx_sec_block) + L(MAIN, wx_main_block)) if (G and gwxrows) else wx_main_block
    prep = ('<section id="prep" class="view"><h2>Prep</h2>\n'
            + (f'<h3>{todo_heading}</h3><ul class="todo">{todo}</ul>\n' if todo else "")
            + wx_prep
            + (f'<h3>Good to know</h3>{prac}\n' if prac else "")
            + (f'<h3>What things cost</h3>{money}\n' if money else "")
            + (f'<h3>Packing list</h3><p class="lede">Tick things off as they go in the bag. It remembers on this phone.</p>{pack}\n' if pack else "")
            + '</section>')
    foot_links = "".join(f'<p><a href="{E(l["url"])}" target="_blank" rel="noopener">{E(l["label"])}</a></p>\n' for l in ((dm.get("footer_links") if demo else g.get("footer_links")) or []))
    if demo: sugg = ""
    banner = f'<p class="demonote">{md(dm["note"])}</p>' if dm.get("note") else ""
    page = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{E(page_title)}</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Bricolage+Grotesque:opsz,wght@12..96,500;12..96,700;12..96,800&family=Instrument+Sans:wght@400;500;600&family=DM+Mono:wght@400;500&display=swap" rel="stylesheet">
<style>{css}</style><script>document.documentElement.classList.add('js')</script></head>
<body data-start="{start.isoformat()}" data-end="{end.isoformat()}" data-days="{ndays}" data-fx="{E(json.dumps(fxall))}" data-leg="{MAIN}" data-ls="{E(prefix)}" data-dest="{E(g.get("destination", country))}">
<header class="hero">{img(g.get("hero"), "heroimg", g.get("hero_alt", title))}<div class="hero-txt"><h1>{E(h1)}</h1><p class="dek">{E(hero_line)} <span class="countdown" id="countdown"></span></p></div></header>
<nav class="tabs" aria-label="Sections">{"".join(f'<a href="#{a}" data-view="{a}"{" data-leg=" + q if q else ""}>{b}</a>' for a, b, q in tabs)}</nav>
<main>
{banner}{legsw}
<section id="plan" class="view">{L(SECOND, gplan)}{L(MAIN, planmain)}</section>
{f'<section id="map" class="view">{L(SECOND, map_full_second)}{L(MAIN, map_full_main)}</section>' if has_map_tab else ""}
<section id="places" class="view"><h2>Places</h2><div class="citytabs" role="group" aria-label="City">{citytabs}</div>{"".join(csec)}{wentbox}{sugg}</section>
{nightsview}
{dating}
{moneyview}
{docsview}
{prep}
<section id="bookings" class="view">{L(SECOND, gbook)}{L(MAIN, bookmain)}</section>
</main>
<footer class="foot"><p>Built from the trip files on {mday(dt.date.today())}, {dt.date.today().year}. Opening hours come from web listings: check Google Maps on the day.</p>
{foot_links}<details><summary>Photo credits</summary><ul>{cred}</ul></details></footer>
<script>{js}</script></body></html>"""
    def wrap(seg):
        seg = re.sub(r"(\d+)[–-](\d+)°C", r'<span class="tmp" data-lo="\1" data-c="\2">\1–\2°C</span>', seg)
        return re.sub(r"(?<![\d–-])(\d+)°C", r'<span class="tmp" data-c="\1">\1°C</span>', seg)
    h0, st, rest = page.partition("<body"); body, sc, tailjs = rest.rpartition("<script>")
    body = "".join(part if part.startswith("<") else wrap(part) for part in re.split(r"(<[^>]+>)", body))
    page = h0 + st + body + sc + tailjs
    if demo:
        seen = re.sub(r"<script>.*?</script>|<style>.*?</style>", " ", page, flags=re.S).lower()
        conf = [str(b_["confirmation"]) for b_ in (load_yaml(R("bookings.yaml")).get("bookings") or []) if b_.get("confirmation")]
        bad = sorted({w for w in [str(a) for a in (dm.get("replace") or {})] + [str(x) for x in dm.get("never") or []] + conf if wordrx(w).search(seen)})
        if bad: raise SystemExit(f"{folder}: the demo copy still shows {', '.join(bad)}. Add a `demo: replace` or `drop` line in guide.yaml, then build again. Nothing was written.")
    if single:   # one self-contained file: every photo and document picture goes into the page as a data URI
        MIME = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "webp": "image/webp", "gif": "image/gif"}
        def inline(m):
            f_ = os.path.join(outdir, *html.unescape(m.group(1)).split("/"))
            if not os.path.isfile(f_): return m.group(0)
            with open(f_, "rb") as fh: data = base64.b64encode(fh.read()).decode("ascii")
            return f'src="data:{MIME[m.group(2).lower()]};base64,{data}"'
        page = re.sub(r'src="((?:img|docs)/[^"]+\.(jpe?g|png|webp|gif))"', inline, page, flags=re.I)
    out = os.path.join(outdir, "index.html")
    with open(out, "w", encoding="utf-8", newline="\n") as fh: fh.write(page)
    print(f"Wrote {out} ({len(page)//1024} KB), audience={audience}, photos={len(have)}")
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description="Build the phone-first Field Guide page for a trip folder.")
    ap.add_argument("folder", help="trip folder (holds trip.yaml, places.yaml and guide.yaml)")
    ap.add_argument("--audience", choices=["private", "family", "group", "demo"], default="private", help="private (default); family/group: no money, no private items; demo: a public sample with people renamed and bookings detail left out")
    ap.add_argument("--single-file", action="store_true", help="put the photos inside index.html (data URIs), for places that take one file only, such as a Claude artifact")
    a = ap.parse_args()
    build(a.folder, "family" if a.audience == "group" else a.audience, single=a.single_file)
