# -*- coding: utf-8 -*-
import os, json, collections
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "text")
for name in ["智慧读本一", "智慧读本二"]:
    d = json.load(open(os.path.join(OUT, "lines_%s.json" % name), encoding="utf-8"))
    lines = d["lines"]
    print("=" * 80)
    print(name, "ALL heading-ish lines (size>=13.5, len<=46)")
    for l in lines:
        if l["size"] >= 13.5 and len(l["text"].strip()) <= 46:
            print("  p%-4d sz%-5.1f x0=%-6.1f | %s" % (l["p"], l["size"], l["x0"], l["text"].strip()))
    c = collections.Counter(l["text"].strip() for l in lines if len(l["text"].strip()) <= 30)
    print("  --- repeated short lines (possible header/footer) ---")
    for t, n in c.most_common(15):
        if n >= 3:
            print("   %4d %s" % (n, repr(t)))
