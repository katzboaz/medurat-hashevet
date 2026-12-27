#!/usr/bin/env python3
"""Builds lessons/video/NN.mp4, NN.jpg and NN.vtt from lessons/data/NN.json.
Usage: build_video.py [n ...] [--audio-dir D] [--data-dir D] [--out-dir D] [--workers N] [--allow-silent]"""
import argparse
import base64
import json
import math
import os
import re
import subprocess
import sys
import tempfile
import textwrap
import time
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FRAMES_JS = Path(__file__).with_name("video_frames.js")
CACHE = Path(os.environ.get("MEDURA_CACHE", Path.home() / ".cache/medurat-hashevet"))
FPS = 25
LEAD = 0.25      # silence before the narration of each scene
PADDING = 0.7    # total scene length beyond the audio
FADE = 0.6
WPS = 2.2
SERIES = "מדורת השבט"
FONTS = {"Frank Ruhl Libre": ("frank-ruhl-libre", (500, 900)), "IBM Plex Sans Hebrew": ("ibm-plex-sans-hebrew", (400, 600))}
RANGES = {"hebrew": "U+0590-05FF,U+200C-2010,U+20AA,U+25CC,U+FB1D-FB4F", "latin": "U+0000-00FF,U+2011-206F,U+20AC,U+2122"}


def font_css():
    """@font-face rules with the fonts inlined; installs the npm packages into a cache outside the repo."""
    modules = CACHE / "fonts/node_modules/@fontsource"
    missing = [pkg for pkg, _ in FONTS.values() if not (modules / pkg / "files").is_dir()]
    if missing:
        print("installing fonts into", CACHE / "fonts")
        subprocess.run(["npm", "install", "--no-audit", "--no-fund", "--prefix", str(CACHE / "fonts")]
                       + [f"@fontsource/{pkg}" for pkg, _ in FONTS.values()], check=True, stdout=subprocess.DEVNULL)
    css = []
    for family, (pkg, weights) in FONTS.items():
        for weight in weights:
            for subset, rng in RANGES.items():  # the Hebrew files have no digits, so latin is needed too
                raw = (modules / pkg / "files" / f"{pkg}-{subset}-{weight}-normal.woff2").read_bytes()
                css.append(f"@font-face{{font-family:'{family}';font-weight:{weight};unicode-range:{rng};"
                           f"src:url(data:font/woff2;base64,{base64.b64encode(raw).decode()}) format('woff2')}}")
    return "\n".join(css)


# ---------- page ----------

CSS = """
html,body{margin:0;width:1280px;height:720px;overflow:hidden;background:#F0EEE7;color:#17202B}
body{font-family:'IBM Plex Sans Hebrew';direction:rtl;position:relative}
*{box-sizing:border-box}
.stripe{position:absolute;left:0;width:1280px;height:5px;background:#1F47A3}
svg{position:absolute;left:0;top:0}
.scene{position:absolute;left:0;top:0;width:1280px;height:720px;opacity:0;visibility:hidden}
.a{position:absolute}
.fit{overflow:hidden;line-height:1.3;text-align:right;overflow-wrap:break-word}
.d{font-family:'Frank Ruhl Libre';font-weight:900;line-height:1.16}
.q{font-family:'Frank Ruhl Libre';font-weight:500}
.muted{color:#5C6570}.blue{color:#1F47A3}
.center{text-align:center}
.mid{display:flex;flex-direction:column;justify-content:center}
.series{position:absolute;right:80px;top:56px;font-family:'Frank Ruhl Libre';font-weight:900;font-size:30px;color:#1F47A3}
.card{position:absolute;background:#FAF9F5;border:1px solid #D9D5CA;border-radius:8px;border-top:7px solid}
.tick{position:absolute;width:10px;border-radius:5px}
.w{color:#A9AEB4;border-radius:6px;padding:0 3px;margin:0 -3px}
"""

