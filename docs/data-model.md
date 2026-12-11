# Brometer: what it stores

Brometer shows where well-known self-improvement voices lean on common questions, each backed by a
word-for-word quote. It holds no user data: nobody logs in, and visitors can only read.

## The records

| Record | What it is | What makes one unique | Today |
|---|---|---|---|
| **Person** | One expert (James Clear, Alan Watts...) | A short id from their name, e.g. `alan-watts` | 11 |
| **Question** | One question the site scores ("Should I quit drinking alcohol completely?") | A short id, e.g. `drinking` | 10 |
| **Position** | Where one person leans on one question: yes, no or on the fence; strong or soft; a short headline and one-sentence summary (written by Claude); their exact quote; and where the quote came from | The pair person + question. One person has at most one position per question | 59 |

| **Quote** | One short excerpt from a person's podcasts or writing, with a short label (written by Claude), the source it came from, and hidden matching text (Claude's summary) that is searched but never shown | A number from the library's advice file. The whole set is replaced on each load | about 18,300 |

The **score** for a question (how many lean yes, no, on the fence) is never stored. It is counted
from the positions every time, so it cannot drift out of step with them.

Each person also has a **face picture**, a file named after their id.

## Where it comes from and where it goes

1. **The library** (the separate, private coach-corpus project) holds the transcripts and essays. A
   script there reads them and records each person's positions, checking every quote word for word
   against the transcript.
2. **The load file** (`supabase/consensus.sql`, made by `supabase/mksql.py`) turns those positions
   into the database's contents. Only positions with a checked quote and medium or high confidence
   go in.
3. **The database** (John's own Supabase project) holds people, questions and positions.
4. **The site** reads the database with a public key that can read and cannot write.

The **archive search** on an expert's page has two forms. On John's Mac it reads the library
directly (search by meaning, plus a one-line summary from Claude). On the public site it searches
the quotes in the database by keyword. Quotes get into the database only through
`scripts/load-quotes.py`, and only while a temporary load rule is switched on in Supabase; the rest
of the time nothing can write to them.

Adding a person or more material happens in the library first; then the load file is rebuilt and
loaded. Loading the same person twice changes nothing.

## What must never go wrong

1. **A quote shown as someone's words must be their exact words**, from the source named beside
   it. Anything Claude wrote (headlines, summaries) is never presented as a quote.
2. **The transcripts never leave the Mac.** Only short excerpts with their sources go to the
   database. Transcripts are not copied into this project, the database or the site.
3. **The site can only read.** The key in the page must never be able to change or delete data.

## Not built yet (each is a stop-and-ask change)

Logins, saved user data, payments, or a second (test) database.
