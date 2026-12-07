"""Offline tests for skills/trip-field-guide/scripts/field_guide.py. Needs pyyaml."""
import contextlib
import importlib.util
import io
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "skills" / "trip-field-guide" / "scripts" / "field_guide.py"
spec = importlib.util.spec_from_file_location("field_guide", SCRIPT)
fg = importlib.util.module_from_spec(spec)
sys.modules["field_guide"] = fg
spec.loader.exec_module(fg)

TRIP_YAML = textwrap.dedent("""\
    trip:
      name: "Test Trip"
      start: 2027-05-01
      end: 2027-05-01
      tz: Europe/Lisbon
    travelers:
      - {id: ana, name: Ana}
      - {id: ben, name: Ben}
    stays:
      - {id: lis, city: Lisbon, name: "Casa Test", address: "Rua Test 1", check_in: 2027-05-01, check_out: 2027-05-02, who: all}
    days:
      - date: 2027-05-01
        title: "Lisbon · arrive"
        plan: [{when: "Aft", what: "Walk the old town"}]
        night: ["Adults only: a late drink", "Dinner by the river"]
""")

PLACES_YAML = textwrap.dedent("""\
    cities:
      - {key: "PT Lisbon", label: Lisbon, flag: PT, center: [38.72, -9.14]}
    places:
      - {city: "PT Lisbon", name: "Market Hall", cat: "Food & Drink", pri: red, local: "€12", desc: "Lunch counters under one roof. Go before one."}
      - {city: "PT Lisbon", name: "Hidden Bar", cat: "Nightlife & Bars", pri: yellow, crew: adults, desc: "A quiet room for two."}
""")

GUIDE_YAML = textwrap.dedent("""\
    title: "Test Trip"
    crews:
      adults: {label: "Adults only", private: true}
""")

SECOND_YAML = textwrap.dedent("""\
    title: "Porto first"
    country: Portugal
    stops:
      - {key: "PT Porto", label: Porto, color: blue, lat: 38.2, lon: 22.2, nights: "2 nights", sub: "Apr 29"}
      - {key: "PT Braga", label: Braga, color: teal, lat: 38.9, lon: 22.9, nights: "1 night", sub: "Apr 30"}
    route: ["PT Porto", "PT Braga"]
    leg_labels: ["1 h"]
    map:
      geo: greece
      box: {west: 20.3, east: 24.9, north: 40.75, south: 36.75}
    days:
      - {date: 2027-04-29, stop: "PT Porto", title: "Arrive", plan: "Settle in."}
    places:
      - {city: "PT Porto", name: "Tile Church", cat: "History & Culture", pri: red, desc: "Blue tiles."}
""")


def make_trip(root, guide=GUIDE_YAML, extra=None):
    folder = Path(root) / "2027-Test"
    folder.mkdir()
    (folder / "trip.yaml").write_text(TRIP_YAML, encoding="utf-8")
    (folder / "places.yaml").write_text(PLACES_YAML, encoding="utf-8")
    (folder / "guide.yaml").write_text(guide, encoding="utf-8")
    for name, text in (extra or {}).items():
        (folder / name).write_text(text, encoding="utf-8")
    return folder


def build(folder, audience):
    with contextlib.redirect_stdout(io.StringIO()):
        fg.build(str(folder), audience)
    sub = {"family": "field-guide-family", "demo": "field-guide-demo"}.get(audience, "field-guide")
    out = folder / sub / "index.html"
    return out, out.read_text(encoding="utf-8")


