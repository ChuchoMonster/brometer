#!/usr/bin/env python3
"""Load each expert's quotes from the library into Supabase for the public archive search.

  BROMETER_LOAD_KEY=<key> python3 scripts/load-quotes.py           load everything (replaces nothing: the table must be empty)
  python3 scripts/load-quotes.py --dry-run                         just count what would be loaded

The site's public key can only read. Loading works only while a temporary "load" rule is switched on in Supabase
(a one-off rule that accepts rows carrying the load key); once it is removed again, this script is refused.
Reads ../coach-corpus (or BROMETER_CORPUS). Only short excerpts and their sources are sent, never transcripts.
"""
import json, os, re, sys, urllib.error, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW_AUDIO = re.compile(r"\.mp3|\.m4a|podtrac|megaphone\.fm|redcircle|traffic\.|/stream|pdst\.fm|playlist\.|chrt\.fm|arttrk", re.I)


def rows_from(moves, people, links):
    """One row per quote where the person is the first voice and the speaker check wasn't shaky (same rule as server.py)."""
    out = []
    for i, m in enumerate(moves):
        person = m["people"][0]
        if person not in people or m.get("speaker_confidence") == "low" or not m.get("excerpt", "").strip():
            continue
        title = url = None
        for s in m.get("sources", []):
            if s["person"] == person:
                title, url = s["title"], links.get(s.get("item")) or s.get("url")
                if url and (RAW_AUDIO.search(url) or re.search(r"/podcast/?$", url)):
                    url = None      # raw audio file or show homepage: show the title without a link
                break
        quoting = (m.get("credited_to") or "").strip()
        out.append({"id": i, "person": person, "idea": m["name"], "quote": m["excerpt"],
                    "about": " ".join([m.get("summary") or ""] + list(m.get("situations") or [])),
                    "quoting": quoting if quoting.lower().startswith("quoting") else None,
                    "source_title": title, "source_url": url})
    return out


def main():
    corpus = Path(os.environ.get("BROMETER_CORPUS") or ROOT.parent / "coach-corpus").resolve()
    if not (corpus / "merged" / "moves_merged.jsonl").exists():
        sys.exit(f"Can't find the coach-corpus library at {corpus}. Set BROMETER_CORPUS to its folder.")
    moves = [json.loads(l) for l in open(corpus / "merged" / "moves_merged.jsonl")]
    people = {p["slug"] for p in json.loads((corpus / "people.json").read_text())}
    lf = corpus / "lists" / "_work" / "episode_links.json"
    links = {k: v for k, v in json.loads(lf.read_text()).items() if v} if lf.exists() else {}
    rows = rows_from(moves, people, links)
    per = {}
    for r in rows:
        per[r["person"]] = per.get(r["person"], 0) + 1
    print(f"{len(rows)} quotes:", ", ".join(f"{k} {v}" for k, v in sorted(per.items())))
    if "--dry-run" in sys.argv:
        return
    key = os.environ.get("BROMETER_LOAD_KEY") or sys.exit("Set BROMETER_LOAD_KEY (the temporary load key).")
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
    main()
