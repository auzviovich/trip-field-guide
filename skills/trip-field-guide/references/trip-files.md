# The trip files: `trip.yaml`, `places.yaml`, `Recommendations.md`, `bookings.yaml`

These hold the trip itself. `guide.yaml` (see `guide-file.md`) holds what only the page needs. A working set is in `examples/portugal-2027/` of this skill's repository.

Only the keys the Field Guide reads are listed. Extra keys are ignored, so the same files can feed other tools.

## trip.yaml

```yaml
trip:
  name: "Portugal 2027"         # page title, unless guide.yaml sets one
  start: 2027-05-01             # first travel day
  end: 2027-05-08               # last day
  tz: Europe/Lisbon             # default timezone for times
  fx: {EUR: 1.10}               # USD per unit, for prices and the money form (rates.yaml wins if present)
  practical:                    # good-to-know tiles on the Prep tab
    - {topic: Money, text: "Cards almost everywhere; carry some cash for small cafés."}
  packing: ["Comfortable shoes"]   # shown as one list unless guide.yaml has grouped `packing`

travelers:
  - id: ana                     # used everywhere else (who, payer, split)
    name: Ana
    short: Ani                  # optional display name
    arrive: {date: 2027-05-01, how: "Flight into LIS"}   # `how` is shown in the private copy only
    depart: {date: 2027-05-08, how: "Flight from OPO"}

legs:                           # every move: flights, ferries, trains, drives, taxis
  - date: 2027-05-05            # departure date
    arrive_date: 2027-05-05     # only if it lands on a later day
    from: Lisbon
    to: Porto
    depart: "10:00"             # ALWAYS quote times (YAML reads 10:00 as a number otherwise)
    arrive: "13:00"
    tz: Europe/Lisbon           # timezone of `depart`; arrive_tz when it differs
    mode: train                 # flight | ferry | train | bus | car | taxi | metro | boat | walk
    carrier: "Intercity train"
    who: all                    # or [ana, ben]
    status: booked              # booked | pending | tbd | na
    notes: ""                   # private copy only

stays:
  - id: lisbon
    city: "Lisbon (Alfama)"
    name: "Casa Exemplo"
    address: "..."              # optional; with the name it makes the Google Maps link
    check_in: 2027-05-01
    check_out: 2027-05-05
    in_time: "15:00"            # optional
    out_time: "11:00"
    who: all
    tz: Europe/Lisbon
    notes: "Door code is in the booking e-mail."   # private copy only

days:                           # one entry per date
  - date: 2027-05-02
    title: "Belém and the river"      # no weekday: the page works it out
    sleep: "Overnight flight"         # only when no stay covers the night
    booked: [{time: "19:30", what: "Dinner for four", status: booked, notes: "private copy only"}]
    plan: [{when: "Late AM", what: "Tram to Belém, monastery, pastry."}]   # loose: Late AM / Aft / Eve
    eat: ["Lunch at the market hall"]
    night: ["A fado house in Alfama"]
    options: ["If it rains: the tile museum"]
    walk: alfama-walk           # optional: a places.yaml walk id; the day links its route
    notes: ["Museums are closed on Monday."]

actions:                        # the to-do list on the Prep tab
  - {what: "Book the train", by: 2027-04-01, owner: ana, status: open, url: "", notes: ""}   # open | done | na
```

Do not put confirmation numbers, door codes or prices paid into `plan`, `eat`, `night`, `options` or day `notes`: those lines are shown in every copy.

## places.yaml

```yaml
cities:
  - {key: "PT Lisbon", label: Lisbon, flag: PT, center: [38.72, -9.14]}
places:
  - city: "PT Lisbon"                 # a city key
    name: "Time Out Market"           # how it should read in Google Maps (no trailing city name)
    cat: "Food & Drink"               # Food & Drink · History & Culture · Neighborhoods · Activities · Nightlife & Bars · Landmark · Shopping · Day Trip
    pri: red                          # red (must do) | yellow (recommended) | green (if you have time)
    desc: "Lunch counters under one roof. Go before one."
    local: "€12-20"                   # price in local money; the page adds the USD figure
    lat: 38.7067
    lon: -9.1459
    gmaps: "https://maps.app.goo.gl/…"   # optional exact place link; otherwise a name + city search is used
    pick: true                        # optional: gets the guide.yaml `pick_label` badge
    crew: adults                      # optional: a guide.yaml `crews` key, for a sub-group's place
walks:
  - id: alfama-walk
    city: "PT Lisbon"
    title: "Alfama, from the cathedral up to the viewpoints"   # avoid ":" here: the day link shows only the text before it
    summary: "One paragraph on what the walk is."
    best_time: "late afternoon"
    mode: walking                     # or driving
    based_on: "Credit a guidebook route here; write every stop note in your own words."   # optional
    stops:
      - {name: "Lisbon Cathedral", lat: 38.7098, lon: -9.1326, note: "What to notice here.", closed: [Sun]}   # closed: optional weekdays
```

Use each place's real entrance for `lat`/`lon` (in Google Maps, right-click and copy the coordinates). Stops are listed in walking order; the page draws the route sketch, numbers the stops and links each to walking directions.

## Recommendations.md

Start the file with a title line or a short preamble, then one `# City` block per city, in the same order as `places.yaml` `cities` (the heading should contain the city label). Text before the first city heading is not shown, so the first city must not be on line 1. Inside each block the page reads these `###` sections by keyword:

```markdown
Portugal 2027: recommendations

# LISBON

### 📖 Quick History
Four to six sentences that make what you will see land.

### ☕ Must Try Here
- **Pastel de nata** — warm, with cinnamon.

### 🛍️ What to Bring Home
- **Tinned fish** — from an old conserveira, not the airport.

### 🗺️ Excursions & Day Trips
| Priority | Destination | Distance | Description | How to Get There |
|---|---|---|---|---|
| 🔴 | Sintra | 40 min | Palaces in the hills. | Train from Rossio. |

### 💡 Local Tips
- **Trams:** buy a day card; do not pay the driver.

### 🌙 Nightlife & Bars
A paragraph per district or kind of night. Paragraphs are separated by a blank line.
```

"What to Bring Home" is the shopping frame: what this place makes or sells that is worth carrying back (a craft, a food, a kind of shop such as secondhand markets), with a word on where to buy it and what to avoid. Name specific shops in `places.yaml` with `cat: Shopping`. Leave the section out and the fold is not shown.

Places themselves come from `places.yaml`; other tables in this file are not shown.

## bookings.yaml (optional, private copy only)

```yaml
bookings:
  - id: lisbon-stay
    item: "Casa Exemplo, 4 nights"
    date: 2027-05-01
    amount_usd: 800.00            # in USD: the page reads this field only
    payer: ana                    # a traveler id
    beneficiaries: [ana, ben, chloe, dev]   # split evenly
    status: booked_paid
    confirmation: "ABC123"        # never shown on the page; a demo build fails if it appears anywhere
pending:                          # booked by someone, not split yet
  - {item: "Rental car", amount_usd: 300.00, payer: ben, beneficiaries: [ana, ben, chloe, dev]}
```

The Money tab lists what the page owner (`me` in `guide.yaml`) paid and the `pending` items. Costs added on the page during the trip are kept apart from this file.

## rates.yaml (optional)

```yaml
fx: {EUR: 1.10}     # USD per one unit
```
