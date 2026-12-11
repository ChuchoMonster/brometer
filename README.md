# Brometer

A barometer for bros: where well-known self-improvement voices lean on common questions, each backed
by a word-for-word quote.

## Run it on this Mac

    ./brometer.sh

Opens http://127.0.0.1:8790. The scores come from Supabase. The archive search on each expert's page
works only here, because it reads the private library in `../coach-corpus`.

## What's where

- `site/`: the site itself (one page plus the face pictures). The only folder that gets served.
- `server.py`: serves `site/` on the Mac and runs the archive search.
- `supabase/consensus.sql`: rebuilds the whole database.
- `supabase/mksql.py`: writes that file from the positions recorded in the library.
- `docs/data-model.md`: what the database holds.
- `supabase/quotes.sql` + `scripts/load-quotes.py`: the public archive search (its table, and loading the quotes).
  Loading is three steps (open, load, lock), written at the top of `scripts/load-quotes.py`.
- `scripts/check.sh`: every check, run before each push and again on GitHub.
- `scripts/restore-test.py`: confirms the live database matches the load file.

## Adding a person, or more material for someone

In the library (`../coach-corpus`):
1. Add the person or the new episodes and essays, and run the overnight processing there.
2. Run `stances.py` there. It records where each person leans, and skips pairs already done.

Then here, on a branch:
3. `<watts venv python> -I supabase/mksql.py` rebuilds `consensus.sql`, the one file that holds everything.
4. Add `site/faces/<person-id>.jpg` for a new person.
5. Paste `consensus.sql` into Supabase > SQL Editor and run it. It replaces the whole database with the new
   version, and is safe to run twice.
6. `./scripts/check.sh`, then `python3 scripts/restore-test.py` to confirm the database took it.

A question appears on the site only when at least five people have a checked quote on it, so adding a person can
bring new questions with them.
