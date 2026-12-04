# -*- coding: utf-8 -*-
import os, json, collections

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "work", "text")

# 1) check overlap between the two books
texts = {}
for name in ["智慧读本一", "智慧读本二"]:
    t = open(os.path.join(OUT, "raw", name + ".txt"), encoding="utf-8").read()
    texts[name] = t.replace("\n", "").replace(" ", "")
a, b = texts["智慧读本一"], texts["智慧读本二"]
print("len a,b =", len(a), len(b))
probes = ["在开始本文的写作之前", "如果将环境污染比作地球的一场疾病", "欲望之所以会有如此的能量", "什么叫静心整理", "从因缘因果正确看待亲情"]
for p in probes:
    print("  probe", p[:12], "in A:", p in a, "in B:", p in b)
# 8-gram overlap
grams = set(a[i:i+12] for i in range(0, len(a)-12, 5))
hit = sum(1 for i in range(0, len(b)-12, 5) if b[i:i+12] in grams)
tot = len(range(0, len(b)-12, 5))
print("  B 12-gram hit rate in A = %.3f (%d/%d)" % (hit/tot, hit, tot))

# 2) inspect line geometry on a few pages
for name in ["智慧读本一", "智慧读本二"]:
    d = json.load(open(os.path.join(OUT, "lines_%s.json" % name), encoding="utf-8"))
    lines = d["lines"]
    print("=" * 70)
    print(name, "body size", d["body"])
    for pno in ([5, 18, 19] if name == "智慧读本一" else [2, 3, 12]):
        print("  --- page", pno, "---")
        for l in lines:
            if l["p"] == pno:
                print("    sz%-5.1f x0=%-6.1f x1=%-6.1f y0=%-6.1f | %s" %
                      (l["size"], l["x0"], l["x1"], l["y0"], l["text"][:46]))
    xs = collections.Counter(round(l["x0"]) for l in lines if l["size"] == d["body"])
    print("  body x0 histogram:", xs.most_common(12))
    ys = collections.Counter(round(l["y0"]) for l in lines if l["size"] == d["body"])
    print("  body y0 min/max:", min(ys), max(ys))