JS = """
const C = window.CFG, FADE = C.fade, STEP = 2, COLORS = ['#2B7A8B','#B5761A','#557336'];
const clamp = (x) => Math.max(0, Math.min(1, x));
const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
const scenes = [...document.querySelectorAll('.scene')];
const items = scenes.map(s => [...s.querySelectorAll('[data-at]')]);
const words = scenes.map(s => [...s.querySelectorAll('.w')]);
const paths = [...document.querySelectorAll('svg path')];
const r2 = (x) => Math.round(x * 100) / 100;

function boundaryAlpha(k, t) {          // how far scene k has faded in
  if (k <= 0) return 1;
  if (k >= C.scenes.length) return 0;
  return ease((t - (C.scenes[k].start - FADE / 2)) / FADE);
}

window.setTime = function (t) {
  const key = [];
  let i = 0;
  while (i + 1 < C.scenes.length && t >= C.scenes[i + 1].start - FADE / 2) i++;
  scenes.forEach((el, k) => {
    const alpha = r2(boundaryAlpha(k, t) * (1 - boundaryAlpha(k + 1, t)));
    el.style.opacity = alpha;
    el.style.visibility = alpha > 0 ? 'visible' : 'hidden';
    if (!alpha) return;
    const sc = C.scenes[k], local = t - sc.start;
    key.push(k, alpha);
    for (const it of items[k]) {
      const p = r2(ease((local - Number(it.dataset.at)) / 0.7));
      it.style.opacity = p;
      it.style.transform = `translateY(${r2((1 - p) * 18)}px)`;
      key.push(p);
    }
    const ws = words[k];
    if (ws.length) {                    // quote: words light up with the narration, key words stay marked
      const span = Math.max(1, (sc.dur - 1.2) * 0.8);
      const now = Math.floor((local - 0.5) / span * ws.length);
      ws.forEach((w, j) => {
        const lit = j <= now, mark = now >= ws.length ? w.dataset.key === '1' : j === now;
        w.style.color = lit ? '#17202B' : '';
        w.style.background = mark ? 'rgba(31,71,163,.17)' : '';
      });
      key.push(Math.max(-1, Math.min(now, ws.length)));
    }
  });
  // the three strands move at half frame rate; their shape blends between scene kinds during crossfades
  const tq = Math.floor(Math.round(t * C.fps) / STEP) * STEP / C.fps;
  const cur = C.scenes[i].strands, next = C.scenes[i + 1];
  const mix = next ? boundaryAlpha(i + 1, t) : 0;
  const prev = C.scenes[i - 1], back = prev ? 1 - boundaryAlpha(i, t) : 0;
  const s = {};
  for (const n in cur) {
    s[n] = cur[n];
    if (mix) s[n] += (next.strands[n] - cur[n]) * mix;
    else if (back) s[n] += (prev.strands[n] - cur[n]) * back;
  }
  paths.forEach((path, j) => {
    let d = '';
    for (let k = 0; k <= 64; k++) {
      const u = k / 64;                                 // 0 = right edge; the threads flow leftwards
      const x = 1300 - 1320 * u;
      const off = (j - 1) * (s.right + (s.left - s.right) * ease(u));
      const y = s.cy + off + s.amp * Math.sin(u * Math.PI * 3.2 + j * 2.094 - tq * 0.7);
      d += (k ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1);
    }
    path.setAttribute('d', d);
  });
  key.push(tq, r2(s.cy), r2(s.right), r2(s.left), r2(s.amp));
  return key.join(',');
};

function fitAll() {
  for (const el of document.querySelectorAll('.fit')) {
    let size = parseFloat(getComputedStyle(el).fontSize);
    while (size > 18 && (el.scrollHeight > el.clientHeight + 1 || el.scrollWidth > el.clientWidth + 1)) {
      el.style.fontSize = (--size) + 'px';
    }
    if (el.scrollHeight > el.clientHeight + 1) console.warn('overflow: ' + el.textContent.slice(0, 40));
  }
}
Promise.all([...document.fonts].map(f => f.load())).then(() => document.fonts.ready).then(() => {
  fitAll(); window.setTime(0); window.ready = true;
});
"""

STRANDS = {  # cy: height; right/left: distance between threads at each edge; amp: weave
    "title": dict(cy=585, right=55, left=12, amp=26),
    "year": dict(cy=625, right=22, left=22, amp=20),
    "text": dict(cy=645, right=16, left=16, amp=16),
    "quote": dict(cy=655, right=9, left=9, amp=9),
    "voices": dict(cy=645, right=58, left=0, amp=9),     # converge
    "compare": dict(cy=645, right=0, left=58, amp=9),    # part
    "question": dict(cy=605, right=45, left=45, amp=36),
}


def box(x, y, w, h, size, content, cls="", at=None, style=""):
    """A fitted text box; x is measured from the right edge."""
    a = "" if at is None else f' data-at="{at:.2f}"'
    return (f'<div class="a fit {cls}" style="right:{x}px;top:{y}px;width:{w}px;height:{h}px;'
            f'font-size:{size}px;{style}"{a}>{content}</div>')


def shape(x, y, w, h, color, at, cls="tick"):
    prop = "background" if cls == "tick" else "border-top-color"
    return (f'<div class="{cls}" style="right:{x}px;top:{y}px;width:{w}px;height:{h}px;{prop}:{color}" '
            f'data-at="{at:.2f}"></div>')


