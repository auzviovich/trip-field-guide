---
name: trip-field-guide
description: Build the Field Guide, a phone-first page for one trip, from plain trip files. It has the day-by-day plan, a route map, self-guided walks, places by city, bookings, prep and a shared-costs splitter that works across currencies. Use when the traveler asks for a trip page, a field guide or a site for a trip, wants one place for the whole plan, wants to share the trip with the people coming along, or wants to track who owes who. Never shares or publishes the page itself; only the traveler does.
---

# Trip Field Guide

One `index.html` per trip, made for a phone: tabs for the plan (calendar plus day cards), the map and self-guided walks, places by city with filters and a shortlist, nights out, bookings, docs, prep (to-dos, weather, good-to-know tiles, costs, packing) and money.

The script holds no trip facts. Everything on the page comes from files in the trip folder, so anything wrong on the page is fixed in one of those files, never in the output.

## Start here

- **The traveler has no trip folder yet.** Copy `examples/portugal-2027/` from this skill's repository if it is there, or write the files from `references/trip-files.md`. Fill them from what the traveler tells you: dates, who is coming, where they sleep, what they want to do. Ask only for what you cannot look up.
- **The traveler has a trip folder.** Read its files, change what they asked for, build, and check the page.

Write the plan loosely: a few lines per day ("Late AM", "Aft", "Eve"), never an hour-by-hour schedule. Times appear only for real logistics such as a flight, a ferry or a booked table.

## The traveler's profile

A guide is only good when it fits the person. Keep one `traveler-profile.md` beside the trip folders (one level above them), shared by every trip: how they travel, what they love and skip, what they like to bring home, their languages, which passports they hold, who they travel with and what those people like, where they have been, and what past trips taught them. Format and what each part changes: `references/traveler-profile.md`.

- **Before writing or changing a trip**, read the profile and the `places.yaml` of earlier trip folders. Then:
  - pick and rank places for this traveler, and leave out what they have already done unless they ask for it again;
  - shape the days to their rhythm (late starts, how much per day);
  - mark places that suit one companion or sub-group with `crew`, and make sure food works for everyone coming;
  - for each traveler and each country, look up the current entry rules for the passports they hold (official sources, never memory), say which passport to use, and put anything to arrange (visa, travel authorization, passport validity) on the to-do list with a date.
- **No profile yet.** Ask four or five short questions (what a great day looks like, food, nights out, what they skip, who is coming and which passports), write the file, and say where it is.
- **After a trip, or when the traveler tells you how something went**, add to the profile: where they went, what they loved, what disappointed, what they would do differently. The private copy's "Went here" list is the record of where they actually went; ask for it. Add lines, never delete the traveler's own.
- The profile is private. Nothing from it is printed on any copy of the page, and it never holds passport numbers or other secrets.

## Inputs

All in the trip folder.

| File | Gives the page | Format |
|---|---|---|
| `trip.yaml` | Days, travelers, flights and transfers, stays, to-dos, practical notes | `references/trip-files.md` |
| `places.yaml` | Cities, places and walks | `references/trip-files.md` |
| `Recommendations.md` | Each city's history, must-try, tips, nightlife and excursions | `references/trip-files.md` |
| `guide.yaml` | Everything only this page needs: title, colours, day badges, map, costs, packing, labels | `references/guide-file.md` |
| `bookings.yaml` | Private copy only: what the page owner already paid, and what is not split yet | `references/trip-files.md` |
| `rates.yaml` | Optional exchange rates, `fx: {EUR: 1.10}` (USD per unit). Otherwise `trip.fx` in `trip.yaml` | `references/trip-files.md` |
| `weather.json` | Temperatures per city | `references/guide-file.md` |
| a second-leg file | Optional: another part of the trip with its own cities, map and bookings | `references/guide-file.md` |
| `documents/*` | Optional passes, tickets and papers for the Docs tab, listed under `documents:` in `guide.yaml` | `references/guide-file.md` |
| `field-guide/img/*.jpg` | Optional photos, named in `guide.yaml`; `credits.json` beside them | `references/guide-file.md` |

Only `trip.yaml` (with at least one day) and `places.yaml` are required. Every other file and every `guide.yaml` key is optional: a missing one drops its section or tab and nothing else.

## Build

```bash
uv run scripts/field_guide.py <trip-folder>                     # private copy -> <trip>/field-guide/index.html
uv run scripts/field_guide.py <trip-folder> --audience family   # group copy   -> <trip>/field-guide-family/index.html
uv run scripts/field_guide.py <trip-folder> --audience demo     # public sample -> <trip>/field-guide-demo/index.html
```

The path is relative to this skill. uv installs PyYAML from the script header. Without uv, `python3 scripts/field_guide.py ...` works on Python 3.10 or newer once PyYAML is installed (`pip install pyyaml`).

- Add `--single-file` to put the photos inside `index.html`. Use it wherever the page must be one file, such as a Claude artifact.
- When a listed document is a PDF, add `--with pymupdf` after `uv run` so its first page is shown as a picture; without it the PDF is only linked.
- Build every copy again when a source changes, and never hand-edit the output.

The three copies:

