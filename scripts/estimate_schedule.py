#!/usr/bin/env python3
"""从 evidence/timings.csv 实测数据推算 200 组排产（单机 Playwright + ffmpeg）。
输出：evidence/schedule_estimate.md
"""
import csv, statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
rows = list(csv.DictReader(open(ROOT / "evidence/timings.csv", encoding="utf-8")))
frames = sum(int(r["frames"]) for r in rows)
shot = sum(float(r["shot_s"]) for r in rows)
enc = sum(float(r["encode_s"]) for r in rows)
ms_frame = shot / frames * 1000
enc_ratio = enc / shot

by_kind = {}
for r in rows:
    by_kind.setdefault(r["kind"], []).append(float(r["target_s"]))
avg = {k: statistics.mean(v) for k, v in by_kind.items()}

# 客户配比：10–30s 40 组，30–60s 80 组，60s+ 80 组
plan = {"short": 40, "mid": 80, "long": 80}
total_sec = sum(plan[k] * avg[k] for k in plan)
total_frames = total_sec * 24
render_s = total_frames * ms_frame / 1000
encode_s = render_s * enc_ratio

md = f"""# 4792 排产实测工时表（6 组试点真跑数据）

> 环境：本机 WSL，Playwright Chromium headless（`--disable-gpu`）+ ffmpeg 8.0.1，零付费 API，
> 逐帧确定性渲染（`window.__seek(ms)` → 1920×1080 JPEG → libx264 crf20 yuv420p 24fps）。
> 原始数据：`evidence/timings.csv`，逐组日志：`evidence/render_log.txt`，体检：`evidence/verify.txt`。

## 一、6 组实测（短 2 / 中 2 / 长 2）

| sample_id | 档位 | 目标时长 | 帧数 | 逐帧截图 | 编码 | 合计 | 每帧 | 体积 | 体检 |
|:--|:--|--:|--:|--:|--:|--:|--:|--:|:--|
""" + "\n".join(
    f"| {r['sample_id']} | {r['kind']} | {r['target_s']}s | {r['frames']} | {r['shot_s']}s | {r['encode_s']}s | {r['total_s']}s | {r['per_frame_ms']}ms | {r['size_mb']}MB | {r['check']} |"
    for r in rows) + f"""

合计 {frames} 帧、截图 {shot:.1f}s、编码 {enc:.1f}s；**实测 {ms_frame:.1f} ms/帧**，编码约占总渲染 {enc_ratio*100:.0f}%。

## 二、200 组排产推算（按客户 1:2:2 配比）

- 试点实测平均时长：短档 {avg['short']:.0f}s / 中档 {avg['mid']:.0f}s / 长档 {avg['long']:.0f}s
- 30 秒以上占比按客户配比 → 总时长 ≈ {total_sec/3600:.1f} 小时 = **{total_frames:,.0f} 帧**
- 单进程渲染 ≈ {render_s/3600:.1f} h + 编码 ≈ {encode_s/3600:.2f} h ≈ **{(render_s+encode_s)/3600:.1f} 小时**（单线程，可切开并行）
- **编写工时是大头**：每组要独立设计概念并写 HTML/CSS/JS（禁止只换种子/颜色），按试点 6 个独立概念估算
  新写一组 15–25 分钟（agent 产出 + 人工审片），200 组 ≈ 50–83 人时；渲染可夜间无人跑。
- **返工率**：试点首轮 1/6 未过（sample_000601 JS 语法错，修 1 次通过）→ 按 20% 返工预算。
- 排期：第 1 周 30 组校准画风与质检口径 → 第 2–5 周 40–50 组/周 → 200 组 5 周内可交
  （demo 截止 1 月 7 日 18:00 前先交这 6 组结构完整 Pair）。
"""
(ROOT / "evidence/schedule_estimate.md").write_text(md, encoding="utf-8")
print(md)
