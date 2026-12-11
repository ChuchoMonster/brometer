"""Write the Supabase load files from the positions recorded in the coach-corpus library (stances/stances_v2.jsonl there).

  <watts venv python> -I supabase/mksql.py              -> supabase/consensus.sql (full rebuild: drops and recreates the tables)
  <watts venv python> -I supabase/mksql.py alan-watts   -> also supabase/add-alan-watts.sql (adds just that person; nothing dropped)

The library is ../coach-corpus, or wherever BROMETER_CORPUS points. Its stances.py does the reading and scoring.

Only stances with a word-for-word checked quote and medium/high confidence are loaded, and only questions that at
least MIN_VOICES people have such a stance on.
"""
import json, os, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CORPUS = Path(os.environ.get("BROMETER_CORPUS") or ROOT.parent / "coach-corpus").resolve()
if not (CORPUS / "stances.py").exists():
    sys.exit(f"Can't find the coach-corpus library at {CORPUS}. Set BROMETER_CORPUS to its folder.")
sys.path.insert(0, str(CORPUS))
import stances as S  # noqa: E402

MIN_VOICES = 5                      # a question goes on the site only if at least this many people have a usable position
GRANDFATHERED = {"cold-plunge", "porn"}   # on the site since launch with 4 voices each; kept
# Scored but held back: "do both" was filed as no for some people and on-the-fence for others, so the tally misleads.
HOLD = {"weights-vs-cardio"}
CAT = {"drinking": "Health", "cold-plunge": "Health", "porn": "Health", "fasting": "Fitness & Diet",
       "dating-apps": "Dating & Relationships", "college": "Money & Career", "start-business": "Money & Career",
       "morning-routine": "Mind & Habits", "social-media": "Mind & Habits", "therapy": "Mind & Habits",
       "creatine": "Fitness & Diet", "testosterone": "Health", "bitcoin": "Money & Career"}
CAT |= {k: "Health" for k in "sleep caffeine weed psychedelics sauna supplements wearables sugar".split()}
CAT |= {k: "Fitness & Diet" for k in
        "weights-vs-cardio daily-workout low-carb plant-based calories protein marathon train-through-pain".split()}
CAT |= {k: "Dating & Relationships" for k in
        "marriage kids kids-young cohabit stay-single toxic-family outgrown-friends first-move ex".split()}
CAT |= {k: "Money & Career" for k in """buy-house index-funds stock-picking passion pay-vs-enjoy remote-work big-city
        grad-school long-hours side-hustle job-hop retire-early experiences-vs-saving lending""".split()}
CAT |= {k: "Mind & Habits" for k in """meditation journaling big-goals reading news video-games smartphone religion death
        others-opinions gut-vs-data""".split()}
COLS = "topic, person, lean, strength, headline, position, quote, source_title, source_url, source_date"
HEAD = """-- Consensus scores: paste this whole file into Supabase > SQL Editor > New query, then Run.
-- Safe to re-run: it drops and recreates its own three tables and view.
drop view if exists topic_scores;
drop table if exists stances, topics, people;

create table people (slug text primary key, name text not null);
create table topics (key text primary key, question text not null, category text not null, sort int not null);
create table stances (
  id bigint generated always as identity primary key,
  topic text not null references topics(key),
  person text not null references people(slug),
  lean text not null check (lean in ('yes','no','split')),
  strength text not null check (strength in ('strong','soft')),
  headline text not null,      -- short summary written by Claude, NOT their words
  position text not null,      -- one-sentence summary written by Claude, NOT their words
  quote text not null,         -- their exact words, checked against the transcript
  source_title text, source_url text, source_date text,
  unique (topic, person)
);

create view topic_scores with (security_invoker = true) as
select t.key, t.question, t.category, t.sort,
       count(s.id) as weighed_in,
       count(*) filter (where s.lean = 'yes') as lean_yes,
       count(*) filter (where s.lean = 'no') as lean_no,
       count(*) filter (where s.lean = 'split') as split
from topics t left join stances s on s.topic = t.key
group by t.key;

-- Anyone with the app's public key can READ; nobody can write through the app.
alter table people enable row level security;
alter table topics enable row level security;
alter table stances enable row level security;
create policy "public read" on people for select using (true);
create policy "public read" on topics for select using (true);
create policy "public read" on stances for select using (true);
"""


def q(v):
    return "null" if v is None else "'" + str(v).replace("'", "''") + "'"


def stance_values(d):
    s = d["source"] or {}
    date = s.get("date")
    if date in ("0000", "None", ""):   # unknown date placeholders in the Watts collection
        date = None
    return ", ".join(q(x) for x in (d["q"], d["person"], d["stance"], d["strength"], d["headline"], d["position"],
                                    d["quote"], s.get("title"), s.get("url"), date))


latest = {}
for l in open(S.OUT):
    d = json.loads(l)
    if "error" not in d:
        latest[(d["q"], d["person"])] = d
usable = [d for d in latest.values() if d["stance"] != "not_addressed" and d["confidence"] != "low" and d["quote_checked"]]
voices = {}
for d in usable:
    voices[d["q"]] = voices.get(d["q"], 0) + 1
missing = [k for k, _, _ in S.QUESTIONS if k not in CAT]
if missing:
    sys.exit(f"No category set for: {', '.join(missing)}. Add them to CAT.")
DROP = {k for k, _, _ in S.QUESTIONS if voices.get(k, 0) < MIN_VOICES and k not in GRANDFATHERED} | HOLD
keep = [d for d in usable if d["q"] not in DROP]
people = S.load_people()

out = [HEAD]
out += [f"insert into people values ({q(slug)}, {q(name)});" for slug, name in people]
out += [f"insert into topics values ({q(k)}, {q(question)}, {q(CAT[k])}, {i});"
        for i, (k, question, _) in enumerate(S.QUESTIONS) if k not in DROP]
out += [f"insert into stances ({COLS}) values ({stance_values(d)});" for d in keep]
(ROOT / "supabase/consensus.sql").write_text("\n".join(out) + "\n")
print(len(people), "people;", len(S.QUESTIONS) - len(DROP), "questions;", len(keep), "stances")
print("left off (held back, or fewer than", MIN_VOICES, "voices):", ", ".join(f"{k} {voices.get(k, 0)}" for k in sorted(DROP, key=lambda k: -voices.get(k, 0))))

for slug in sys.argv[1:]:
    name = dict(people)[slug]
    mine = [d for d in keep if d["person"] == slug]
    add = [f"-- Adds {name} to the live Brometer data: paste into Supabase > SQL Editor > New query, then Run.",
           "-- Nothing is dropped or changed for anyone else. Safe to run twice.",
           f"insert into people values ({q(slug)}, {q(name)}) on conflict (slug) do nothing;"]
    add += [f"insert into stances ({COLS}) values ({stance_values(d)}) on conflict (topic, person) do nothing;" for d in mine]
    (ROOT / f"supabase/add-{slug}.sql").write_text("\n".join(add) + "\n")
    print(f"add-{slug}.sql: {len(mine)} stances")
