"""Suggest, but never silently force, musical cut positions.

切点是 24 个节气的边界, 共 25 个(含首尾). 快扫版每格 0.9 秒
(27 帧), 慢版每格 2 秒(60 帧).

底鼓必须遵循背景音的节奏, 不能按自己的时间表敲: 背景音是
120 BPM、4/4, 每小节 2 秒, 重拍在小节开头. 快扫版底鼓只落在
重拍网格上与四季起点最近的 5 记(0、6、10、16、20 秒, 见
compose_music.FAST_KICKS), 收尾一记落在最后一小节开头 20 秒.
这些落点本来就不在 0.9 秒的节气切点网格上, 因此快扫版切点
不再往鼓点上微调, 直接保留网格; 鼓点对齐另由 check_kick_grid
校验: 每记鼓必须落在音乐重拍(小节开头, 偏差不足一帧)上,
且音频里该处确有强重音. 慢版切点仍在每个切点前后找重音微调.
"""

import subprocess as sp
import numpy as np
import json
from pathlib import Path

try:
    from plan import PACE, default_cuts
    from compose_music import FAST_KICKS, BAR_SECONDS
except ImportError:  # 被测试以 scripts.beats 导入时
    from scripts.plan import PACE, default_cuts
    from scripts.compose_music import FAST_KICKS, BAR_SECONDS

SR = 12000  # 分析采样率; 200 Hz 的通量序列, 每格 0.9 秒 = 180 采样


def check_kick_grid(v, pace="fast"):
    """校验底鼓落点与背景音重拍网格对齐.

    v 为归一化后的通量强度序列(200 Hz). 返回 [(鼓点秒, 实测重音
    峰秒, 偏差秒, 是否够强)]. 每记鼓必须同时满足: 落在小节开头
    (t % 2.0 秒偏差不足一帧, 即 0.033 秒); 音频里该处前后 125 毫秒
    内有强重音. 快扫版只查 FAST_KICKS 的 5 记, 慢版查全部 24 个
    小节开头.
    """
    kicks = FAST_KICKS if pace == "fast" else [k * BAR_SECONDS for k in range(24)]
    out = []
    for t in kicks:
        on_grid = abs(t % BAR_SECONDS) < 1 / 30 or abs(t % BAR_SECONDS - BAR_SECONDS) < 1 / 30
        tc = int(round(200 * t))  # 鼓点在 200 Hz 序列里的真实位置
        lo = max(0, tc - 25)
        hi = tc + 26
        w = v[lo:hi]
        if len(w) == 0:
            out.append((t, t, 0.0, False))
            print(f"鼓点 {t:05.2f}s  无音频, 未对齐, 请检查")
            continue
        idx = np.arange(lo, hi)
        weights = 1 - 0.38 * np.abs(idx - tc) / 25.0
        peak = int(np.argmax(w * weights))
        delta = (lo + peak - tc) * 0.005
        strong = w[peak] > 0.35 and w[peak] > np.median(w) * 1.5
        found = t + delta
        out.append((t, found, delta, bool(strong and on_grid)))
        print(f"鼓点 {t:05.2f}s  重拍网格 {t - t % BAR_SECONDS:05.2f}s  "
              f"实测重音 {found:05.2f}s  偏差 {delta:+.3f}s  "
              f"{'对齐' if strong and on_grid else '未对齐, 请检查'}")
    return out


def suggest_cuts(v, pace="fast"):
    """v 为归一化后的通量强度序列(200 Hz). 返回 25 个帧号切点."""
    fpt = PACE[pace]["frames_per_term"]
    total = PACE[pace]["total_frames"]
    step = PACE[pace]["seconds_per_term"]
    if pace == "fast":
        # 快扫版: 鼓点在 2 秒音乐重拍网格上, 切点在 0.9 秒节气网格上,
        # 两套网格本来就不重合, 切点不再往鼓点上微调, 直接保留网格.
        print("快扫版切点保留 0.9 秒网格, 鼓点对齐由 check_kick_grid 校验")
        return default_cuts("fast")
    cuts = [0]
    for k in range(1, 24):
        center = int(round(200 * step * k)) - 5
        w = v[max(0, center - 25):center + 26]
        if len(w) == 0:
            cuts.append(fpt * k)
            continue
        peak = int(np.argmax(w * (1 - 0.38 * np.abs(np.linspace(-1, 1, len(w))))))
        delta = (peak - 25) * 0.005
        strong = w[peak] > 0.35 and w[peak] > np.median(w) * 1.5
        cuts.append(fpt * k + (round(delta * 30) if strong and abs(delta) > 0.032 else 0))
        print(f"{k * step:05.2f}s   {delta:+.3f} s   ",
              "已找到重音" if strong else "重音较弱, 请试听")
    cuts.append(total)
    return cuts


def main():
    pace = "fast"
    cfg = Path("city.json")
    if cfg.exists():
        pace = json.loads(cfg.read_text(encoding="utf8")).get("pace", "fast")
    total_seconds = PACE[pace]["total_seconds"]
    raw = sp.check_output(
        ["ffmpeg", "-v", "error", "-i", "master.wav", "-t", str(total_seconds),
         "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"])
    x = np.frombuffer(raw, dtype="<f4")
    if len(x) < (total_seconds - 0.2) * SR:
        raise ValueError("配乐过短")
    s = np.abs(np.fft.rfft(
        np.lib.stride_tricks.sliding_window_view(x, 600)[::60] * np.hanning(600)))
    flux = np.maximum(0, np.diff(np.log1p(s), axis=0))

    def strength(a):
        v = a.mean(1)
        return v / max(1.0e-6, np.percentile(v, 99))

    v = strength(flux[:, 1:9]) + strength(flux[:, 9:240])
    grid = check_kick_grid(v, pace)
    if not all(ok for _, _, _, ok in grid):
        raise ValueError("底鼓未与背景音重拍网格对齐")
    cuts = suggest_cuts(v, pace)
    print(json.dumps({"cuts": cuts, "kicks": [list(r) for r in grid]}))


if __name__ == "__main__":
    main()
