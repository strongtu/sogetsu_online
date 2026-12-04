# -*- coding: utf-8 -*-
"""Batch-synthesize the two PDFs into chapter-sized Mandarin audiobook mp3s.

Usage:
  python synthesize.py --voice yunjian --limit 1   # smoke test, male
  python synthesize.py --voice xiaoxiao            # female, resumable
  python synthesize.py                              # male full run (existing layout)

Each voice keeps its own work/state and output folder, so a new voice
does not overwrite another.
"""
import os, sys, json, re, time, asyncio, argparse, subprocess, hashlib
import edge_tts
from mutagen.mp3 import MP3

ROOT = os.path.dirname(os.path.abspath(__file__))
# Filled by apply_voice() before any work runs.
WORK = CHUNKS = OUTPUT = STATE = ""
VOICE = ARTIST = VOICE_NOTE = ""

# Published page is site/audiobook/ (served as /audiobook/).
SITE = os.path.normpath(os.path.join(ROOT, "..", "site", "audiobook"))
VOICES = {
    "yunjian": {
        "id": "zh-CN-YunjianNeural",
        "artist": "男中音 · 云健",
        "note": "男中音（微软云健 zh-CN-YunjianNeural），语速略放缓，适合整段连续聆听。",
        "work": os.path.join(ROOT, "work", "yunjian"),
        "output": os.path.join(SITE, "云健"),
    },
    "xiaoxiao": {
        "id": "zh-CN-XiaoxiaoNeural",
        "artist": "女声 · 晓晓",
        "note": "女声（微软晓晓 zh-CN-XiaoxiaoNeural），语速略放缓，适合整段连续聆听。",
        "work": os.path.join(ROOT, "work", "xiaoxiao"),
        "output": os.path.join(SITE, "晓晓"),
    },
}

RATE = "-6%"
PITCH = "-3Hz"
CHUNK_CHARS = 1000
CONCURRENCY = 10
END_PUNCT = "。！？；：.!?;:）”』」】…"


def apply_voice(key):
    global WORK, CHUNKS, OUTPUT, STATE, VOICE, ARTIST, VOICE_NOTE
    spec = VOICES[key]
    VOICE = spec["id"]
    ARTIST = spec["artist"]
    VOICE_NOTE = spec["note"]
    WORK = spec["work"]
    CHUNKS = os.path.join(WORK, "chunks")
    OUTPUT = spec["output"]
    STATE = os.path.join(WORK, "state.json")
    for d in (WORK, CHUNKS, OUTPUT):
        os.makedirs(d, exist_ok=True)


def log(*a):
    print("[%s]" % time.strftime("%H:%M:%S"), *a, flush=True)


def load_state():
    if os.path.exists(STATE):
        try:
            return json.load(open(STATE, encoding="utf-8"))
        except Exception:
            pass
    return {"chunks": {}, "units": {}}


def save_state(st):
    tmp = STATE + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False)
    os.replace(tmp, STATE)


def norm_para(p):
    p = p.strip()
    if not p:
        return ""
    if p[-1] not in END_PUNCT:
        p += "。"
    return p


def split_long(p, limit=CHUNK_CHARS):
    """Split an over-long paragraph at sentence boundaries."""
    out, buf = [], ""
    for sent in re.split(r"(?<=[。！？；])", p):
        if not sent:
            continue
        if len(buf) + len(sent) > limit and buf:
            out.append(buf)
            buf = sent
        else:
            buf += sent
    if buf:
        out.append(buf)
    return out


def make_chunks(unit):
    intro = "《%s》。" % unit["chapter"] if unit["parts_total"] == 1 \
        else "《%s》，第%d段。" % (unit["chapter"], unit["part"])
    pieces = [intro]
    buf = ""
    for para in unit["text"].split("\n"):
        p = norm_para(para)
        if not p:
            continue
        for seg in (split_long(p) if len(p) > CHUNK_CHARS else [p]):
            if buf and len(buf) + len(seg) + 1 > CHUNK_CHARS:
                pieces.append(buf)
                buf = seg
            else:
                buf = (buf + "\n" + seg) if buf else seg
    if buf:
        pieces.append(buf)
    return pieces


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8",
                          errors="replace", **kw)