- **Private**: everything, including the Money tab and the "Went here" buttons.
- **Group** (`family`): no Money tab, no "Went here" buttons, no private section (`dating`), no place whose `crew` is marked `private`, no night line for a private crew, no `night.private` text, nothing listed under `family.hide_paragraphs` or `family.hide_actions`, and no document that does not say `share: group`.
- **Demo**: a sample for strangers, built only when the traveler asks. It is the group copy minus every document, flights that are not everyone's, booking notes, owners on the to-do list, calendar links and the suggestion box. Under `demo:` in `guide.yaml` the traveler chooses what is renamed or left out. The build stops, and writes nothing, if a name listed there, a `never` word or a confirmation number from `bookings.yaml` is still on the page.

## Check before showing it

Open each `index.html` in a browser at 390 px wide and:

1. Click both leg buttons (if the trip has a second leg) and, in each leg, every visible tab.
2. Confirm there are no console errors and no sideways scroll (`document.documentElement.scrollWidth` equals 390).
3. Read the group copy (and the demo copy, if there is one) for anything that should not be there: confirmation numbers, other people's booking prices, private items. The script never prints confirmation numbers, but text typed into `trip.yaml` notes is shown as written.

## Sharing the page

The output is a static page: `index.html`, plus an `img/` folder for photos and a `docs/` folder when the trip lists documents. It opens from disk and works on any static host.

- **As a Claude artifact.** Build with `--single-file` and publish that one `index.html`, if your Claude has an artifact tool. Each copy is its own artifact. To update, republish to the same artifact so the link people hold keeps working; keep each copy's link with the trip (a comment at the top of `guide.yaml` works).
- **Artifacts start private. Only the traveler shares one.** Tell them which copy is which. Never share, invite or publish to the web for them.
- The group copy must never contain confirmation numbers, other people's booking prices or private items. If in doubt, leave it out and ask.
- A pass or ticket with a number or a scannable code is as good as the paper one. Mark it `share: group` only when the traveler says to, and tell them first if the group copy is open to anyone with the link.
- A demo is never made public, shared or posted without the traveler's yes after they have looked at it.

## The money splitter

- "Add a cost" takes what it was, the amount, the currency, who paid and who it is split between. The page shows each person's balance and the fewest payments that settle everything, converted to USD with the trip's rates.
- Costs are kept in the browser's storage on that phone. On a Claude artifact that declares the `db` capability they are stored in the artifact's `expenses` collection instead and sync across devices: `{what, amt, cur, who, split[], date, at}` (`amt` in `cur`; `who` and `split` use the traveler ids from `trip.yaml`, capitalized; `at` is a millisecond timestamp). With `db` and `user` both declared, both copies also show a suggestion box (collection `suggestions`, rows `{text, by, at, status, reply, leg}`). Nothing goes into the plan without the traveler's yes.
- "Booked before the trip" comes from `bookings.yaml`: items the page owner paid, and the `pending` list (not split yet) with what an even split would cost each person.
- For a trip whose money is settled, `ledger.closed: true` in `guide.yaml` replaces the form with the final transfers (`references/guide-file.md`).
- A demo copy gets a try-it splitter from `demo.sample_expenses`. It stays in the visitor's browser.

## Weather

`weather.json` holds, per city key, the average low and high and the range for the trip dates. More than 16 days out, fill it with the averages for the same dates in the last three to five years (the Open-Meteo archive API is free and needs no key) and say so in `weather_note`. About a week before departure, replace the numbers with the forecast, change `weather_note` to say it is the forecast and when it was fetched, then rebuild. Format: `references/guide-file.md`.

## Layout rules

Safe defaults. The traveler's own preferences win.

- Every leg and every city uses the same layout. Do not build a special section for one place.
- Practical tips and packing are tiles, not fold-downs. Fold away only long reading (history, excursions, day details).
- Write recommendations for the whole group. Mark the few that are for a sub-group with `crew`.
- Every city gets food picks, including one-night stops.
- Every city where the traveler sleeps gets a short "What to bring home" list: what the place is known for making or selling, matched to the profile (their style, what they collect, food that travels), with where to buy it and what to avoid.
- Each place links to Google Maps, so people can save it to their own lists.
- Only list places you are confident exist, and do not invent opening hours. Say when something needs checking.

## A map outline for a new region

The route map draws coastlines and borders from a small outline file, `scripts/geo/<name>.json`. Four ship with the skill: `iberia`, `central-med` (Italy to the Aegean), `greece` and `levant`. For another region:

1. Get Natural Earth country outlines (public domain; the 1:10m or 1:50m admin-0 countries, plus lakes if they matter) and keep the polygons that fall inside the area the map will show.
2. Write them in the same shape as the shipped files: `{"land": [{"n": "<name>", "r": [[lon, lat], ...]}, ...], "lakes": [...]}`. One entry per polygon ring, longitude first, three decimals is plenty. Islands are separate entries.
3. Save it as `<trip>/geo/<name>.json` (the script looks there first), or add it to this skill's `scripts/geo/`.
4. In `guide.yaml` set `map.geo` to the name and `map.box` to the edges of the area to show. Add stops, then build and look: adjust `box`, and each stop's `dx`/`dy`/`anchor`, until no label sits on another.

Without a `map` block, or when the outline file is missing, the page has no route map.