def split_year(head, lines):
    pattern = r"(?<!\d)(?:1[5-9]|20)\d\d(?:\s?[–-]\s?(?:1[5-9]|20)\d\d)?(?!\d)"
    m = re.search(pattern, head)
    if not m:
        m2 = re.search(pattern, " ".join(lines))
        return (m2.group() if m2 else ""), head
    rest = head
    if not head[:m.start()].strip():
        rest = head[m.end():].lstrip(" :,.-–")
    elif not head[m.end():].strip(" .") and head[:m.start()].rstrip().endswith((",", ":")):
        rest = head[:m.start()].rstrip(" ,:")
    return m.group(), rest


def scene_html(sc, lesson, dur):
    kind, head, lines = sc["kind"], escape(sc["head"]), [escape(x) for x in sc.get("lines", [])]
    n = len(lines)
    colors = ["#2B7A8B", "#B5761A", "#557336"]

    def at(i, total=max(n, 1)):  # lines enter one after another across the first two thirds of the scene
        return 0.8 + i * max(0.6, (dur * 0.65 - 0.8) / total)

    out = []
    if kind == "title":
        out.append(f'<div class="series" data-at="0.00">{SERIES} · שיעור {lesson}</div>')
        out.append(box(80, 120, 1120, 250, 88, head, "d mid", -0.3))
        out.append(box(80, 385, 1120, 110, 40, "<br>".join(lines), "muted", 1.0))
    elif kind == "year":
        year, rest = split_year(sc["head"], sc.get("lines", []))
        if year:
            size = 112 if len(year) > 4 else 210
            out.append(box(70, 150, 500, 270, size, year, "d blue mid center", -0.3, "white-space:nowrap;"))
            out.append(shape(600, 110, 6, 420, "#1F47A3", 0.4))
            x, w = 650, 550
        else:
            x, w = 80, 1120
        out.append(box(x, 100, w, 170, 56, escape(rest), "d mid", -0.1))
        for i, line in enumerate(lines):
            out.append(box(x, 295 + i * 90, w, 84, 40, line, "mid", at(i)))
    elif kind == "quote":
        out.append('<div class="a d blue" style="right:80px;top:40px;font-size:170px;line-height:1.1" '
                   'data-at="-0.30">”</div>')
        raw = " ".join(sc.get("lines", [])).split()
        longest = set(sorted(range(len(raw)), key=lambda i: -len(raw[i].strip('.,;:?!"\'')))[:3])
        spans = " ".join(f'<span class="w" data-key="{int(i in longest)}">{escape(w)}</span>'
                         for i, w in enumerate(raw))
        out.append(box(170, 165, 940, 340, 62, f"<div>{spans}</div>", "q mid", -0.1, "line-height:1.45;"))
        out.append(box(170, 525, 940, 60, 26, escape(sc.get("cite", "")), "muted", 1.2))
        out.append(shape(130, 185, 7, 300, "#1F47A3", 0.3))
        out.append(box(170, 90, 940, 60, 32, head, "blue", -0.3, "font-weight:600;"))
    elif kind == "voices":
        out.append(box(80, 55, 1120, 100, 56, head, "d mid", -0.3))
        for i, line in enumerate(lines[:3]):
            name, _, said = line.partition(":")
            x, t = 70 + i * 390, at(i, 3)
            out.append(shape(x, 180, 360, 390, colors[i], t, "card"))
            out.append(box(x + 22, 205, 316, 100, 38, name.strip(), "d mid", t, f"color:{colors[i]};"))
            out.append(box(x + 22, 325, 316, 220, 38, said.strip(), "", t + 0.2))
    elif kind == "compare":
        out.append(box(80, 55, 1120, 100, 56, head, "d mid", -0.3))
        for i, line in enumerate(lines[:2]):
            label, sep, rest = line.partition(":")
            x, t, color = 80 + i * 580, at(i, 2), ("#1F47A3", "#B5761A")[i]
            out.append(shape(x, 195, 540, 360, color, t, "card"))
            if sep:
                out.append(box(x + 30, 225, 480, 95, 44, label.strip(), "d mid center", t, f"color:{color};"))
                out.append(box(x + 30, 335, 480, 195, 42, rest.strip(), "center mid", t + 0.2))
            else:
                out.append(box(x + 30, 230, 480, 300, 46, line, "center mid", t + 0.2))
    elif kind == "question":
        out.append(box(140, 80, 1000, 260, 76, head, "d center mid", -0.3))
        for i, line in enumerate(lines):
            out.append(box(140, 360 + i * 62, 1000, 60, 40, line, "center mid blue", at(i)))
    else:  # text
        out.append(box(80, 65, 1120, 140, 64, head, "d mid", -0.3))
        for i, line in enumerate(lines):
            y = 240 + i * 108
            out.append(shape(80, y + 18, 10, 64, colors[i % 3], at(i)))
            out.append(box(120, y, 1080, 100, 46, line, "mid", at(i)))
    return f'<section class="scene {kind}">{"".join(out)}</section>'


