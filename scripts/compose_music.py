"""Original score for 城市二十四节气: 120 BPM, 4/4, pure numpy synthesis:
Karplus-Strong plucked strings (pentatonic melody), sine bass, kick accents.
No samples, no external service, fully original.

背景音自己的节拍网格: 120 BPM、4/4, 每拍 0.5 秒, 每小节 2 秒,
重拍在每小节开头(0、2、4、... 秒), 低音根音也落在小节开头.
底鼓必须遵循这个网格: 只落在重拍上, 且是其中稀疏的一个子集.
四季节气起点(0、5.4、10.8、16.2 秒)本身不在 2 秒重拍网格上
(5.4 mod 2 = 1.4、10.8 mod 2 = 0.8、16.2 mod 2 = 0.2), 直接按
季节起点敲会落在拍子之间、跟背景音各走各的; 因此每记挪到最近
的音乐重拍上: 0、6、10、16 秒, 收尾一记落在最后一小节开头
20 秒, 共 5 记. 每 0.9 秒一记会密到喘不过气, 禁止. 拨弦旋律
力度放轻. 慢版 48 秒: 24 小节, 每 2 秒一重音, 最后一重在 46 秒.

用法: python compose_music.py [--pace fast|slow] [--out master.wav]
"""
import sys
import numpy as np
import wave

SR = 44100

# 快扫版底鼓落点(秒): 背景音重拍网格(每小节开头, 每 2 秒)上与四季
# 起点最近的 5 记 + 收尾(最后一小节开头). beats.py 用它校验.
FAST_KICKS = [0.0, 6.0, 10.0, 16.0, 20.0]
BAR_SECONDS = 2.0  # 120 BPM、4/4, 每小节 2 秒


def midi_freq(m):
    return 440.0 * 2 ** ((m - 69) / 12)


def pluck(freq, dur, amp, rng):
    """Karplus-Strong plucked string."""
    n = int(SR * dur)
    period = max(2, int(round(SR / freq)))
    buf = rng.uniform(-1, 1, period)
    out = np.zeros(n)
    idx = 0
    prev = 0.0
    for i in range(n):
        cur = buf[idx]
        nxt = 0.5 * (cur + prev) * 0.996
        buf[idx] = nxt
        prev = cur
        out[i] = cur
        idx = (idx + 1) % period
    env = np.exp(-np.arange(n) / (SR * dur * 0.45))
    return out * env * amp


# 每季一个 8 拍五声音阶动机, 春夏秋冬依次铺开.
MOTIFS = {
    "春": [76, 79, 81, 79, 76, 74, 76, 0],
    "夏": [81, 84, 81, 79, 81, 84, 86, 79],
    "秋": [79, 76, 74, 76, 79, 81, 79, 76],
    "冬": [74, 72, 74, 76, 74, 72, 69, 0],
}
SEASONS = ["春", "夏", "秋", "冬"]
ROOTS = [48, 43, 45, 41]  # C G Am F, 每小节轮换


def compose(pace="fast", out="master.wav"):
    if pace == "fast":
        dur = 21.6
        accent_grid = FAST_KICKS
    else:
        dur = 48.0
        accent_grid = [k * 2.0 for k in range(24)]  # 每小节一重音
    n = int(SR * dur)
    mix = np.zeros(n)
    rng = np.random.default_rng(24)

    def add(start, sig):
        s = int(start * SR)
        e = min(n, s + len(sig))
        if e > s:
            mix[s:e] += sig[:e - s]

    def kick(t):
        m = int(SR * 0.28)
        tt = np.arange(m) / SR
        f = 120 * np.exp(-tt * 18) + 48
        ph = np.cumsum(2 * np.pi * f / SR)
        sig = np.sin(ph) * np.exp(-tt * 14) * 0.9
        sig[:int(SR * 0.005)] *= np.linspace(0, 1, int(SR * 0.005))
        add(t, sig)

    def tick(t, amp=0.10):
        m = int(SR * 0.05)
        tt = np.arange(m) / SR
        add(t, np.sin(2 * np.pi * 1800 * tt) * np.exp(-tt * 220) * amp)

    # 旋律: 每拍一个音, 每 8 拍换一季动机, 每季动机在音区上略有起伏.
    total_beats = int(dur / 0.5)
    for b in range(total_beats):
        season = SEASONS[min(3, (b // 8) % 4)] if pace == "slow" else SEASONS[min(3, b // 12)]
        motif = MOTIFS[season]
        note = motif[b % 8]
        if note:
            add(b * 0.5, pluck(midi_freq(note), 0.85, 0.36, rng))

    # 低音: 每 2 秒一个根音, 含最后一小节开头(快扫版 20 秒),
    # 否则收尾鼓点下没有低音根音、收束重拍不成立.
    bars = int(np.ceil(dur / 2))
    for bar in range(bars):
        r = ROOTS[bar % 4]
        t = bar * 2.0
        m = int(SR * 1.9)
        tt = np.arange(m) / SR
        f = midi_freq(r)
        sig = (np.sin(2 * np.pi * f * tt) + 0.4 * np.sin(2 * np.pi * 2 * f * tt)) \
            * np.exp(-tt * 1.1) * 0.32
        add(t, sig)

    # 重音.
    for t in accent_grid:
        kick(t)
    if pace == "slow":
        for bar in range(24):
            tick(bar * 2.0 + 0.5)
            tick(bar * 2.0 + 1.5)

    # 尾部自然收束.
    fade = np.ones(n)
    tail = int(SR * 1.2)
    fade[-tail:] = np.linspace(1, 0.05, tail)
    mix *= fade

    peak = np.max(np.abs(mix))
    mix = mix / peak * 0.82
    stereo = np.stack([mix, mix], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype("<i2")
    with wave.open(out, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print(f"{out} written ({dur}s, pace={pace}), peak normalized to 0.82")


if __name__ == "__main__":
    pace = "fast"
    out = "master.wav"
    args = sys.argv[1:]
    if "--pace" in args:
        pace = args[args.index("--pace") + 1]
    if "--out" in args:
        out = args[args.index("--out") + 1]
    assert pace in ("fast", "slow")
    compose(pace, out)
