"""Checks lessons/data/NN.json against SPEC.md. Usage: validate.py [n ...]"""
import json, re, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SLIDE = {"title": ["sub"], "question": ["text"], "text": ["bullets"], "quote": ["quote", "cite"],
         "voices": ["voices"], "compare": ["cols"], "timeline": ["events"], "task": ["steps", "minutes"], "exit": ["text"]}
SCENES = {"title", "year", "text", "quote", "voices", "compare", "question"}
KINDS = {"פתיחה", "סרטון", "הקניה", "פעילות", "דיון", "סיכום"}


def norm(s):
    return re.sub(r"[^\w]+", " ", re.sub(r"[\"'״׳“”‘’*]", "", s)).strip()


def check(n):
    errs = []
    def need(ok, msg):
        if not ok:
            errs.append(msg)
    d = json.loads((ROOT / f"lessons/data/{n:02d}.json").read_text("utf-8"))
    chapter = norm((ROOT / f"content/post{n:02d}.md").read_text("utf-8"))

    def verbatim(q, where):
        for part in re.split(r"\.\.\.|…|\[.*?\]", q):
            need(norm(part) in chapter, f"{where}: quote not found in chapter: {part[:60]}")

    def walk(o, path):
        if isinstance(o, str):
            need(o.strip() or path.endswith(".cite"), f"empty string at {path}")
            need("—" not in o and "–" not in re.sub(r"\d\s?–\s?\d", "", o), f"dash at {path}")
        elif isinstance(o, dict):
            for k, v in o.items():
                walk(v, f"{path}.{k}")
        elif isinstance(o, list):
            for i, v in enumerate(o):
                walk(v, f"{path}[{i}]")
    walk(d, "")

    t, s, a = d["teacher"], d["slides"], d["activities"]
    for k in ("title", "years", "bigQuestion", "summary", "exit", "homework"):
        need(isinstance(d[k], str), k)
    need(isinstance(d.get("studentNote", ""), str), "studentNote")  # optional
    need(d["n"] == n, "n")
    need(3 <= len(t["goals"]) <= 4, "goals 3-4")
    need(t["prep"] and 2 <= len(t["background"]) <= 4, "prep / background 2-4")
    need(sum(p["min"] for p in t["plan"]) == 45, f"plan sums to {sum(p['min'] for p in t['plan'])}, not 45")
    for p in t["plan"]:
        need(p["kind"] in KINDS, f"plan kind {p['kind']}")
        need(p["title"] and p["teacher"] and p["students"], "plan text")
        need(all(1 <= x <= len(s) for x in p["slides"]), f"plan slide ref {p['slides']}")
    need(set(range(1, len(s) + 1)) == {x for p in t["plan"] for x in p["slides"]}, "every slide must be used in plan")
    need({"סרטון", "פעילות", "דיון", "סיכום"} <= {p["kind"] for p in t["plan"]}, "plan needs video, activity, discussion, close")
    need(t["extension"]["title"] and t["extension"]["text"] and t["counterView"], "extension/counterView")
    need(len(t["factVsView"]) >= 2 and all(x["fact"] and x["view"] for x in t["factVsView"]), "factVsView >=2")
    need(len(t["sensitive"]) >= 2 and all(x["situation"] and x["response"] for x in t["sensitive"]), "sensitive >=2")
    need(t["differentiation"]["support"] and t["differentiation"]["challenge"], "differentiation")
    need(len(t["rubric"]) >= 3 and all(x["criterion"] and x["full"] and x["partial"] for x in t["rubric"]), "rubric >=3")

    need(9 <= len(s) <= 12, f"{len(s)} slides, want 9-12")
    need(s[0]["type"] == "title" and s[-1]["type"] == "exit", "first slide title, last slide exit")
    for i, x in enumerate(s, 1):
        need(x["type"] in SLIDE, f"slide {i} type")
        for k in ["title", "notes"] + SLIDE.get(x["type"], []):
            need(x.get(k), f"slide {i} missing {k}")
        if x["type"] == "text":
            need(2 <= len(x["bullets"]) <= 4 and all(len(b.split()) <= 14 for b in x["bullets"]), f"slide {i} bullets")
        if x["type"] == "voices":
            need([v["lane"] for v in x["voices"]] == ["sec", "trad", "rel"] and all(v["name"] and v["line"] for v in x["voices"]), f"slide {i} voices")
        if x["type"] == "compare":
            need(len(x["cols"]) == 2 and all(c["head"] and 2 <= len(c["points"]) <= 4 for c in x["cols"]), f"slide {i} cols")
        if x["type"] == "timeline":
            need(3 <= len(x["events"]) <= 6 and all(e["year"] and e["text"] for e in x["events"]), f"slide {i} events")
        if x["type"] == "task":
            need(2 <= len(x["steps"]) <= 5, f"slide {i} steps")
        if x["type"] == "quote":
            verbatim(x["quote"], f"slide {i}")

    sc = d["video"]["scenes"]
    need(d["video"]["title"] and 7 <= len(sc) <= 10, "video title / 7-10 scenes")
    need(sc[0]["kind"] == "title" and sc[-1]["kind"] == "question", "video opens with title, ends with question")
    words = sum(len(x["voice"].split()) for x in sc)
    need(220 <= words <= 310, f"narration {words} words, want 220-310")
    for i, x in enumerate(sc, 1):
        need(x["kind"] in SCENES and x["head"] and x["voice"], f"scene {i}")
        need(len(x["lines"]) <= 3, f"scene {i} lines")
        if x["kind"] == "quote":
            need(x.get("cite"), f"scene {i} cite")
            verbatim(" ".join(x["lines"]), f"scene {i}")
        else:
            lim = 14 if x["kind"] in ("voices", "compare") else 9
            need(all(len(l.split()) <= lim for l in x["lines"]), f"scene {i} line too long")
        need(x["kind"] != "voices" or (len(x["lines"]) == 3 and all(":" in l for l in x["lines"])), f"scene {i} voices")
        need(x["kind"] != "compare" or len(x["lines"]) == 2, f"scene {i} compare")

    verbatim(d["source"]["text"], "source")
    need(d["source"]["who"] and d["source"]["cite"] and d["source"]["intro"] and len(d["source"]["questions"]) >= 3, "source")
    need(all(q["q"] and q["a"] for q in d["source"]["questions"]), "source q/a")
    need(6 <= len(a["quiz"]) <= 8, "quiz 6-8")
    for i, q in enumerate(a["quiz"], 1):
        need(len(set(q["options"])) == 4 and q["correct"] in range(4) and q["why"], f"quiz {i}")
    need(len({q["correct"] for q in a["quiz"]}) >= 3, "quiz: spread correct answers over positions")
    b = a["sort"]
    need(2 <= len(b["buckets"]) <= 3 and len(b["items"]) >= 6, "sort")
    need({x["bucket"] for x in b["items"]} == set(range(len(b["buckets"]))) and all(x["why"] for x in b["items"]), "sort buckets")
    ys = [int(re.search(r"\d{4}", x["year"]).group()) for x in a["order"]["items"]]
    need(5 <= len(ys) <= 7 and all(p < q for p, q in zip(ys, ys[1:])), f"order: 5-7 items, strictly rising years {ys}")
    m = a["match"]["pairs"]
    need(5 <= len(m) <= 7 and len({p["a"] for p in m}) == len({p["b"] for p in m}) == len(m), "match 5-7")
    need(len(a["dilemma"]["options"]) >= 2 and a["dilemma"]["question"], "dilemma")
    c = d["classActivity"]
    need(10 <= c["minutes"] <= 20 and len(c["instructions"]) >= 3 and len(c["cards"]) >= 3 and c["debrief"] and c["groups"], "classActivity")
    need(4 <= len(d["worksheet"]) <= 6 and all(w["q"] and w["a"] and w["lines"] for w in d["worksheet"]), "worksheet 4-6")
    need(5 <= len(d["glossary"]) <= 8, "glossary 5-8")
    need(d["sources"], "sources")
    return errs


bad = 0
for n in [int(x) for x in sys.argv[1:]] or range(1, 15):
    try:
        e = check(n)
    except Exception as ex:
        e = [f"{type(ex).__name__}: {ex}"]
    print(f"{n:02d}", "OK" if not e else "\n   " + "\n   ".join(e))
    bad += bool(e)
sys.exit(bool(bad))
