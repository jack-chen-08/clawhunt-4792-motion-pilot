#!/usr/bin/env python3
"""4792 试点：把 6 组 HTML 动效逐帧渲染成 1920×1080 / 24fps MP4，并记录每组耗时。

零现金：只用本机 Playwright Chromium + ffmpeg，不调用任何付费生成 API。
用法：~/hermes-venv/bin/python scripts/render_pilot.py [--only sample_000601]
输出：data/<sample_id>/{video.mp4, project/index.html}、meta/metadata.jsonl、
      evidence/timings.csv、evidence/render_log.txt
"""
import argparse, csv, json, os, shutil, subprocess, sys, time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
DATA = ROOT / "data"
META = ROOT / "meta"
EVID = ROOT / "evidence"
FPS = 24

GROUPS = [
    # sample_id,      src html,          target seconds, 时长档
    ("sample_000601", "s1_kinetic_type.html", 12, "short"),
    ("sample_000602", "s2_rings.html",        16, "short"),
    ("sample_000603", "s3_bars.html",         32, "mid"),
    ("sample_000604", "s4_path.html",         40, "mid"),
    ("sample_000605", "s5_wave.html",         62, "long"),
    ("sample_000606", "s6_scenes.html",       66, "long"),
]

def probe(mp4: Path) -> dict:
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
                          "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
                          "-show_entries", "format=duration,size", "-of", "json", str(mp4)],
                         capture_output=True, text=True)
    j = json.loads(out.stdout or "{}")
    st = (j.get("streams") or [{}])[0]
    fm = j.get("format", {})
    num, den = (st.get("r_frame_rate") or "0/1").split("/")
    return {"width": st.get("width"), "height": st.get("height"),
            "fps": round(float(num) / float(den or 1), 2),
            "frames": int(st.get("nb_frames") or 0),
            "duration": round(float(fm.get("duration") or 0), 2),
            "size_mb": round(float(fm.get("size") or 0) / 1048576, 2)}

def render_one(page, sid: str, html: str, dur_s: int, kind: str, log):
    t0 = time.time()
    proj = DATA / sid / "project"
    frames = DATA / sid / "_frames"
    if frames.exists(): shutil.rmtree(frames)
    frames.mkdir(parents=True, exist_ok=True)
    proj.mkdir(parents=True, exist_ok=True)
    shutil.copy2(SRC / html, proj / "index.html")

    page.goto(proj.joinpath("index.html").as_uri(), wait_until="load")
    page.evaluate("() => document.fonts ? document.fonts.ready : null")
    js_dur = page.evaluate("() => window.__DUR || 0")
    if js_dur and abs(js_dur - dur_s * 1000) > 50:
        log(f"[warn] {sid} js __DUR={js_dur} vs plan {dur_s*1000}")

    n = dur_s * FPS
    t_shot = time.time()
    for f in range(n):
        page.evaluate("(t) => window.__seek(t)", round(f * 1000 / FPS))
        page.screenshot(path=str(frames / f"f_{f:05d}.jpg"), type="jpeg", quality=80)
    shot_s = time.time() - t_shot

    mp4 = DATA / sid / "video.mp4"
    t_enc = time.time()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-framerate", str(FPS),
                    "-i", str(frames / "f_%05d.jpg"), "-c:v", "libx264",
                    "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                    "-movflags", "+faststart", str(mp4)], check=True)
    enc_s = time.time() - t_enc

    info = probe(mp4)
    ok = (info["width"] == 1920 and info["height"] == 1080 and
          info["fps"] >= 24 and abs(info["duration"] - dur_s) <= 0.5)
    shutil.rmtree(frames, ignore_errors=True)

    row = {"sample_id": sid, "kind": kind, "target_s": dur_s, "frames": n,
           "shot_s": round(shot_s, 1), "encode_s": round(enc_s, 1),
           "total_s": round(time.time() - t0, 1),
           "per_frame_ms": round(shot_s / n * 1000, 1),
           "width": info["width"], "height": info["height"], "fps": info["fps"],
           "duration_s": info["duration"], "size_mb": info["size_mb"],
           "check": "OK" if ok else "FAIL"}
    log(f"[done] {sid} {kind} {dur_s}s frames={n} shot={row['shot_s']}s enc={row['encode_s']}s "
        f"total={row['total_s']}s {info['width']}x{info['height']} {info['fps']}fps "
        f"dur={info['duration']} size={info['size_mb']}MB -> {row['check']}")
    return row

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only")
    args = ap.parse_args()
    EVID.mkdir(parents=True, exist_ok=True)
    log_f = open(EVID / "render_log.txt", "a", encoding="utf-8")
    def log(msg):
        line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
        print(line, flush=True); log_f.write(line + "\n"); log_f.flush()

    from playwright.sync_api import sync_playwright
    rows = []
    with sync_playwright() as p:
        br = p.chromium.launch(args=["--disable-gpu", "--force-device-scale-factor=1"])
        ctx = br.new_context(viewport={"width": 1920, "height": 1080}, device_scale_factor=1)
        page = ctx.new_page()
        for sid, html, dur_s, kind in GROUPS:
            if args.only and sid != args.only: continue
            rows.append(render_one(page, sid, html, dur_s, kind, log))
        br.close()

    # timings.csv 合并写入
    tp = EVID / "timings.csv"
    cols = ["sample_id", "kind", "target_s", "frames", "shot_s", "encode_s", "total_s",
            "per_frame_ms", "width", "height", "fps", "duration_s", "size_mb", "check"]
    new = {r["sample_id"]: r for r in rows}
    old = {}
    if tp.exists():
        for r in csv.DictReader(open(tp, encoding="utf-8")): old[r["sample_id"]] = r
    old.update({k: {c: str(v) for c, v in r.items()} for k, r in new.items()})
    with open(tp, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols); w.writeheader()
        for sid, *_ in GROUPS:
            if sid in old: w.writerow({c: old[sid].get(c, "") for c in cols})

    # metadata.jsonl 重写
    META.mkdir(exist_ok=True)
    with open(META / "metadata.jsonl", "w", encoding="utf-8") as f:
        for sid, html, dur_s, kind in GROUPS:
            r = new.get(sid) or old.get(sid, {})
            f.write(json.dumps({
                "sample_id": sid, "video_path": f"data/{sid}/video.mp4", "video_format": "mp4",
                "resolution": "1920x1080", "fps": FPS, "duration": dur_s,
                "project_path": f"data/{sid}/project/index.html", "project_format": "html",
                "software": "HTML/CSS/JS (Canvas 2D) + Playwright Chromium + ffmpeg",
                "software_version": "Chromium 1259 / ffmpeg 8.0.1", "render_type": "code_generated",
                "data_source": "self_produced", "project_entry": "index.html",
                "dependencies": "无第三方库；字体用系统 Noto Sans CJK SC / DejaVu Sans；离线可跑",
                "render_config": "1920x1080 @24fps, 帧号 f_00000.jpg→ffmpeg libx264 crf20 yuv420p",
                "title": html.replace(".html", ""), "category": "procedural motion graphics",
                "duration_bucket": kind,
            }, ensure_ascii=False) + "\n")
    log("ALL DONE")
    log_f.close()

if __name__ == "__main__":
    main()
