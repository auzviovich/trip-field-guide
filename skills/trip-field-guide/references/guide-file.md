# `guide.yaml`, the second-leg file and `weather.json`

`guide.yaml` sits in the trip folder and holds what only the Field Guide needs. Facts that other documents use stay in `trip.yaml`, `places.yaml` and `Recommendations.md`. Every key is optional; a missing key drops its part of the page.

The example is a made-up week in Lisbon and Porto.

## guide.yaml

```yaml
title: "Portugal 2027"            # the page heading. Default: trip.name
hero: lisbon                      # photo name: field-guide/img/lisbon.jpg
hero_alt: "Lisbon rooftops"       # alt text for that photo
hero_line: "May 1–8 · Lisbon, Porto"   # line under the heading. Default: the trip dates and the region labels
country: Portugal                 # added to Google Maps searches; also the countdown ("12 days to Portugal")
destination: Portugal             # countdown wording only, when it should differ from country
storage_prefix: pt27-             # browser-storage key prefix. Default: the folder name. Changing it resets ticks and stars
me: ana                           # traveler id of the page owner ("Your flights", "Paid by you"). Default: the first traveler
group_word: Group                 # together-time badges: "Group day", "Group AM". Default: Group
pick_label: "Top pick"            # badge on places with `pick: true` in places.yaml
went_label: "Where you went"      # heading of the private "Went here" list

regions:                          # one per places.yaml city key, plus any others the days use
  travel:      {label: "In the air", color: slate}
  "PT Lisbon": {label: Lisbon, color: gold, photo: lisbon, nights: "4 nights · May 1–5", wear: "Light layers. Shoes for steep cobbles.", tagline: "Seven hills, one tram and a custard tart at the end."}
  "PT Porto":  {label: Porto, color: blue, photo: porto, nights: "3 nights · May 5–8", wear: "A jacket: the river is breezy.", tagline: "Port cellars on one bank, tiled churches on the other."}
  # color: gold | teal | rust | blue | slate.  nights: the part after " · " also labels the weather chart

days:                             # one per trip.yaml day, keyed by date
  2027-05-01: {short: "Land · Alfama", region: "PT Lisbon", sunset: "20:27", moon: 0.3, together: eve, together_note: "Dinner together at 20:00."}
  2027-05-02: {short: "Belém", region: "PT Lisbon", sunset: "20:28", moon: 0.4, together: all, notice: "Museums closed (Monday)",
               night: {score: 4, label: "Bairro Alto night", where: "Wine bar → fado house", private: "late drink for two"}}
  # short: calendar cell text.  region: a key of `regions` (colour and section heading).
  # together: all | am | pm | eve | flex | none (badge).  together_note: shown on the day; containing "TBD" marks the day "times needed".
  # notice: one line about what is open or closed; shown on the day and on the night row.  note: shown on the day only.
  # sunset, moon (0–1 lit): shown as facts.
  # night.score: 1 (nothing open) to 5 (best night).  night.where: the route, "→" between stops.  night.private: added in the private copy only.

crews:                            # sub-groups. A place's `crew:` in places.yaml, and night lines that start with the label
  kids:  {label: "With the kids"}
  adults: {label: "Adults only", place_label: "Grown-up spot", filter: "Adults", private: true}
  # label: shown before night lines ("Adults only: …").  place_label: shown on places.  filter: the filter button.
  # private: true keeps the crew's places and lines out of the group copy.
  # Keys must not be: must, any, food, bars, sights, star, went.
filters: [sights, bars]           # extra place filters: sights (History & Culture), bars (Nightlife & Bars). Default: both
strip:                            # text removed from trip.yaml before it is shown
  day_title: ["Lisbon · "]        # prefixes dropped from day titles (the section heading already says the city)
  plan: ["GROUP: "]               # text dropped from plan lines

map:                              # the route map. Leave out for no map
  geo: iberia                     # outline file: <trip>/geo/iberia.json or the skill's scripts/geo/
  box: {west: -10.2, east: -6.0, north: 42.3, south: 36.8}   # area shown, in degrees
  mid: 39.5                       # latitude used for the projection. Default: the middle of the box
  aria: "Map of the route from Lisbon to Porto"
  caption: "Dotted lines are day trips. Outlines: Natural Earth."
  stops:                          # in travel order; numbered 1, 2, 3
    - {label: Lisbon, sub: "4 nights", lat: 38.722, lon: -9.139, color: gold, dx: 16, dy: -6}
    - {label: Porto, sub: "3 nights", lat: 41.150, lon: -8.611, color: blue, dx: -16, dy: 0, anchor: end}
    # dx, dy: label offset in pixels.  anchor: start | end (which side of the dot the label sits)
  leg_times: ["3 h by train"]     # one per line between stops; "" for none
  bends: [0.16]                   # optional curve of each line, as a share of its length; sign picks the side
  closed: false                   # true when the last stop repeats the first (a loop)
  spurs:                          # dotted side trips
    - {name: Sintra, lat: 38.80, lon: -9.38, from: [38.722, -9.139]}
  towns:                          # small grey reference dots
    - {name: Coimbra, lat: 40.21, lon: -8.43}
  labels:                         # kind: sea | sea-small | area
    - {text: Atlantic, lat: 39.6, lon: -9.9, kind: sea}
    - {text: SPAIN, lat: 40.0, lon: -6.4, kind: area}
route_legs:                       # the list beside the map
  - {n: "1→2", color: blue, when: "Wed May 5", title: "Lisbon → Porto", note: "3 h by train from Santa Apolónia."}

costs:                            # "What things cost" tiles. Needs a rate for the currency (rates.yaml or fx_extra)
  currency: EUR
  symbol: "€"                     # optional; common currencies are built in
  items:
    - {amount: 4, label: "a coffee and a pastry"}
    - {amount: 25, label: "dinner, mid-range"}
  rule: "Quick rule: add a tenth."
fx_extra: {GBP: 1.27}             # more rates for the cost form and prices, USD per 1 unit
symbols: {MAD: "DH"}              # currency symbols the script does not know; used to convert place prices
weather_note: "Average low and high for these dates over the last five years (Open-Meteo archive)."

packing:                          # grouped tiles with tick boxes. Without it, trip.packing is shown as one list
  - group: "Documents"
    items: ["Passport", "Two cards, kept apart"]
  - group: "Extras for the first part"
    leg: second                   # shown only on the second leg
    items: ["Rain shell"]

ledger:                           # Money tab (private copy): the bookings.yaml `pending` list
  pending_title: "Booked by one of us, not split yet"
  pending_note: "The car figure leaves out fuel."
calendar:                         # extra all-day "Add to your calendar" links
  - {date: 2027-05-03, title: "Port tasting", details: "Bring ID."}   # details default to that day's together_note
footer_links:
  - {label: "The rental house rules", url: "https://example.com/house"}

family:                           # the group copy (--audience family)
  title: "Portugal 2027"          # heading. Default: title
  page_title: "Portugal 2027"     # browser-tab title. Default: the heading
  hero_line: "May 1–8 · Lisbon, then Porto"
  hide_paragraphs: ["**Late bars"]   # Recommendations.md nightlife paragraphs that start with this text
  hide_actions: ["surprise"]         # trip.yaml actions whose text contains this (any case)

main_leg: {label: Portugal, sub: "May 1–8 · all four"}        # the two buttons of the leg switch
second_leg: {file: madrid.yaml, label: Madrid, sub: "Apr 27–May 1 · two of us"}   # file: in the trip folder

dating:                           # optional private section and tab ("Dates"); never in the group copy
  intro: "Three free evenings."
  windows:
    - {date: 2027-05-02, city: Lisbon, kind: night, fit: 4, note: "After dinner."}   # fit: 1 (no) to 5 (best)
  apps: ["Set the location a few days ahead."]
  none_here: "Porto: group nights."
```