class MinimalTripTests(unittest.TestCase):
    """One city, two places, one day; no second leg, map, costs or private section."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        folder = make_trip(cls.tmp.name)
        cls.private_path, cls.private = build(folder, "private")
        cls.family_path, cls.family = build(folder, "family")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_both_audiences_are_written(self):
        self.assertTrue(self.private_path.is_file())
        self.assertTrue(self.family_path.is_file())
        for page in (self.private, self.family):
            self.assertTrue(page.startswith("<!DOCTYPE html>"))
            self.assertIn("Market Hall", page)

    def test_money_only_in_the_private_copy(self):
        self.assertIn('data-view="money"', self.private)
        self.assertIn('id="spendform"', self.private)
        self.assertNotIn('data-view="money"', self.family)
        self.assertNotIn('id="money"', self.family)
        self.assertNotIn('id="spendform"', self.family)

    def test_private_crew_stays_out_of_the_family_copy(self):
        self.assertIn("Hidden Bar", self.private)
        self.assertIn("A late drink", self.private)
        self.assertNotIn("Hidden Bar", self.family)
        self.assertNotIn("late drink", self.family)
        self.assertIn("Dinner by the river", self.family)

    def test_no_trip_facts_in_the_code(self):
        for page in (self.private, self.family):
            for word in ("Israel", "Greece", "Jerusalem"):
                self.assertNotIn(word, page)

    def test_missing_keys_drop_their_sections(self):
        for page in (self.private, self.family):
            self.assertNotIn('data-view="map"', page)
            self.assertNotIn('<svg class="routemap"', page)
            self.assertNotIn('id="legsw"', page)
            self.assertNotIn("<button type=\"button\" data-legbtn", page)
            self.assertNotIn('data-view="me"', page)
            self.assertNotIn("What things cost", page)
            self.assertNotIn("Packing list", page)
            self.assertNotIn('data-view="docs"', page)

    def test_defaults_come_from_the_trip(self):
        self.assertIn('data-ls="2027-test-"', self.private)
        self.assertIn("<title>Test Trip Field Guide</title>", self.private)
        self.assertIn("<strong>Arrive</strong>", self.private.replace("Lisbon · arrive", "Arrive"))
        self.assertIn("Google Maps", self.private)


class DocumentsTests(unittest.TestCase):
    """The Docs tab: a private document stays out of the group copy, a shared one is copied into it."""

    PNG = bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000d49444154789c6360000002000001e221bc330000000049454e44ae426082")

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory()
        guide = GUIDE_YAML + textwrap.dedent("""\
            documents:
              - {title: "Rail pass", file: documents/rail.png, holder: Ana, note: "Serial 99887766.", group_note: "Ana holds the rail pass."}
              - {title: "Museum ticket", file: documents/museum.png, note: "Entry at ten.", share: group}
              - {title: "Insurance letter", note: "Policy 4455."}
        """)
        cls.folder = make_trip(cls.tmp.name, guide)
        (cls.folder / "documents").mkdir()
        for name in ("rail.png", "museum.png"):
            (cls.folder / "documents" / name).write_bytes(cls.PNG)
        _, cls.private = build(cls.folder, "private")
        _, cls.family = build(cls.folder, "family")

    @classmethod
    def tearDownClass(cls):
        cls.tmp.cleanup()

    def test_private_copy_shows_every_document(self):
        self.assertIn('data-view="docs"', self.private)
        for text in ("Rail pass", "Serial 99887766.", "Museum ticket", "Insurance letter", "Policy 4455.", 'src="docs/rail.png"', 'src="docs/museum.png"'):
            self.assertIn(text, self.private)
        self.assertTrue((self.folder / "field-guide" / "docs" / "rail.png").is_file())

    def test_group_copy_gets_only_what_is_shared(self):
        self.assertIn('data-view="docs"', self.family)
        self.assertIn('src="docs/museum.png"', self.family)
        self.assertIn("Ana holds the rail pass.", self.family)
        for text in ("99887766", "docs/rail.png", "Insurance letter", "Policy 4455", "Only in this copy"):
            self.assertNotIn(text, self.family)
        docs = self.folder / "field-guide-family" / "docs"
        self.assertEqual(sorted(p.name for p in docs.iterdir()), ["museum.png"])

    def test_a_document_no_longer_shared_leaves_the_group_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            doc = '  - {title: "Museum ticket", file: documents/museum.png%s}\n'
            folder = make_trip(tmp, GUIDE_YAML + "documents:\n" + doc % ", share: group")
            (folder / "documents").mkdir()
            (folder / "documents" / "museum.png").write_bytes(self.PNG)
            build(folder, "family")
            self.assertTrue((folder / "field-guide-family" / "docs" / "museum.png").is_file())
            (folder / "guide.yaml").write_text(GUIDE_YAML + "documents:\n" + doc % "", encoding="utf-8")
            _, family = build(folder, "family")
            self.assertNotIn("docs/museum.png", family)
            self.assertNotIn('data-view="docs"', family)
            self.assertFalse((folder / "field-guide-family" / "docs").exists())

    def test_missing_file_stops_the_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, GUIDE_YAML + 'documents:\n  - {title: "Lost", file: documents/none.png}\n')
            with self.assertRaises(SystemExit):
                build(folder, "private")


class SecondLegAndMapTests(unittest.TestCase):
    def test_second_leg_and_shipped_outline(self):
        guide = GUIDE_YAML + 'second_leg: {file: porto.yaml, label: Porto, sub: "two of us"}\nmain_leg: {label: Lisbon}\n'
        with tempfile.TemporaryDirectory() as tmp:
            _, page = build(make_trip(tmp, guide, {"porto.yaml": SECOND_YAML}), "family")
        self.assertIn('id="legsw"', page)
        self.assertIn('data-legbtn="second"', page)
        self.assertIn('data-legbtn="main"', page)
        self.assertIn('data-view="map"', page)
        self.assertIn('<svg class="routemap"', page)
        self.assertIn("Tile Church", page)

    def test_unknown_outline_means_no_map(self):
        guide = GUIDE_YAML + "map:\n  geo: nowhere\n  box: {west: 0, east: 1, north: 1, south: 0}\n  stops: [{label: A, lat: 0.5, lon: 0.5}]\n"
        with tempfile.TemporaryDirectory() as tmp:
            _, page = build(make_trip(tmp, guide), "private")
        self.assertNotIn('<svg class="routemap"', page)
        self.assertNotIn('data-view="map"', page)

    def test_costs_tiles_use_the_configured_currency(self):
        guide = GUIDE_YAML + 'fx_extra: {EUR: 1.10}\ncosts:\n  currency: EUR\n  items: [{amount: 10, label: "lunch"}]\n'
        with tempfile.TemporaryDirectory() as tmp:
            _, page = build(make_trip(tmp, guide), "family")
        self.assertIn("What things cost", page)
        self.assertIn("<b>€10</b><span>$11</span><small>lunch</small>", page)
        self.assertIn("€12 (about $13)", page)


class SingleFileTests(unittest.TestCase):
    """--single-file puts each photo inside index.html, so the page needs no folder beside it."""

    def test_photos_are_inlined(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, guide=GUIDE_YAML + 'hero: lisbon\n')
            img = folder / "field-guide" / "img"; img.mkdir(parents=True)
            (img / "lisbon.jpg").write_bytes(b"\xff\xd8\xff\xd9")
            with contextlib.redirect_stdout(io.StringIO()):
                fg.build(str(folder), "family")
                plain = (folder / "field-guide-family" / "index.html").read_text(encoding="utf-8")
                fg.build(str(folder), "family", single=True)
                one = (folder / "field-guide-family" / "index.html").read_text(encoding="utf-8")
            self.assertIn('src="img/lisbon.jpg"', plain)
            self.assertNotIn('src="img/', one)
            self.assertIn('src="data:image/jpeg;base64,/9j/2Q=="', one)


class BringHomeTests(unittest.TestCase):
    """A city's "What to Bring Home" bullets get their own fold; without the section there is none."""

    RECS = "Test Trip\n\n# LISBON\n\n### ☕ Must Try Here\n\n- **Custard tart**\n\n### 🛍️ What to Bring Home\n\n- **Tinned fish** from an old shop\n"

    def test_fold_only_when_the_section_exists(self):
        with tempfile.TemporaryDirectory() as tmp:
            _, without = build(make_trip(tmp), "private")
        with tempfile.TemporaryDirectory() as tmp:
            _, page = build(make_trip(tmp, extra={"Recommendations.md": self.RECS}), "family")
        self.assertNotIn("What to bring home", without)
        self.assertIn("What to bring home", page)
        self.assertIn("<strong>Tinned fish</strong> from an old shop", page)


