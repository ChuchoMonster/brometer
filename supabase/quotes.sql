-- The public archive search: paste this whole file into Supabase > SQL Editor > New query, then Run.
-- Safe to re-run: it drops and recreates only its own table, view and function. It does not touch the scores.
-- The quotes themselves are loaded afterwards by scripts/load-quotes.py (they are too many to paste).
drop function if exists search_quotes(text, text);
drop view if exists quote_counts;
drop table if exists quotes;

create table quotes (
  id bigint primary key,
  person text not null,          -- same short id as people.slug (no hard link, so the scores file can still be re-run)
  idea text not null,            -- short label written by Claude, NOT their words
  quote text not null,           -- their exact words, checked against the transcript
  about text not null default '',-- Claude's one-line summary and the situations it fits: used for matching, never shown
  quoting text,                  -- set when they are quoting someone else
  source_title text, source_url text,
  search tsvector generated always as (
    setweight(to_tsvector('english', idea), 'A') || setweight(to_tsvector('english', quote), 'B') ||
    setweight(to_tsvector('english', about), 'C')) stored
);
create index quotes_search on quotes using gin (search);
create index quotes_person on quotes (person);

create view quote_counts with (security_invoker = true) as
select person, count(*) as quotes from quotes group by person;

-- Up to three quotes from one person, best match first. A quote must contain EVERY meaningful word of the search
-- (after dropping words like "how", "do", "the"): loose matches on a single common word were worse than no result.
-- plainto_tsquery reads the search as plain words, so punctuation and operators in it do nothing.
create function search_quotes(p_person text, p_query text)
returns table (idea text, quote text, quoting text, source_title text, source_url text)
language sql stable security invoker set search_path = public as $$
  with q as (select plainto_tsquery('english', left(p_query, 400)) as words)
  select quotes.idea, quotes.quote, quotes.quoting, quotes.source_title, quotes.source_url
  from quotes, q
  where quotes.person = p_person and q.words::text <> '' and quotes.search @@ q.words
  order by ts_rank(quotes.search, q.words) desc, quotes.id
  limit 3;
$$;

-- Anyone with the app's public key can READ; nobody can write through the app.
alter table quotes enable row level security;
create policy "public read" on quotes for select using (true);