The private section also lists every place whose crew is `private`.

### Documents (the Docs tab)

```yaml
documents_note: "Passes and tickets for the trip."   # optional line under the heading
documents:
  - title: "Museum pass"
    file: documents/museum-pass.pdf   # an image or a PDF, path inside the trip folder. Optional: a card can be a note alone
    kind: "City museums"              # optional small line
    holder: Ana                       # optional: who carries it
    note: "Good for three days from the first scan."
    share: group                      # optional. Without it the document is private: private copy only
    group_note: "Ana holds the pass."  # optional: what the group copy shows for a private document, in place of the file and note
```

- An image is shown on the card. Tapping it fills the screen, and a second tap zooms in, which is enough for a gate scanner to read a code.
- A PDF is turned into a picture of its first page, with the white margins cut off, when PyMuPDF is installed (`uv run --with pymupdf scripts/field_guide.py ...`). The picture is saved beside the PDF and reused. Without PyMuPDF the page links the PDF instead.
- The script copies each shown file to `docs/` beside `index.html`; publish that folder with the page. It is rebuilt on every run, so the group copy never keeps a file that is no longer shared.
- No `documents` key, or none visible to that audience: no Docs tab.

### Who is coming

```yaml
people:                    # one line per traveller, by trip.yaml traveler id. Without it: no list
  ana: "Booked the flats and the boat."
  ben: "Joins on day three."
```

