"""Checks that the site, the faces and the database load file agree with each other.

These need nothing but Python: no database, no library, no network.
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SQL = (ROOT / "supabase" / "consensus.sql").read_text()
PAGE = (ROOT / "site" / "index.html").read_text()


def values(row):
    """Split one "values (...)" list into its fields, respecting quoted text and doubled quotes."""
    out, cur, quoted, i = [], "", False, 0
    while i < len(row):
        c = row[i]
        if quoted:
            if c == "'" and row[i + 1:i + 2] == "'":
                cur += "'"; i += 1
            elif c == "'":
                quoted = False
            else:
                cur += c
        elif c == "'":
            quoted = True
        elif c == ",":
            out.append(cur.strip()); cur = ""
        else:
            cur += c
        i += 1
    out.append(cur.strip())
    return out


def rows(table):
    found = re.findall(rf"^insert into {table}(?: \([^)]*\))? values \((.*)\);$", SQL, re.M)
    return [values(r) for r in found]


PEOPLE, TOPICS, STANCES = rows("people"), rows("topics"), rows("stances")


class LoadFile(unittest.TestCase):
    def test_there_is_data(self):
        self.assertGreaterEqual(len(PEOPLE), 11)
        self.assertGreaterEqual(len(TOPICS), 10)
        self.assertGreaterEqual(len(STANCES), 59)

    def test_every_position_points_at_a_real_person_and_question(self):
        people, topics = {p[0] for p in PEOPLE}, {t[0] for t in TOPICS}
        for s in STANCES:
            self.assertIn(s[0], topics, s[:2])
            self.assertIn(s[1], people, s[:2])

    def test_one_position_per_person_per_question(self):
        pairs = [(s[0], s[1]) for s in STANCES]
        self.assertEqual(len(pairs), len(set(pairs)))

    def test_positions_are_complete(self):
        for s in STANCES:
            self.assertIn(s[2], {"yes", "no", "split"}, s[:2])
            self.assertIn(s[3], {"strong", "soft"}, s[:2])
            for field in s[4:7]:            # headline, summary, quote
                self.assertTrue(field and field != "null", s[:2])

    def test_every_question_has_enough_voices(self):
        # A "consensus" of one or two people isn't one. Four is the floor (two launch questions have four; new ones need five).
        for t in TOPICS:
            n = sum(s[0] == t[0] for s in STANCES)
            self.assertGreaterEqual(n, 4, f"{t[0]} has only {n} positions")

    def test_every_question_has_a_category(self):
        for t in TOPICS:
            self.assertIn(t[2], {"Health", "Fitness & Diet", "Dating & Relationships", "Money & Career", "Mind & Habits"}, t[0])

    def test_no_duplicate_people(self):
        slugs = [p[0] for p in PEOPLE]
        self.assertEqual(len(slugs), len(set(slugs)))

    def test_the_app_can_read_but_never_write(self):
        self.assertEqual(len(re.findall(r"enable row level security", SQL)), 3)
        policies = re.findall(r"^create policy .*$", SQL, re.M)
        self.assertEqual(len(policies), 3)
        for p in policies:
            self.assertIn("for select", p)


class Quotes(unittest.TestCase):
    """The public archive search: scripts/load-quotes.py and supabase/quotes.sql."""

    def setUp(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("load_quotes", ROOT / "scripts" / "load-quotes.py")
        self.lq = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.lq)
        # a merged idea pooling two people; the wording is a-b's, from Episode 2 (not the first source listed)
        self.move = {"name": "Idea", "excerpt": "Exact words.", "summary": "What it means", "situations": ["feeling stuck"],
                     "people": ["a-b", "x-y"], "credited_to": "A B", "speaker_confidence": "high",
                     "sources": [{"person": "x-y", "title": "Other show", "url": "https://x.example/1", "item": "x1"},
                                 {"person": "a-b", "title": "Episode 1", "url": "https://a.example/1", "item": "a1"},
                                 {"person": "a-b", "title": "Episode 2", "url": "https://a.example/feed.mp3", "item": "a2"}]}
        self.original = {"name": "Idea", "excerpt": "Exact words.", "person": "a-b", "item": "a2", "title": "Episode 2",
                         "url": "https://a.example/feed.mp3"}

    def rows(self, *moves, links=None, originals=None, people=("a-b", "x-y")):
        names = {"a-b": "A B", "x-y": "X Y"}
        return self.lq.rows_from(list(moves), {k: names[k] for k in people}, links or {},
                                 [self.original] if originals is None else originals)

    def test_a_quote_is_pinned_to_the_person_and_episode_that_actually_said_it(self):
        [r] = self.rows(self.move, links={"a2": "https://a.example/episode-2"})
        self.assertEqual((r["person"], r["idea"], r["quote"], r["source_title"], r["source_url"]),
                         ("a-b", "Idea", "Exact words.", "Episode 2", "https://a.example/episode-2"))
        self.assertEqual(r["about"], "What it means feeling stuck")
        self.assertIsNone(r["quoting"])

    def test_the_speaker_comes_from_the_original_not_the_merged_list(self):
        theirs = {**self.original, "person": "x-y", "item": "x1", "title": "Other show", "url": "https://x.example/1"}
        [r] = self.rows({**self.move, "credited_to": "X Y"}, originals=[theirs])     # "a-b" is listed first, but the words are x-y's
        self.assertEqual((r["person"], r["source_title"]), ("x-y", "Other show"))

    def test_a_quote_that_cant_be_pinned_down_is_left_out(self):
        twin = {**self.original, "person": "x-y", "item": "x1"}
        self.assertEqual(self.rows(self.move, originals=[self.original, twin]), [])   # same wording from two people
        self.assertEqual(self.rows(self.move, originals=[]), [])                       # no original found
        self.assertEqual(self.rows(self.move, people=("x-y",)), [])                    # speaker isn't on the site

    def test_raw_audio_links_are_dropped_but_the_title_stays(self):
        [r] = self.rows(self.move)
        self.assertEqual((r["source_title"], r["source_url"]), ("Episode 2", None))

    def test_shaky_or_empty_quotes_are_left_out(self):
        self.assertEqual(self.rows({**self.move, "speaker_confidence": "low"}), [])
        blank = {**self.move, "excerpt": "  "}
        self.assertEqual(self.rows(blank, originals=[{**self.original, "excerpt": "  "}]), [])

    def test_a_guest_or_cohost_talking_is_left_out(self):
        for credit in ("Julie Piatt", "A B's wife, relayed by A B", "A B (relaying his dad)", ""):
            self.assertEqual(self.rows({**self.move, "credited_to": credit}), [], credit)
        self.assertEqual(len(self.rows({**self.move, "credited_to": "a b"})), 1)

    def test_quoting_someone_else_is_kept(self):
        [r] = self.rows({**self.move, "credited_to": "quoting Seneca"})
        self.assertEqual(r["quoting"], "quoting Seneca")

    def test_loading_opens_with_a_key_and_locks_again(self):
        key = "k" * 43
        open_sql, lock_sql = self.lq.setup_sql(key)
        self.assertIn('create policy "temp load" on quotes for insert', open_sql)
        self.assertIn(f"'x-load-key') = '{key}'", open_sql)
        self.assertIn('drop policy if exists "temp load" on quotes;', lock_sql)
        with self.assertRaises(ValueError):       # nothing that could break out of the quoted key
            self.lq.setup_sql("x'; drop table quotes; --")

    def test_the_public_can_read_quotes_but_never_write(self):
        sql = (ROOT / "supabase" / "quotes.sql").read_text()
        self.assertIn("alter table quotes enable row level security", sql)
        policies = re.findall(r"^create policy .*$", sql, re.M)
        self.assertEqual(len(policies), 1)
        self.assertIn("for select", policies[0])
        self.assertNotIn("security definer", sql.lower())


class Site(unittest.TestCase):
    def test_every_person_has_a_face(self):
        for slug, _name in PEOPLE:
            self.assertTrue((ROOT / "site" / "faces" / f"{slug}.jpg").exists(), f"no face for {slug}")

    def test_only_page_files_are_served(self):
        served = {f.suffix for f in (ROOT / "site").rglob("*") if f.is_file() and f.name != ".DS_Store"}
        self.assertLessEqual(served, {".html", ".jpg", ".png", ".svg", ".css", ".js", ".ico", ".webp"})

    def test_page_says_what_it_is_and_has_an_icon(self):
        # link previews and listings read these straight from the page
        m = re.search(r'<meta name="description" content="([^"]+)">', PAGE)
        self.assertTrue(m and 60 <= len(m.group(1)) <= 200, "description missing or the wrong length")
        self.assertRegex(PAGE, r"<title>[^<]{5,}</title>")
        for href in re.findall(r'<link rel="(?:icon|apple-touch-icon)" href="([^"]+)"', PAGE):
            self.assertTrue((ROOT / "site" / href).exists(), f"icon file missing: {href}")
        self.assertGreaterEqual(len(re.findall(r'<link rel="icon"', PAGE)), 1)

    def test_page_carries_only_the_public_key(self):
        self.assertRegex(PAGE, r'SUPABASE_KEY = "sb_publishable_')
        for bad in ("sb_secret_", "service_role", "eyJhbGciOi"):
            self.assertNotIn(bad, PAGE)


if __name__ == "__main__":
    unittest.main()
