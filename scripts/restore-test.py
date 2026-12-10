#!/usr/bin/env python3
"""Does the live database still hold what the load file would rebuild?

Brometer's database has no private or user-entered data: supabase/consensus.sql rebuilds all of it, so that file IS
the backup. This counts the people, questions and positions in the file and compares them with the live database
(read through the site's public, read-only key). Exits 1 if they differ or the database can't be reached.

Limit: it compares counts and the list of people. It does not load the file into a second database; there isn't one yet.
"""
import json, re, sys, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sql = (ROOT / "supabase" / "consensus.sql").read_text()
page = (ROOT / "site" / "index.html").read_text()
url = re.search(r'SUPABASE_URL = "([^"]+)"', page).group(1)
key = re.search(r'SUPABASE_KEY = "([^"]+)"', page).group(1)


def live(table, column):
    req = urllib.request.Request(f"{url}/rest/v1/{table}?select={column}", headers={"apikey": key})
    with urllib.request.urlopen(req, timeout=30) as r:      # an error here stops the script: never "nothing found"
        return [row[column] for row in json.loads(r.read())]


problems = []
for table, column in (("people", "slug"), ("topics", "key"), ("stances", "id")):
    in_file = len(re.findall(rf"^insert into {table}\b", sql, re.M))
    in_live = len(live(table, column))
    print(f"{table:8} load file {in_file:3}   live {in_live:3}")
    if in_file != in_live:
        problems.append(f"{table}: load file has {in_file}, live database has {in_live}")
file_people = set(re.findall(r"^insert into people values \('([^']+)'", sql, re.M))
if file_people != set(live("people", "slug")):
    problems.append("the list of people differs between the load file and the live database")
if problems:
    print("MISMATCH:\n  " + "\n  ".join(problems))
    sys.exit(1)
print("ok: the live database matches the load file")
