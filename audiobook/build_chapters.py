# -*- coding: utf-8 -*-
"""Rebuild clean paragraphs from PDF line geometry, detect article/section headings,
and plan listenable mp3 units (roughly <= 18 min each)."""
import os, json, re, collections

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "text")
os.makedirs(OUT, exist_ok=True)

TITLE_MIN = 20.0          # font size of a top-level article title
SEC_MIN = 13.5            # >= this and < TITLE_MIN -> section heading
MAX_CHARS = 4200          # ~17-19 min of Mandarin speech per mp3
HARD_MAX = 6200           # never exceed this for one mp3
TAIL_MIN = 1000           # merge a tiny trailing unit into the previous one

CN = re.compile(r"[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef]")
MAIN_SEC = re.compile(r"^\s*(?:第[一二三四五六七八九十百]+[章节篇]|[一二三四五六七八九十]+[、·．.]|【[^】]+】)")
PAGE_NUM = re.compile(r"^\s*[-–—]?\s*\d{1,3}\s*[-–—]?\s*$")


def clean(s):
    s = s.replace("\u00a0", " ").replace("\t", " ")
    s = re.sub(r"(?<=[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])\s+(?=[\u4e00-\u9fff\u3000-\u303f\uff00-\uffef])", "", s)
    return re.sub(r"\s+", " ", s).strip()


def join_lines(a, b):
    if not a:
        return b
    if CN.search(a[-1]) and CN.search(b[0]):
        return a + b
    if a[-1].isalnum() and b[0].isalnum():
        return a + " " + b
    return a + b


def load(name):
    d = json.load(open(os.path.join(OUT, "lines_%s.json" % name), encoding="utf-8"))
    by_page = collections.defaultdict(list)
    for l in d["lines"]:
        by_page[l["p"]].append(l)
    for p in by_page:
        by_page[p].sort(key=lambda l: (round(l["y0"], 1), l["x0"]))
    return by_page


def merge_title_row(rows):
    parts, base_y = [], None
    for l in rows:
        if base_y is None or abs(l["y0"] - base_y) < 4:
            parts.append(l["text"].strip())
            if base_y is None:
                base_y = l["y0"]
        else:
            break
    return clean("".join(parts)) if parts else ""


def is_title(t):
    if not t or len(t) > 60:
        return False
    if any(k in t for k in ["资料合集", "内部资料", "个人学习使用", "目录"]):
        return False
    return not PAGE_NUM.match(t)


def analyze(name):
    by_page = load(name)
    pages = {}
    for p, rows in by_page.items():
        body_x = [r["x0"] for r in rows if r["size"] <= SEC_MIN and len(r["text"]) > 8]
        c = collections.Counter(round(x) for x in body_x).most_common(1)
        pages[p] = {"rows": rows, "base": c[0][0] if c else 79}

    # locate the first real article title -> skip cover + TOC pages before it
    start_page = None
    for p in sorted(by_page):
        if p <= 1:
            continue
        for l in pages[p]["rows"]:
            if l["size"] >= TITLE_MIN and is_title(clean(l["text"])):
                start_page = p
                break
        if start_page:
            break

    events, cur_para, cur_page = [], "", None

    def flush():
        nonlocal cur_para
        t = clean(cur_para)
        cur_para = ""
        if t and not PAGE_NUM.match(t) and len(t) > 1:
            events.append({"type": "para", "text": t, "page": cur_page})

    for p in sorted(by_page):
        if p < start_page:
            continue
        rows, base = pages[p]["rows"], pages[p]["base"]
        i = 0
        while i < len(rows):
            l = rows[i]
            t = clean(l["text"])
            if not t or PAGE_NUM.match(t):
                i += 1
                continue
            if l["size"] >= TITLE_MIN:
                merged = merge_title_row(rows[i:])
                if not is_title(merged):
                    i += 1
                    continue
                flush()
                if not (events and events[-1]["type"] == "chapter" and events[-1]["page"] == p):
                    events.append({"type": "chapter", "text": merged, "page": p})
                j, y0 = i + 1, l["y0"]
                while j < len(rows) and rows[j]["size"] >= TITLE_MIN and abs(rows[j]["y0"] - y0) < 4:
                    j += 1
                i = j
                continue
            if l["size"] >= SEC_MIN:
                flush()
                if is_title(t):
                    level = 1 if (l["x0"] > 150 or MAIN_SEC.match(t)) else 2
                    events.append({"type": "section", "text": t, "page": p, "level": level})
                i += 1
                continue
            if l["x0"] >= base + 12 and cur_para:
                flush()
            cur_page = p
            cur_para = join_lines(cur_para, t)
            i += 1
        # 段落跨页继续。新段只由缩进、标题或小节触发，不在换页处截断。
    flush()
    return events