def page_html(n, scenes, fonts):
    cfg = {"fps": FPS, "fade": FADE, "scenes": [
        {"start": s["start"], "dur": s["dur"], "strands": STRANDS.get(s["kind"], STRANDS["text"])} for s in scenes]}
    paths = "".join(f'<path fill="none" stroke="{c}" stroke-width="4" stroke-linecap="round"/>'
                    for c in ("#2B7A8B", "#B5761A", "#557336"))
    return (f'<!doctype html><html lang="he"><meta charset="utf-8"><style>{fonts}{CSS}</style><body>'
            f'<div class="stripe" style="top:10px"></div><div class="stripe" style="top:22px"></div>'
            f'<svg width="1280" height="720">{paths}</svg>'
            + "".join(scene_html(s, n, s["dur"]) for s in scenes)
            + f'<script>window.CFG={json.dumps(cfg)};{JS}</script>')


# ---------- timing, captions, audio ----------

def probe(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         check=True, capture_output=True, text=True).stdout
    return float(out)


def timeline(n, scenes, audio_dir):
    start, result = 0.0, []
    for i, sc in enumerate(scenes, 1):
        audio = audio_dir / f"{n:02d}-{i:02d}.m4a"
        if audio.is_file():
            length = probe(audio)
        else:
            length, audio = len(sc["voice"].split()) / WPS, None
            print(f"  warning: no audio for scene {n:02d}-{i:02d}, silent, estimated {length:.1f}s", file=sys.stderr)
        dur = round((length + PADDING) * FPS) / FPS
        result.append(dict(sc, start=round(start, 3), dur=dur, audio=audio, alen=length))
        start += dur
    return result


def two_lines(text, width=42):
    if len(text) <= width:
        return text
    words = text.split()
    options = [(max(len(" ".join(words[:k])), len(" ".join(words[k:]))), k) for k in range(1, len(words))]
    k = min(options)[1] if options else 1
    return " ".join(words[:k]) + ("\n" + " ".join(words[k:]) if words[k:] else "")


def cues(voice, width=42):
    out, cur = [], ""
    for word in voice.split():
        cand = f"{cur} {word}".strip()
        if cur and (len(textwrap.wrap(cand, width)) > 2 or max(map(len, two_lines(cand, width).split("\n"))) > width):
            out.append(cur)
            cur = word
        else:
            cur = cand
        end = cur[-1:]
        if (end in ".?!" and len(cur) >= 25) or (end in ",;:" and len(cur) >= 55):
            out.append(cur)
            cur = ""
    if cur:
        if out and len(cur) < 15 and len(textwrap.wrap(f"{out[-1]} {cur}", width)) <= 2:
            out[-1] += " " + cur
        else:
            out.append(cur)
    return out


def stamp(t):
    ms = round(t * 1000)
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d}.{ms % 1000:03d}"


def write_vtt(path, scenes):
    blocks = ["WEBVTT"]
    for sc in scenes:
        parts = cues(sc["voice"])
        total = sum(map(len, parts))
        t = sc["start"] + LEAD
        for part in parts:
            end = t + sc["alen"] * len(part) / total
            text = "\n".join("\u200f" + escape(line, quote=False) for line in two_lines(part).split("\n"))
            blocks.append(f"{stamp(t)} --> {stamp(end)}\n{text}")
            t = end
    path.write_text("\n\n".join(blocks) + "\n", "utf-8")


def mux(video, scenes, out):
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", str(video)]
    filters = []
    for i, sc in enumerate(scenes, 1):
        if sc["audio"]:
            cmd += ["-i", str(sc["audio"])]
        else:
            cmd += ["-f", "lavfi", "-t", f"{sc['dur']:.3f}", "-i", "anullsrc=r=44100:cl=mono"]
        samples = round(sc["dur"] * 44100)
        filters.append(f"[{i}:a]aresample=44100,aformat=channel_layouts=mono,adelay={int(LEAD * 1000)},"
                       f"apad=whole_len={samples},atrim=end_sample={samples},asetpts=PTS-STARTPTS[a{i}]")
    filters.append("".join(f"[a{i}]" for i in range(1, len(scenes) + 1)) + f"concat=n={len(scenes)}:v=0:a=1[a]")
    cmd += ["-filter_complex", ";".join(filters), "-map", "0:v", "-map", "[a]", "-c:v", "copy",
            "-c:a", "aac", "-b:a", "80k", "-movflags", "+faststart", str(out)]
    subprocess.run(cmd, check=True)


