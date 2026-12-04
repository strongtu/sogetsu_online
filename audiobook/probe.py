# -*- coding: utf-8 -*-
import os, sys
from pypdf import PdfReader

BASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "source")
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "text", "raw")
os.makedirs(OUT, exist_ok=True)

for name in ["智慧读本一", "智慧读本二"]:
    path = os.path.join(BASE, name + ".pdf")
    r = PdfReader(path)
    print("=" * 60)
    print(name, "pages =", len(r.pages), "meta =", r.metadata)
    texts = []
    for i, p in enumerate(r.pages):
        try:
            t = p.extract_text() or ""
        except Exception as e:
            t = ""
            print("  page", i + 1, "ERROR", e)
        texts.append(t)
    lengths = [len(t) for t in texts]
    print("  total chars =", sum(lengths), "min/max/avg per page =",
          min(lengths) if lengths else 0, max(lengths) if lengths else 0,
          round(sum(lengths) / len(lengths), 1) if lengths else 0)
    print("  empty pages =", [i + 1 for i, n in enumerate(lengths) if n < 10][:30])
    with open(os.path.join(OUT, name + ".txt"), "w", encoding="utf-8") as f:
        for i, t in enumerate(texts):
            f.write("\n\n<<<PAGE %d>>>\n" % (i + 1))
            f.write(t)
    print("  --- first 3 pages preview ---")
    for i in range(min(3, len(texts))):
        print("[p%d]" % (i + 1), repr(texts[i][:400]))