if __name__ == "__main__":
    unittest.main()


BOOKINGS_SETTLED = textwrap.dedent("""\
    bookings:
      - {id: flat, item: "Flat", amount_usd: 300, payer: ana, beneficiaries: [ana, ben], confirmation: "ZX9931"}
      - {id: boat, item: "Boat", amount_usd: 100, payer: ana, beneficiaries: [ana, ben]}
    settlement_to_date:
      total_incurred_usd: 400
      transfers:
        - {from: ben, to: ana, usd: 200}
""")


class DemoAndSettleTests(unittest.TestCase):
    GUIDE = GUIDE_YAML + textwrap.dedent("""\
        people: {ana: "Booked the flat.", ben: "Came along."}
        ledger: {closed: true, settle_title: "Final settle-up"}
        demo:
          note: "**Sample page.**"
          replace: {Ben: Bo}
          drop: ["late drink"]
          never: ["Rua Secret"]
          settle: ["This tab kept who paid for what."]
          show_settle: true
    """)

    def test_demo_renames_drops_and_hides_bookings_detail(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, self.GUIDE, {"bookings.yaml": BOOKINGS_SETTLED})
            _, html = build(folder, "demo")
            self.assertIn("Sample page.", html)
            self.assertNotIn("Ben", html.split("<script>")[0])
            self.assertIn("Bo</b> pays <b>Ana", html)
            self.assertNotIn("late drink", html)
            self.assertNotIn("ZX9931", html)
            self.assertNotIn("id=\"sugg-form\"", html)
            self.assertNotIn("id=\"spendform\"", html)

    def test_demo_build_stops_on_a_leak(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, self.GUIDE.replace('never: ["Rua Secret"]', 'never: ["Casa Test"]'), {"bookings.yaml": BOOKINGS_SETTLED})
            with self.assertRaises(SystemExit):
                build(folder, "demo")
            self.assertFalse((folder / "field-guide-demo" / "index.html").exists())

    def test_settled_trip_shows_transfers_and_no_form(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, self.GUIDE, {"bookings.yaml": BOOKINGS_SETTLED})
            _, html = build(folder, "private")
            self.assertIn("Ben</b> pays <b>Ana", html)
            self.assertNotIn('id="spendform"', html)
            self.assertIn("Who is coming (2)", html)

    def test_settle_check_warns_when_transfers_do_not_square(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, self.GUIDE, {"bookings.yaml": BOOKINGS_SETTLED.replace("usd: 200", "usd: 150")})
            buf = io.StringIO()
            with contextlib.redirect_stdout(buf):
                fg.build(str(folder), "private")
            self.assertIn("does not square", buf.getvalue())

    def test_own_photo_replaces_stock_but_not_in_the_demo(self):
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, self.GUIDE + 'hero: lisbon\n', {"bookings.yaml": BOOKINGS_SETTLED})
            (folder / "photos").mkdir(); (folder / "photos" / "lisbon.jpg").write_bytes(b"jpg")
            _, private = build(folder, "private")
            self.assertIn('src="img/own/lisbon.jpg"', private)
            _, demo = build(folder, "demo")
            self.assertNotIn("img/own/", demo)
            self.assertFalse((folder / "field-guide-demo" / "img" / "own").exists())

    def test_demo_sandbox_and_markdown_link_and_unit_toggle(self):
        guide = self.GUIDE.replace('note: "**Sample page.**"', 'note: "**Sample.** [Get the skill](https://example.com/skill)."') + (
            '  sample_expenses:\n'
            '    - {what: "Dinner", amt: 100, cur: USD, who: ana, split: [ana, ben], date: "2027-05-01"}\n'
        )
        with tempfile.TemporaryDirectory() as tmp:
            folder = make_trip(tmp, guide, {"bookings.yaml": BOOKINGS_SETTLED})
            _, html = build(folder, "demo")
            self.assertIn('data-sandbox="1"', html)
            self.assertIn('id="spendform"', html)
            self.assertIn('id="sp-reset"', html)
            self.assertIn('id="sp-copy"', html)
            self.assertIn('<a href="https://example.com/skill" target="_blank" rel="noopener">Get the skill</a>', html)
            self.assertNotIn('class="units"', html)
            self.assertNotIn('<p class="facts mono"></p>', html)