def ensure_silence():
    for ms, name in [(700, "silence_700.mp3"), (260, "silence_260.mp3")]:
        path = os.path.join(WORK, name)
        if os.path.exists(path) and os.path.getsize(path) > 500:
            continue
        r = run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i",
                 "anullsrc=r=24000:cl=mono", "-t", "%.2f" % (ms / 1000.0),
                 "-c:a", "libmp3lame", "-b:a", "48k", "-ar", "24000", "-ac", "1", path])
        if r.returncode != 0:
            raise RuntimeError("ffmpeg silence failed: " + r.stderr[:300])
    return (os.path.join(WORK, "silence_700.mp3"), os.path.join(WORK, "silence_260.mp3"))


async def synth_one(key, text, path, st, sem):
    if st["chunks"].get(key, {}).get("ok") and os.path.exists(path) and os.path.getsize(path) > 1000:
        return True
    async with sem:
        for attempt in range(5):
            try:
                c = edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH)
                await c.save(path)
                if os.path.getsize(path) > 1000:
                    st["chunks"][key] = {"ok": True, "size": os.path.getsize(path)}
                    return True
                raise RuntimeError("empty audio")
            except Exception as e:
                if attempt == 4:
                    log("FAILED chunk", key, type(e).__name__, str(e)[:120])
                    st["chunks"][key] = {"ok": False, "error": str(e)[:200]}
                    return False
                await asyncio.sleep(1.5 * (2 ** attempt))
    return False


def build_unit(book_dir, book, unit, chunk_paths, st, silences):
    out_path = os.path.join(book_dir, unit["file"])
    if st["units"].get(unit["file"], {}).get("ok") and os.path.exists(out_path) and os.path.getsize(out_path) > 10000:
        return "skip", out_path
    if any(not os.path.exists(p) or os.path.getsize(p) < 1000 for p in chunk_paths):
        return "missing", out_path
    s700, s260 = silences
    seq = []
    for i, p in enumerate(chunk_paths):
        seq.append(p)
        seq.append(s700 if i == 0 else s260)
    # no trailing silence
    seq = seq[:-1]
    lst = os.path.join(WORK, "concat_%s.txt" % hashlib.md5(unit["file"].encode("utf-8")).hexdigest()[:10])
    with open(lst, "w", encoding="utf-8") as f:
        for p in seq:
            f.write("file '%s'\n" % p.replace("\\", "/").replace("'", "'\\''"))
    title = unit["chapter"] if unit["parts_total"] == 1 else "%s 第%d段" % (unit["chapter"], unit["part"])
    cmd = ["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", lst,
           "-c", "copy", "-id3v2_version", "3",
           "-metadata", "title=" + title,
           "-metadata", "album=" + book + " 有声版",
           "-metadata", "artist=" + ARTIST,
           "-metadata", "track=%d" % unit["index"],
           "-metadata", "comment=按章节拆分的整段听书音频",
           out_path]
    r = run(cmd, cwd=WORK)
    if r.returncode != 0:
        return "ffmpeg_error:" + r.stderr[:160], out_path
    try:
        dur = MP3(out_path).info.length
    except Exception:
        dur = 0
    if dur < 30:
        return "too_short:%s" % dur, out_path
    st["units"][unit["file"]] = {"ok": True, "duration": round(dur, 1),
                                 "size": os.path.getsize(out_path), "chunks": len(chunk_paths)}
    return "ok", out_path