def group_chapters(events):
    chapters, cur = [], None
    for e in events:
        if e["type"] == "chapter":
            cur = {"title": e["text"], "page": e["page"], "items": []}
            chapters.append(cur)
        elif cur is not None:
            cur["items"].append(e)
    return chapters


def split_units(ch):
    items = ch["items"]
    blocks, cur = [], {"label": "", "texts": [], "chars": 0}
    for e in items:
        if e["type"] == "section" and e.get("level") == 1:
            if cur["texts"]:
                blocks.append(cur)
            cur = {"label": clean(e["text"]), "texts": [e["text"]], "chars": len(e["text"])}
        else:
            cur["texts"].append(e["text"])
            cur["chars"] += len(e["text"])
    if cur["texts"]:
        blocks.append(cur)
    if not blocks:
        return []

    units = []

    def emit(label, parts, nchars):
        if parts:
            units.append({"label": label, "parts": parts, "chars": nchars})

    buf = {"label": "", "parts": [], "chars": 0}
    for b in blocks:
        if b["chars"] > HARD_MAX:
            emit(buf["label"], buf["parts"], buf["chars"]); buf = {"label": "", "parts": [], "chars": 0}
            part, pchars = [], 0
            for s in b["texts"]:
                if pchars + len(s) > MAX_CHARS and part:
                    emit(b["label"], part, pchars); part, pchars = [], 0
                part.append(s); pchars += len(s)
            emit(b["label"], part, pchars)
            continue
        if buf["chars"] + b["chars"] > MAX_CHARS and buf["parts"]:
            emit(buf["label"], buf["parts"], buf["chars"])
            buf = {"label": "", "parts": [], "chars": 0}
        if not buf["parts"]:
            buf["label"] = b["label"]
        buf["parts"].extend(b["texts"]); buf["chars"] += b["chars"]
    emit(buf["label"], buf["parts"], buf["chars"])

    # absorb a tiny trailing fragment
    if len(units) > 1 and units[-1]["chars"] < TAIL_MIN and units[-2]["chars"] + units[-1]["chars"] <= HARD_MAX:
        last = units.pop()
        units[-1]["parts"].extend(last["parts"])
        units[-1]["chars"] += last["chars"]
    return units


def safe(s):
    return re.sub(r"[\\/:*?\"<>|\r\n]+", "", s).strip()


result = {}
for name in ["智慧读本一", "智慧读本二"]:
    chapters = group_chapters(analyze(name))
    out = []
    n = 0
    for ch in chapters:
        units = split_units(ch)
        parts = []
        for u in units:
            n += 1
            title = safe(ch["title"])[:28]
            suffix = ("_第%d段" % (len(parts) + 1)) if len(units) > 1 else ""
            fname = "%03d_%s%s.mp3" % (n, title, suffix)
            parts.append({"index": n, "file": fname, "chapter": ch["title"],
                          "part": len(parts) + 1, "parts_total": len(units),
                          "label": u["label"], "chars": u["chars"],
                          "text": "\n".join(u["parts"])})
        out.append({"title": ch["title"], "page": ch["page"], "units": parts})
    result[name] = out
    print("=" * 72)
    print(name, "chapters =", len(out), "mp3 =", n,
          "total chars =", sum(u["chars"] for c in out for u in c["units"]))
    for c in out:
        print("%3d. p%-4d %-30s %6d chars -> %d mp3  [%s]" %
              (c["units"][0]["index"], c["page"], c["title"][:28],
               sum(u["chars"] for u in c["units"]), len(c["units"]),
               ", ".join(str(u["chars"]) for u in c["units"])))
    print("  sample:", repr(out[0]["units"][0]["text"][:180]))

with open(os.path.join(OUT, "chapters.json"), "w", encoding="utf-8") as f:
    json.dump(result, f, ensure_ascii=False, indent=1)
print("\nsaved chapters.json")