A fold at the top of the Plan tab lists each traveller with the dates from `trip.yaml` (`arrive.date`, `depart.date`) and this line. The private copy adds the `how` text of each arrival and departure.

### Days, regions and money: more keys

- `trip.yaml` day `booked:` items (`time`, `what`, `notes`) show under "Booked" in that day. The notes are private-copy only.
- `regions.<key>.stay`: the `trip.yaml` stay id to show as "Sleeping at" for that city, when the city name does not match the stay's (a day trip, or a hotel in the next town).
- `trip.yaml` `trip.fx` (USD per unit, for example `EUR: 1.14`) is used when the trip has no `rates.yaml`, so the money form can take that currency.
- `ledger.closed: true` for a trip whose money is settled: the add-a-cost form goes away and the Money tab shows the final transfers from `bookings.yaml` `settlement_to_date` (`transfers: [{from, to, usd}]`, `total_incurred_usd`), under `ledger.settle_title` and `ledger.settle_note`. The build checks those transfers against every cost in `bookings.yaml` that has `payer`, `beneficiaries` and `amount_usd`, and prints a warning when they do not square to within a dollar.

### The demo copy (`--audience demo`)

```yaml
demo:
  title: "Portugal"                    # heading, tab title and hero line, as under family:
  page_title: "Portugal: a sample Field Guide"
  hero_line: "Eight days · Lisbon and Porto"
  note: "**Sample page.** A real trip, with bookings detail left out. [Get the skill](https://example.com)."   # a box at the top of every tab; supports **bold** and [links](https://...)
  replace:                             # text rewritten everywhere, longest first. Rename people here if the traveler wants
    "Ana Real": Ana
  drop: ["points", "standby"]          # a plan, eat, night, notes, tip, packing or to-do line holding one of these is left out
  never: ["standby", "Surname"]        # the build stops if any of these is still on the page
  settle: ["During the trip this tab kept who paid for what."]   # paragraphs for the Money tab
  show_settle: true                    # also show the final transfers (only for a settled trip, with the traveler's yes)
  sample_expenses:                     # optional: turns on an interactive browser-only splitter sandbox on the demo Money tab
    - {what: "Dinner", amt: 80, cur: EUR, who: ana, split: [ana, ben], date: "2027-05-01"}
  no_map_stays: ["generic-stay-id"]    # optional: stay ids or names whose generic placeholder should omit "Open in Maps"
  footer_links: []                     # optional: public links shown in the demo footer
  own_photos: false                    # true: use the travellers' own photos too (see Photos)
```

Without `settle` or `sample_expenses`, the demo has no Money tab.

## The second-leg file

A second part of the trip (before or after the main one, often for some of the group) lives in its own file, named by `second_leg.file`. It carries its own cities, places and walks, so the page shows it in the same layout behind a leg switch.

