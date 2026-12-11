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
        self.move = {"name": "Idea", "excerpt": "Exact words.", "summary": "What it means", "situations": ["feeling stuck"],
                     "people": ["a-b"], "credited_to": "A B", "speaker_confidence": "high",
                     "sources": [{"person": "x-y", "title": "Other show", "url": "https://x.example/1", "item": "x1"},
                                 {"person": "a-b", "title": "Episode 1", "url": "https://a.example/feed.mp3", "item": "a1"}]}

    def rows(self, *moves, links=None):
        return self.lq.rows_from(list(moves), {"a-b"}, links or {})

    def test_a_quote_becomes_one_row_with_its_own_source(self):
        [r] = self.rows(self.move, links={"a1": "https://a.example/episode-1"})
        self.assertEqual((r["person"], r["idea"], r["quote"], r["source_title"], r["source_url"]),
                         ("a-b", "Idea", "Exact words.", "Episode 1", "https://a.example/episode-1"))
        self.assertEqual(r["about"], "What it means feeling stuck")
        self.assertIsNone(r["quoting"])

    def test_raw_audio_links_are_dropped_but_the_title_stays(self):
        [r] = self.rows(self.move)
        self.assertEqual((r["source_title"], r["source_url"]), ("Episode 1", None))

    def test_shaky_or_second_hand_quotes_are_left_out(self):
        self.assertEqual(self.rows({**self.move, "speaker_confidence": "low"}), [])
        self.assertEqual(self.rows({**self.move, "people": ["x-y", "a-b"]}), [])
        self.assertEqual(self.rows({**self.move, "excerpt": "  "}), [])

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

    def test_page_carries_only_the_public_key(self):
        self.assertRegex(PAGE, r'SUPABASE_KEY = "sb_publishable_')
        for bad in ("sb_secret_", "service_role", "eyJhbGciOi"):
            self.assertNotIn(bad, PAGE)


if __name__ == "__main__":
    unittest.main()