def film(page, frames, workers, tmp):
    """Film the frame range in parallel segments, each encoded on the fly, then join them."""
    step = math.ceil(frames / workers)
    jobs, segments = [], []
    for k, first in enumerate(range(0, frames, step)):
        seg = tmp / f"seg{k}.mp4"
        node = subprocess.Popen(["node", str(FRAMES_JS), str(page), "frames", str(first), str(min(first + step, frames))],
                                stdout=subprocess.PIPE)
        enc = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "image2pipe", "-framerate", str(FPS), "-c:v", "mjpeg", "-i", "-",
             "-vf", "scale=in_range=pc:out_range=tv:in_color_matrix=bt601:out_color_matrix=bt709:flags=accurate_rnd+full_chroma_int,format=yuv420p",
             "-c:v", "libx264", "-preset", "veryfast", "-crf", "24", "-maxrate", "1200k", "-bufsize", "2400k",
             "-g", "100", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
             "-color_range", "tv", "-threads", "2", str(seg)], stdin=node.stdout)
        node.stdout.close()
        jobs.append((node, enc))
        segments.append(seg)
    failed = [p.args[0] for job in jobs for p in job if p.wait() != 0]
    if failed:
        raise RuntimeError(f"filming failed in {failed}")
    listing = tmp / "segments.txt"
    listing.write_text("".join(f"file '{s}'\n" for s in segments))
    joined = tmp / "video.mp4"
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy",
                    str(joined)], check=True)
    return joined


def build(n, args, fonts):
    began = time.time()
    d = json.loads((args.data_dir / f"{n:02d}.json").read_text("utf-8"))
    scenes = timeline(n, d["video"]["scenes"], args.audio_dir)
    total = scenes[-1]["start"] + scenes[-1]["dur"]
    silent = sum(s["audio"] is None for s in scenes)
    if silent and (args.out_dir / f"{n:02d}.mp4").exists() and not args.allow_silent:
        raise RuntimeError(f"no narration for {silent} of {len(scenes)} scenes in {args.audio_dir}; "
                           "kept the existing video (--allow-silent replaces it anyway)")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    out = args.out_dir / f"{n:02d}"
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        page = tmp / "page.html"
        page.write_text(page_html(n, scenes, fonts), "utf-8")
        if args.keep_html:
            (args.out_dir / f"{n:02d}.html").write_text(page.read_text("utf-8"), "utf-8")
        poster_time = max(0.0, scenes[0]["dur"] - FADE)
        subprocess.run(["node", str(FRAMES_JS), str(page), "still", f"{poster_time:.2f}", f"{out}.jpg"], check=True)
        video = film(page, round(total * FPS), args.workers, tmp)
        write_vtt(Path(f"{out}.vtt"), scenes)
        mux(video, scenes, Path(f"{out}.mp4"))
    size = Path(f"{out}.mp4").stat().st_size / 1e6
    print(f"{out}.mp4: {total:.2f}s, {size:.1f} MB, built in {time.time() - began:.0f}s")


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("n", nargs="*", type=int)
    ap.add_argument("--audio-dir", type=Path, default=ROOT / "lessons/audio")
    ap.add_argument("--data-dir", type=Path, default=ROOT / "lessons/data")
    ap.add_argument("--out-dir", type=Path, default=ROOT / "lessons/video")
    ap.add_argument("--workers", type=int, default=min(4, os.cpu_count() or 1))
    ap.add_argument("--allow-silent", action="store_true",
                    help="replace an existing video even if narration files are missing")
    ap.add_argument("--keep-html", action="store_true", help="also save the page, for debugging the design")
    args = ap.parse_args()
    numbers = args.n or sorted(int(p.stem) for p in args.data_dir.glob("[0-9][0-9].json"))
    fonts = font_css()
    failed = 0
    for n in numbers:
        try:
            build(n, args, fonts)
        except Exception as e:  # keep going: one bad lesson should not block the rest
            failed += 1
            print(f"lesson {n:02d} failed: {type(e).__name__}: {e}", file=sys.stderr)
    sys.exit(1 if failed or not numbers else 0)


if __name__ == "__main__":
    main()