```yaml
title: "Madrid first"
who: "Two of us"                  # with dates and tagline: the line under "The plan"
dates: "Apr 27–May 1"
tagline: "Four days of museums and late dinners before Portugal."
country: Spain                    # for Google Maps searches
filters: [sights]                 # extra place filters on this leg. Default: sights and bars
leg_note: "by train"              # added after each time in the list under the map
stays_title: "Where they sleep"   # default: "Where to sleep"
source_note: "From the plan of March 3. Hours not re-checked."   # small print under the plan
bookings_note: "Confirmation numbers are kept by whoever booked."  # small print under the bookings
car: "Small automatic, picked up at the station on Apr 29."        # optional paragraph

stops:                            # this leg's cities; also the map stops
  - {key: "ES Madrid", label: Madrid, color: rust, lat: 40.416, lon: -3.703, nights: "3 nights", sub: "Apr 27–30", photo: madrid, dx: 16, dy: -6, wear: "Warm days, cool nights."}
  - {key: "ES Toledo", label: Toledo, color: gold, lat: 39.862, lon: -4.027, nights: "1 night", sub: "Apr 30", dx: -16, dy: 4, anchor: end}
route: ["ES Madrid", "ES Toledo", "ES Madrid"]   # travel order, by stop key
leg_labels: ["35 min", "35 min"]                 # one per line of the route
spurs:
  - {name: Segovia, lat: 40.948, lon: -4.118, from: "ES Madrid"}   # from: a stop key
map:                              # same keys as guide.yaml `map`, without stops, spurs and leg_times
  geo: iberia
  box: {west: -6.0, east: -2.0, north: 41.5, south: 39.0}
  closed: true

flights:
  - {date: 2027-04-27, carrier: "XX 100", from: JFK, to: MAD, depart: "19:00", arrive: "08:30", next_day: true, note: "Overnight."}
stays:
  - {name: "Hotel Example", city: Madrid, stop: "ES Madrid", check_in: 2027-04-27, check_out: 2027-04-30, address: "Calle Example 1", phone: "+34 000 000 000", note: "Near the museums."}
  - {name: "Toledo night", city: Toledo, stop: "ES Toledo", check_in: 2027-04-30, check_out: 2027-05-01, open: true}   # open: not booked yet
days:
  - {date: 2027-04-28, stop: "ES Madrid", title: "The big museum", plan: "Morning in the galleries, a long lunch after.", eat: "Tapas near the market.", walk: madrid-centre}
todo:
  - {what: "Reserve museum entry", by: 2027-04-20}
guides:                           # per stop key: what Recommendations.md gives the main leg
  "ES Madrid":
    tagline: "Dinner at ten and nobody in a hurry."
    history: "A short paragraph."
    musttry: ["**Churros** with thick chocolate."]
    bring: ["**Saffron** from La Mancha, in a tin."]   # the "What to bring home" fold
    tips: ["Museums are free in the last two hours."]
places:                           # same shape as places.yaml places; `city` is a stop key
  - {city: "ES Madrid", name: "Example Museum", cat: "History & Culture", pri: red, local: "€15", desc: "Why it is worth it."}
walks: []                         # same shape as places.yaml walks
```

No confirmation numbers and no prices paid go in this file: it is shown in the group copy.

## weather.json

One entry per city key (`places.yaml` cities and second-leg stops), in °C. The page offers a °F switch.

```json
{"PT Lisbon": {"lo": 14, "hi": 22, "lo_min": 11, "hi_max": 27, "wet_pct": 20}}
```

`lo`/`hi`: the average daily low and high for the trip dates. `lo_min`/`hi_max`: the coldest night and warmest day (the pale bar). `wet_pct`: share of days with rain; 15 or less reads "dry".

## Photos

`field-guide/img/<name>.jpg`, named by `hero`, a region's `photo` or a second-leg stop's `photo`. The group build copies the folder. Use photos with a licence that allows it, and list each in `field-guide/img/credits.json` so the footer credits it:

```json
{"lisbon": {"title": "Lisbon rooftops", "artist": "Photographer name", "license": "CC BY-SA 4.0", "page": "https://commons.wikimedia.org/wiki/File:Example.jpg"}}
```

A name with no file is skipped; the page then shows that header without a photo.

The travellers' own photos go in `<trip>/photos/<name>.jpg`, with the same names. Each replaces the stock photo of that name and needs no credit. The private and group copies use them; the demo copy uses them only with `demo: own_photos: true`, since they usually show people.
