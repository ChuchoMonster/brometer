"""Brometer on this Mac: serves the site and answers "what has <expert> said about ...?" (demo only).

  ./brometer.sh      then open http://127.0.0.1:8790

The site itself (site/) reads scores from Supabase. The archive search is laptop-only: it searches that one expert's
advice in the coach-corpus library next door (../coach-corpus, or wherever BROMETER_CORPUS points) and has Claude (Sonnet, on the claude.ai subscription via the local CLI) pick the best three and write one
third-person line about what turned up. The cards shown are the stored word-for-word excerpts, never Claude's words.
"""
import json, os, re, sys, time, traceback
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SITE = HERE / "site"   # only this folder is served; nothing else in the project is reachable from the browser
# The library of transcripts and advice lives in its own private project and is never copied into this one.
ROOT = Path(os.environ.get("BROMETER_CORPUS") or HERE.parent / "coach-corpus").resolve()
if not (ROOT / "coach" / "coach.py").exists():
    sys.exit(f"Can't find the coach-corpus library at {ROOT}. Set BROMETER_CORPUS to its folder.")
PORT = int(os.environ.get("BROMETER_PORT", "8790"))
sys.path.insert(0, str(ROOT / "coach"))
import coach  # noqa: E402

KIT = coach.Toolkit()
# The search index must line up row for row with the advice file. If the advice was re-merged and the index hasn't been
# rebuilt yet (coach/build_index.py), searching would attach the wrong quotes, so the ask box is switched off instead.
IN_SYNC = len(KIT.moves) == len(KIT.E)
NAMES = {p["slug"]: p["name"] for p in json.loads((ROOT / "people.json").read_text())}
# one expert's own advice only: ideas where they are the first/only voice and the speaker check wasn't shaky
OWN = {slug: np.array([i for i, m in enumerate(KIT.moves)
                       if m["people"][0] == slug and m.get("speaker_confidence") != "low"]) for slug in NAMES} if IN_SYNC else {}

FLOOR = 0.62   # meaning-match score below which a quote isn't really about the search (measured on real searches)
STOP = set("""what when where which while with would should could about have does this that from they them their there your
    you're much many more most some into than then been being were will just like really ever said says think thinks
    deal stop start make need want feel keep going take give good best better""".split())

SYSTEM = """You help a reader search one well-known writer/podcaster's archive. You are NOT that person: never speak as
them and don't give advice of your own. You get the reader's question and 8 excerpts from the archive.

Return:
- covered: true if the excerpts really speak to the question; false if they don't.
- topic: the subject of the question in 1 to 3 plain words, as it would follow "addressing" ("Bitcoin", "procrastination",
  "a bad boss").
- intro: ONE short plain sentence, third person, AT MOST 14 words, giving the gist of what the person says on this,
  using their first name ("Jocko says to start before you feel ready."). Leave it empty if covered is false.
- picks: the ids of up to 3 excerpts, best first. Be strict: pick an excerpt ONLY if it is about the same subject as the
  search. For "Bitcoin" that means money, investing or financial risk; an excerpt about happiness, envy or relationships
  does NOT count, however wise it is. One good pick beats three loose ones, and an empty list is the right answer when
  nothing is on the subject. There may be no excerpts at all.

Everyday words, no hype, no aphorisms. Only describe what the excerpts say."""
SCHEMA = json.dumps({"type": "object", "required": ["covered", "topic", "intro", "picks"], "properties": {
    "covered": {"type": "boolean"}, "topic": {"type": "string"}, "intro": {"type": "string"},
    "picks": {"type": "array", "maxItems": 3, "items": {"type": "integer"}}}})


