# -*- coding: utf-8 -*-
import os, collections, json
import pymupdf

ROOT = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.join(ROOT, "source")
OUT = os.path.join(ROOT, "work", "text")
os.makedirs(OUT, exist_ok=True)

for name in ["智慧读本一", "智慧读本二"]:
    doc = pymupdf.open(os.path.join(BASE, name + ".pdf"))
    sizes = collections.Counter()
    lines = []
    for pno, page in enumerate(doc, 1):
        d = page.get_text("dict")
        for b in d["blocks"]:
            if b.get("type") != 0:
                continue
            for ln in b["lines"]:
                spans = [s for s in ln["spans"] if s["text"].strip()]
                if not spans:
                    continue
                txt = "".join(s["text"] for s in spans).strip()
                sz = round(max(s["size"] for s in spans), 1)
                sizes[sz] += len(txt)
                lines.append({"p": pno, "size": sz, "text": txt,
                              "x0": round(ln["bbox"][0], 1), "x1": round(ln["bbox"][2], 1),
                              "y0": round(ln["bbox"][1], 1)})
    print("=" * 70)
    print(name, "size histogram (chars):", sizes.most_common(15))
    body = sizes.most_common(1)[0][0]
    print("body size =", body)
    big = [l for l in lines if l["size"] >= body + 2.0 and len(l["text"]) <= 40]
    print("candidate headings =", len(big))
    for l in big[:120]:
        print("  p%-4d sz%-5.1f x%-6.1f %s" % (l["p"], l["size"], l["x0"], l["text"][:40]))
    with open(os.path.join(OUT, "lines_%s.json" % name), "w", encoding="utf-8") as f:
        json.dump({"body": body, "lines": lines}, f, ensure_ascii=False)
