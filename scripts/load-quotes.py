#!/usr/bin/env python3
"""Load each expert's quotes from the library into Supabase for the public archive search.

The site's public key can only read, so loading takes three steps:

  1. python3 scripts/load-quotes.py --setup     makes a one-time load key (saved in .load-key, never committed) and
                                                writes two files next to it: .load-1-open.sql and .load-2-lock.sql
  2. Paste .load-1-open.sql into Supabase > SQL Editor and run it. It (re)creates the empty quotes table from
     supabase/quotes.sql and adds a temporary rule that accepts new rows carrying the load key.
     Then: python3 scripts/load-quotes.py       (or --dry-run to just count)
  3. Paste .load-2-lock.sql and run it. That removes the temporary rule; this script is refused from then on.

Reads ../coach-corpus (or BROMETER_CORPUS). Only short excerpts and their sources are sent, never transcripts.
"""
import json, os, re, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_AUDIO = re.compile(r"\.mp3|\.m4a|podtrac|megaphone\.fm|redcircle|traffic\.|/stream|pdst\.fm|playlist\.|chrt\.fm|arttrk", re.I)


def rows_from(moves, people, links, originals):
    """One row per quote, attributed to whoever actually said it.

    A merged idea can pool several people and episodes, and its excerpt is the wording of just one of them. So the
    speaker and the source are looked up from the original, un-merged record with that exact wording (originals),
    never guessed from the merged lists. A quote whose original can't be pinned to one person and one source is left out.

    people maps each short id to the person's name. An episode's owner isn't always the one talking, so a quote is
    kept only when it is credited to that person by name, or marked as them "quoting ..." someone (shown as such).
    Anything else (a co-host, a guest, "relaying his dad") is left out.
    """
    where = {}
    for o in originals:
        where.setdefault((o["name"], o["excerpt"]), set()).add((o["person"], o["item"], o["title"], o.get("url")))
    out = []
    for i, m in enumerate(moves):
        found = where.get((m["name"], m.get("excerpt", "")), set())
        if len(found) != 1 or m.get("speaker_confidence") == "low" or not m.get("excerpt", "").strip():
            continue
        (person, item, title, url), = found
        if person not in people:
            continue
        url = links.get(item) or url
        if url and (RAW_AUDIO.search(url) or re.search(r"/podcast/?$", url)):
            url = None      # raw audio file or show homepage: show the title without a link
        quoting = (m.get("credited_to") or "").strip()
        if quoting.lower() != people[person].lower() and not quoting.lower().startswith("quoting"):
            continue
        out.append({"id": i, "person": person, "idea": m["name"], "quote": m["excerpt"],
                    "about": " ".join([m.get("summary") or ""] + list(m.get("situations") or [])),
                    "quoting": quoting if quoting.lower().startswith("quoting") else None,
                    "source_title": title, "source_url": url})
    return out


def setup_sql(key):
    """The two pastes around a load: open (table + temporary key-checked insert rule) and lock (remove the rule)."""
    if not re.fullmatch(r"[A-Za-z0-9_-]{30,}", key):
        raise ValueError("load key must be a long random token")
    open_sql = (ROOT / "supabase" / "quotes.sql").read_text() + f"""
-- TEMPORARY, for one load only. Removed again by the lock paste.
create policy "temp load" on quotes for insert
  with check ((current_setting('request.headers', true)::json ->> 'x-load-key') = '{key}');
"""
    return open_sql, 'drop policy if exists "temp load" on quotes;\n'


def setup():
    import secrets
    key = secrets.token_urlsafe(32)
    open_sql, lock_sql = setup_sql(key)
    for name, text in ((".load-key", key), (".load-1-open.sql", open_sql), (".load-2-lock.sql", lock_sql)):
        f = ROOT / name
        f.write_text(text)
        f.chmod(0o600)
    print("Wrote .load-key, .load-1-open.sql and .load-2-lock.sql (none of them are committed).")


def main():
    corpus = Path(os.environ.get("BROMETER_CORPUS") or ROOT.parent / "coach-corpus").resolve()
    if not (corpus / "merged" / "moves_merged.jsonl").exists():
        sys.exit(f"Can't find the coach-corpus library at {corpus}. Set BROMETER_CORPUS to its folder.")
    moves = [json.loads(l) for l in open(corpus / "merged" / "moves_merged.jsonl")]
    people = {p["slug"]: p["name"] for p in json.loads((corpus / "people.json").read_text())}
    lf = corpus / "lists" / "_work" / "episode_links.json"
    links = {k: v for k, v in json.loads(lf.read_text()).items() if v} if lf.exists() else {}
    originals = json.loads((corpus / "merged" / "all_moves.json").read_text())
    rows = rows_from(moves, people, links, originals)
    print(f"{len(moves) - len(rows)} of {len(moves)} left out (shaky speaker, someone else talking, or the exact speaker and source couldn't be pinned down)")
    per = {}
    for r in rows:
        per[r["person"]] = per.get(r["person"], 0) + 1
    print(f"{len(rows)} quotes:", ", ".join(f"{k} {v}" for k, v in sorted(per.items())))
    if "--dry-run" in sys.argv:
        return
    kf = ROOT / ".load-key"
    key = os.environ.get("BROMETER_LOAD_KEY") or (kf.read_text().strip() if kf.exists() else "")
    if not key:
        sys.exit("No load key. Run with --setup first (see the top of this file).")
    page = (ROOT / "site" / "index.html").read_text()
    url = re.search(r'SUPABASE_URL = "([^"]+)"', page).group(1)
    pub = re.search(r'SUPABASE_KEY = "([^"]+)"', page).group(1)
    for a in range(0, len(rows), 500):
        req = urllib.request.Request(f"{url}/rest/v1/quotes", data=json.dumps(rows[a:a + 500]).encode(), method="POST",
                                     headers={"apikey": pub, "Content-Type": "application/json", "Prefer": "return=minimal",
                                              "x-load-key": key})
        try:
            urllib.request.urlopen(req, timeout=120)
        except urllib.error.HTTPError as e:     # stop at the first refusal; never report a partial load as done
            sys.exit(f"Refused at row {a}: {e.code} {e.read().decode()[:300]}")
        print(f"  loaded {min(a + 500, len(rows))}/{len(rows)}", flush=True)
    print("done")


if __name__ == "__main__":
    setup() if "--setup" in sys.argv else main()