def write_index(result, st):
    lines = ["# 智慧读本 · 有声版目录", "",
             VOICE_NOTE,
             "拆分原则：以每篇文章为单位，超过约 18 分钟时按小节切成若干段，每段开头会播报篇名与段号。",
             ""]
    total_dur = 0.0
    for book, chapters in result.items():
        book_dir = os.path.join(OUTPUT, book + "_有声版")
        playlist = [os.path.join(book_dir, "播放列表.m3u8")]
        pl = ["#EXTM3U"]
        lines += ["## " + book, "", "| # | 文件 | 篇名 | 起始小节 | 字数 | 时长 |", "|---|---|---|---|---|---|"]
        for ch in chapters:
            for u in ch["units"]:
                info = st["units"].get(u["file"], {})
                dur = info.get("duration", 0)
                total_dur += dur
                mins = "%d:%02d" % (int(dur // 60), int(dur % 60)) if dur else "-"
                lines.append("| %d | `%s` | %s | %s | %d | %s |" %
                             (u["index"], u["file"], u["chapter"], u["label"] or "—", u["chars"], mins))
                pl.append("#EXTINF:%d,%s" % (int(dur), u["chapter"] + (" 第%d段" % u["part"] if u["parts_total"] > 1 else "")))
                pl.append(u["file"])
        with open(playlist[0], "w", encoding="utf-8") as f:
            f.write("\n".join(pl) + "\n")
        rel = os.path.relpath(playlist[0], OUTPUT).replace("\\", "/")
        lines += ["", "播放列表：`%s`" % rel, ""]
    lines += ["合计约 %.1f 小时音频。" % (total_dur / 3600), ""]
    with open(os.path.join(OUTPUT, "有声书目录.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return total_dur


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--book", default="")
    ap.add_argument("--voice", choices=sorted(VOICES), default="yunjian")
    args = ap.parse_args()
    apply_voice(args.voice)
    log("voice =", args.voice, VOICE, "output =", OUTPUT)

    result = json.load(open(os.path.join(ROOT, "work", "text", "chapters.json"), encoding="utf-8"))
    st = load_state()
    silences = ensure_silence()

    jobs = []   # (book, bi, unit, [(key, text, path)])
    for bi, (book, chapters) in enumerate(result.items(), 1):
        if args.book and args.book not in book:
            continue
        book_dir = os.path.join(OUTPUT, book + "_有声版")
        os.makedirs(book_dir, exist_ok=True)
        for ch in chapters:
            for u in ch["units"]:
                pieces = make_chunks(u)
                cs = []
                for ci, text in enumerate(pieces):
                    fn = "b%d_u%03d_c%02d.mp3" % (bi, u["index"], ci)
                    cs.append(("%d|%d|%d" % (bi, u["index"], ci), text, os.path.join(CHUNKS, fn)))
                jobs.append((book, bi, book_dir, u, cs))
    if args.limit:
        jobs = jobs[:args.limit]
    total_chunks = sum(len(j[4]) for j in jobs)
    log("units =", len(jobs), "chunks =", total_chunks,
        "chars =", sum(u["chars"] for _, _, _, u, _ in jobs))

    sem = asyncio.Semaphore(CONCURRENCY)
    tasks = [(key, text, path) for _, _, _, _, cs in jobs for key, text, path in cs]
    done = 0
    t0 = time.time()
    async def wrapped(key, text, path):
        nonlocal done
        ok = await synth_one(key, text, path, st, sem)
        done += 1
        if done % 20 == 0 or done == len(tasks):
            save_state(st)
            log("chunks %d/%d  elapsed %.1f min" % (done, len(tasks), (time.time() - t0) / 60))
        return ok
    oks = await asyncio.gather(*[wrapped(*t) for t in tasks])
    save_state(st)
    log("synthesis done, ok =", sum(oks), "/", len(oks))

    good, bad = 0, []
    for book, bi, book_dir, u, cs in jobs:
        status, path = build_unit(book_dir, book, u, [c[2] for c in cs], st, silences)
        if status in ("ok", "skip"):
            good += 1
        else:
            bad.append((u["file"], status))
    save_state(st)
    log("units built =", good, "problems =", len(bad))
    for f, s in bad[:20]:
        log("  PROBLEM", f, s)

    # full manifest (only write index when full run)
    if not args.limit:
        dur = write_index(result, st)
        log("total duration %.2f h" % (dur / 3600))
    log("ALL DONE")


if __name__ == "__main__":
    asyncio.run(main())
