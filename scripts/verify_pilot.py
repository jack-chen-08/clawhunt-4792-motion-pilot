#!/usr/bin/env python3
"""4792 试点交付物体检：按客户验收口径逐项过一遍，fail-closed。
用法：~/hermes-venv/bin/python scripts/verify_pilot.py [--write-report]
输出：evidence/verify.txt（PASS/FAIL 明细与总结论），退出码 0/1。
"""
import json, subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
META = ROOT / "meta" / "metadata.jsonl"
REQ = ["sample_id", "video_path", "video_format", "resolution", "fps", "duration",
       "project_path", "project_format", "software", "render_type", "data_source"]

lines, fails = [], []
def chk(cond, msg):
    lines.append(("PASS  " if cond else "FAIL  ") + msg)
    if not cond: fails.append(msg)

def probe(mp4):
    j = json.loads(subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate", "-show_entries", "format=duration",
        "-of", "json", str(mp4)], capture_output=True, text=True).stdout or "{}")
    st = (j.get("streams") or [{}])[0]; fm = j.get("format", {})
    num, den = (st.get("r_frame_rate") or "0/1").split("/")
    return st.get("width"), st.get("height"), round(float(num) / float(den or 1), 2), round(float(fm.get("duration") or 0), 2)

rows = []
if META.exists():
    rows = [json.loads(l) for l in META.read_text(encoding="utf-8").splitlines() if l.strip()]
chk(len(rows) == 6, f"metadata.jsonl 有 6 行（实际 {len(rows)}）")

ids = [r.get("sample_id") for r in rows]
chk(len(set(ids)) == len(ids), "sample_id 唯一")
chk(all(601 <= int(i.split("_")[1]) <= 800 for i in ids if i and i.startswith("sample_")),
    "sample_id 全部落在本单号段 sample_000601–000800")

for r in rows:
    sid = r.get("sample_id", "?")
    miss = [k for k in REQ if not r.get(k)]
    chk(not miss, f"{sid} 必填字段齐（缺：{miss or '无'}）")
    vp = ROOT / str(r.get("video_path", "")); pp = ROOT / str(r.get("project_path", ""))
    chk(vp.exists() and pp.exists(), f"{sid} video 与 project 文件都存在")
    if not vp.exists(): continue
    w, h, fps, dur = probe(vp)
    chk(w == 1920 and h == 1080, f"{sid} 分辨率 1920x1080（实际 {w}x{h}）")
    chk(fps >= 24, f"{sid} 帧率 ≥24fps（实际 {fps}）")
    chk(dur >= 10, f"{sid} 时长 ≥10s（实际 {dur}s）")
    bucket = r.get("duration_bucket")
    if bucket == "short": chk(10 <= dur <= 30, f"{sid} short 档 10–30s（实际 {dur}s）")
    if bucket == "mid": chk(30 <= dur <= 60, f"{sid} mid 档 30–60s（实际 {dur}s）")
    if bucket == "long": chk(dur >= 60, f"{sid} long 档 ≥60s（实际 {dur}s）")
    chk(str(r.get("duration")) in (str(int(round(dur))), str(round(dur, 1))), f"{sid} metadata duration 与实际一致（meta={r.get('duration')} real={dur}）")
    chk(str(r.get("resolution")) == "1920x1080", f"{sid} metadata resolution 写法一致")

total_mb = sum(f.stat().st_size for f in ROOT.rglob("*.mp4")) / 1048576
lines.append(f"INFO  6 组 mp4 合计 {total_mb:.1f} MB")

out = "\n".join(lines) + "\n" + ("RESULT: PASS" if not fails else f"RESULT: FAIL ({len(fails)} 项)") + "\n"
print(out)
if "--write-report" in sys.argv:
    (ROOT / "evidence").mkdir(exist_ok=True)
    (ROOT / "evidence" / "verify.txt").write_text(out, encoding="utf-8")
sys.exit(0 if not fails else 1)
