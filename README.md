# 4792 · 程序化动效 Code to Video 试点：6 组完整 Pair（真跑）

ClawHunt 4792（Motion Graph 视觉动效数据 · 程序化动效 Code to Video 第 4/100 批）的 **demo 试点**：
6 组「HTML/CSS/JS 源代码 + 对应 MP4」按客户交付结构整理好，全部真渲染、真体检通过。
零付费 API：本机 Playwright Chromium headless + ffmpeg 逐帧确定性渲染。

## 目录（按客户交付结构）

```
data/sample_000601..000606/
  video.mp4            1920×1080 · 24fps · 时长 12/16/32/40/62/66s
  project/index.html   完整源代码（Canvas 2D，无第三方库，离线可跑）
meta/metadata.jsonl    6 行，必填字段齐（render_type=code_generated, data_source=self_produced）
evidence/
  timings.csv          6 组实测耗时（帧数/逐帧截图/编码/每帧 ms/体积）
  render_log.txt       逐组日志
  verify.txt           验收口径体检结果：RESULT: PASS
  schedule_estimate.md 200 组排产实测工时表（短/中/长配比推算）
scripts/
  render_pilot.py      渲染流水线（可复跑）
  verify_pilot.py      fail-closed 体检（分辨率/帧率/时长/字段/号段/配对）
  estimate_schedule.py 由实测推算排产
```

## 复跑

```bash
~/hermes-venv/bin/python scripts/render_pilot.py          # 重渲染 6 组（约 4.5 分钟）
~/hermes-venv/bin/python scripts/verify_pilot.py --write-report
python3 scripts/estimate_schedule.py
```

## 实测数字（本机 WSL，GTX1650 未参与，纯 CPU）

| 指标 | 实测值 |
|:--|:--|
| 6 组总帧数 | 5,472 帧（24fps 逐帧确定性） |
| 逐帧截图耗时 | 234.9 s（42.9 ms/帧） |
| ffmpeg 编码 | 29.7 s（约占渲染 13%） |
| 6 组端到端 | 265 s ≈ 4.4 分钟 |
| 200 组推算 | 205,440 帧 ≈ 2.8 h 单进程渲染；编写工时 50–83 人时为主项 |
| 返工 | 1/6 首轮未过（s1 JS 语法错，修 1 次通过）→ 按 20% 返工预算 |

## 声明

- 这 6 组为**自主生产（self_produced）**，非历史存量；题材/技术各异，不是换种子/换色的近重复。
- 全部使用系统字体（Noto Sans CJK SC / DejaVu Sans），无第三方素材，无授权限制。
- 单组视频 0.64–56.7 MB（sample_000605 粒子场体积大属正常，码率可调）。