def ask_expert(slug, question):
    t0 = time.time()
    idx = OWN[slug]
    v = np.asarray(next(iter(KIT.embed.query_embed([question]))), dtype=np.float32)
    sims = KIT.E[idx] @ v
    # 1) quotes that literally contain a key word from the search ("bitcoin"), 2) then the closest in meaning,
    #    but only if they clear a similarity floor: below it the "nearest" quotes are about something else entirely.
    words = [w for w in re.findall(r"[a-z0-9']{4,}", question.lower()) if w not in STOP]
    literal = [int(i) for i in idx if words and any(
        re.search(rf"\b{re.escape(w)}", (KIT.moves[int(i)]["excerpt"] + " " + KIT.moves[int(i)]["name"] + " " + KIT.moves[int(i)]["summary"]).lower())
        for w in words)]
    literal = sorted(literal, key=lambda i: -float(KIT.E[i] @ v))[:4]
    close = [int(idx[j]) for j in np.argsort(-sims)[:8] if sims[j] >= FLOOR]
    top = list(dict.fromkeys(literal + close))[:8]
    blocks = [f'<excerpt id="{n}">\nAbout: {KIT.moves[i]["name"]}. {KIT.moves[i]["summary"]}\nTheir words: "{KIT.moves[i]["excerpt"]}"\n</excerpt>'
              for n, i in enumerate(top, 1)]
    t1 = time.time()
    out = coach.claude("sonnet", SYSTEM, SCHEMA,
                       f"The person: {NAMES[slug]}\n\nFrom their archive:\n\n" + ("\n\n".join(blocks) or "(nothing close was found)") + f"\n\nThe reader is looking for:\n{question}")
    cards, seen = [], set()
    for n in out["picks"]:
        if not 1 <= n <= len(top) or n in seen:
            continue
        seen.add(n)
        m = KIT.moves[top[n - 1]]
        src = [x for x in KIT.source_list(m) if x["person"] == slug][:1]
        quoting = (m.get("credited_to") or "").strip()
        cards.append({"idea": m["name"], "quote": m["excerpt"],   # the quote is the stored word-for-word excerpt
                      "quoting": quoting if quoting.lower().startswith("quoting") else None,
                      "source": src[0] if src else None})
    first = NAMES[slug].split(" ")[0]
    if out["covered"]:
        intro = out["intro"]
    elif cards:
        intro = f"We couldn't find {first} addressing {out['topic'].strip().rstrip('.')} directly. Instead we found:"
    else:
        intro = f"We couldn't find {first} addressing {out['topic'].strip().rstrip('.')}."
    return {"covered": out["covered"], "intro": intro, "cards": cards,
            "seconds": {"search": round(t1 - t0, 1), "write": round(time.time() - t1, 1)}}


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **k):
        super().__init__(*a, directory=str(SITE), **k)

    def send_json(self, code, obj):
        body = json.dumps(obj).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def end_headers(self):
        self.send_header("Cache-Control", "no-cache")  # design is changing fast; always serve the latest files
        super().end_headers()

    def do_GET(self):
        if self.path == "/ask" and not IN_SYNC:
            return self.send_json(503, {"ok": False, "error": "Search index is being rebuilt."})
        if self.path == "/ask":
            return self.send_json(200, {"ok": True, "counts": {k: int(len(v)) for k, v in OWN.items()}})
        return super().do_GET()

    def do_POST(self):
        if self.path != "/ask":
            return self.send_json(404, {"error": "Not found."})
        try:
            body = json.loads(self.rfile.read(min(int(self.headers["Content-Length"]), 4000)))
            slug, q = body["person"], body["question"].strip()[:400]
            if not IN_SYNC:
                return self.send_json(503, {"error": "The archive search is being rebuilt. Try again in a few minutes."})
            if slug not in NAMES or len(q) < 3:
                return self.send_json(400, {"error": "Pick an expert and type a question."})
            self.send_json(200, ask_expert(slug, q))
        except BaseException as e:  # coach.claude() exits via SystemExit on a Claude error
            traceback.print_exc()
            self.send_json(500, {"error": "Couldn't get an answer just now. Try again in a moment."})

    def log_message(self, fmt, *args):
        pass


if __name__ == "__main__":
    print(f"Brometer running at http://127.0.0.1:{PORT}")
    ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
