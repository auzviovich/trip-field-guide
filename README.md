# Trip Field Guide

A Claude skill that turns a trip's plan into one page for your phone: the day-by-day itinerary, a route map, self-guided walking routes, food and sights by city, bookings, a packing list, and a cost splitter that works across currencies and tells the group who owes who.

You keep the trip in a few plain text files. Claude writes and edits them with you, then runs one script that builds the page. The script holds no trip facts, so the page is only ever as right as the files, and fixing the page means fixing a file.

**Demo:** [a sample guide for two weeks in Sicily and the Greek islands](https://claude.ai/artifact/C74wBHegAxua2Y5Nh929xr)

## Try it in two minutes

You need [uv](https://docs.astral.sh/uv/) (or Python 3.10+ with PyYAML).

```bash
git clone https://github.com/auzviovich/trip-field-guide.git
cd trip-field-guide
uv run skills/trip-field-guide/scripts/field_guide.py examples/portugal-2027
open examples/portugal-2027/field-guide/index.html      # macOS; on Linux use xdg-open
```

That builds the sample trip, a made-up week in Lisbon and Porto. Narrow the browser window to phone width, or open it on a phone.

Without uv:

```bash
python3 -m pip install pyyaml
python3 skills/trip-field-guide/scripts/field_guide.py examples/portugal-2027
```

## Use it with Claude

### Claude Code

As a plugin:

```
/plugin marketplace add auzviovich/trip-field-guide
/plugin install trip-field-guide@trip-field-guide
```

Or copy the skill folder by hand:

```bash
cp -R skills/trip-field-guide ~/.claude/skills/trip-field-guide      # for you, in every project
# or, for one project:  cp -R skills/trip-field-guide <project>/.claude/skills/trip-field-guide
```

Then ask for what you want:

> Make a field guide for our week in Portugal. Four of us, May 1 to 8, Lisbon then Porto.

Claude writes the trip files, runs the build and tells you where the page is. Claude Code asks before it runs the script. Keep asking for changes ("add a walking route through Alfama", "Dev lands a day late") and it edits the files and rebuilds.

### claude.ai

Custom skills on claude.ai need code execution and file creation turned on in your settings.

1. Zip the skill folder so the folder itself is at the top of the archive:

   ```bash
   cd skills && zip -r ../trip-field-guide.zip trip-field-guide -x '*/__pycache__/*' && cd ..
   ```

2. In claude.ai open **Customize → Skills**, choose to create a skill, then **Upload a skill**, and pick `trip-field-guide.zip`.
3. Ask Claude for a field guide for your trip, and ask for it as a single file.

The script needs PyYAML. If Claude's sandbox does not have it, Claude installs it with pip, which needs package installs to be allowed in your code-execution settings. This path follows Anthropic's documented skill upload and has had less use than the Claude Code one; if something does not work, please open an issue.

## What you get

| Tab | What is on it |
|---|---|
| Plan | A calendar and one card per day: a loose plan, where to eat, what is booked, the night out |
| Map | The route across the trip, and self-guided walks with numbered stops and a "walk here" link for each |
| Places | Food, sights and bars by city, with filters, a shortlist and a Google Maps link on every place. Each city also has its history, what to try, what to bring home, local tips and day trips |
| Going out | Each night rated, so the group can see which ones are worth saving energy for |
| Bookings | Flights, transfers and stays |
| Money | Add a cost in any currency, say who paid and who it was for, and see the fewest payments that settle everyone |
| Prep | To-dos, weather, good-to-know tiles, what things cost, and a packing list with tick boxes |

One trip builds three copies:

```bash
uv run skills/trip-field-guide/scripts/field_guide.py <trip-folder>                     # yours: everything, with Money
uv run skills/trip-field-guide/scripts/field_guide.py <trip-folder> --audience family   # for the group: no money, no private items
uv run skills/trip-field-guide/scripts/field_guide.py <trip-folder> --audience demo     # a public sample, with names and details you choose left out
```

Add `--single-file` to put the photos inside `index.html`, for anywhere that takes one file (a Claude artifact, an e-mail attachment).

## It learns what you like

Keep a `traveler-profile.md` next to your trip folders: how you travel, what you love and skip, the languages you speak, which passports you hold, who you travel with and what they are into, and where you have already been. Claude reads it, and the places from your earlier trips, before it plans anything. So it skips what you have done, picks more of what you loved, marks the spots that suit one friend, and checks entry rules for the passports in the group. After each trip it adds what you loved and what was not worth it, so the next guide starts from there.

The profile is private and never printed on the page. Keep passport numbers and other secrets out of it; the countries are enough. Format: [`references/traveler-profile.md`](skills/trip-field-guide/references/traveler-profile.md).

## Sharing the page

The output is a static page: `index.html`, an `img/` folder when the trip has photos, and a `docs/` folder when it lists documents. Open it from disk, put it on any static host, or publish the single-file build as a Claude artifact.

Where the costs are kept: in the browser, on the phone that added them. On a Claude artifact that has the `db` capability they are stored with the artifact instead, so the whole group sees one list. Details are in [`SKILL.md`](skills/trip-field-guide/SKILL.md).

Before you share a copy with anyone, read it. The group and demo copies leave out money and private items, and the script never prints confirmation numbers, but a note you typed into a day's plan is shown as you typed it.

## The trip files

| File | Holds |
|---|---|
| `trip.yaml` | Dates, travelers, flights and transfers, stays, one entry per day, to-dos |
| `places.yaml` | Cities, places with coordinates, and walks |
| `Recommendations.md` | Each city's history, what to try, tips, nightlife and day trips |
| `guide.yaml` | Page settings: title, colours, map, cost tiles, packing groups |
| `bookings.yaml`, `weather.json`, `rates.yaml` | Optional |

Only `trip.yaml` and `places.yaml` are required; a missing file or key drops its section and nothing else. Formats: [`references/trip-files.md`](skills/trip-field-guide/references/trip-files.md) and [`references/guide-file.md`](skills/trip-field-guide/references/guide-file.md). The quickest start is to copy [`examples/portugal-2027`](examples/portugal-2027) and change it.

## Tests

```bash
uv run --with pyyaml python -m unittest discover -s tests
```

## Credits and licence

Code and sample trip text: MIT, see [`LICENSE`](LICENSE).

Map outlines in `skills/trip-field-guide/scripts/geo/` are made from [Natural Earth](https://www.naturalearthdata.com/) data, which is in the public domain.

The sample trip's photos are from Wikimedia Commons under their own licences. Each is listed with its author and licence in [`examples/portugal-2027/field-guide/img/credits.json`](examples/portugal-2027/field-guide/img/credits.json), and the page footer credits them. If you add photos to your own trip, use ones you may share and list them the same way.

The sample trip is invented. Its travelers, stays, flights and costs are made up; the places are real and public, and their details may be out of date.
