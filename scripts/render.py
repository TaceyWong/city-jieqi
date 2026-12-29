"""二十四节气, 本地素材. 在包含 board.json 的目录中运行.

呈现方式仿照样片(沐阳的作品, 约 21.5 秒, 已 10fps 逐帧实测): 暗色
电影感的年轮表盘, 每圈只排 12 个节气名、30 度一格, 立春/立秋在正
上方; 前半圈春夏 12 节, 后半圈秋冬 12 节, 针转两圈, 标签在 10.8 秒
处(快扫版)切换. 画面中央是自然微距/航拍场景.
指针是一道细而亮的光束, 不是物件本身: 芯线 3-4 像素近白, 外包两
层模糊光晕(sigma 约 6 和约 18, 低透明度), 从表心亮点出发直指当节
标签, 是全画面最亮的东西; 颜色按节取 light.beam(已按物件调过,
每节不同, 见 plan.prepare 的 beam 覆盖); 亮度刚到达时 1.0, 停顿段
内缓慢衰到约 0.78(见 plan.beam_envelope, 样片实测针角亮度 232 ->
179); 快扫窗口里再以前面几个角度画 3 道递减透明度的残影(0.5/0.3/
0.15), 形成扇形拖尾. 场景里的天然物体沿轴提亮只作辅助, 让物件在
光束下微微发亮, 不做大面积软辉光洗; 光束本身是主角. 圈内不再画
全片统一的淡金细线, 也不做软糊的辉光洗. 慢版每节气
2 秒, 共 48 秒, 由 city.json 的 pace 切换, 只改时长, 不改呈现.

节奏是停顿 + 快扫(见 plan.needle_angle): 每节前 0.7 秒(快扫)/
1.6 秒(慢版)针和画面静止, 后 0.2/0.4 秒针快速扫 30 度到下一节;
快扫窗口里场景先暗到约 15% 亮度、再切到下一节(已转好角度的)
画面、再亮回来——暗切(见 plan.cut_brightness), 不是交叉淡化,
更不是整幅画面跟着旋转 30 度; 每节画面按实测 axis 一次性转到当
节角度后全程冻住. 左侧文案(标题 + 日期)与表盘当前节高亮跟场景
暗切同步: 快扫窗口中点起就切到下一节(见 plan.caption_term),
不能等到下一节首帧, 否则扫中帧画面是新节、文案还是旧节. 停顿段内缩放、亮度、扭曲、标签大小、文案位置等
几何量全部冻结在停顿末帧的值(见 plan.hold_frame), 指针纹丝
不动, 只有蒸汽/水面/粒子等环境特效可以继续动; 快扫用 ease-out
(起步快), 扫起来像"啪"地一下. 缓慢放大、标签脉动、文案滑动会
让停顿段一直在动、停顿感全无, 禁止. 匀速转动和每节跳变的做法
都与样片不符, 禁止.
"""

import json, zipfile, subprocess as sp, os, sys, math, shutil
from pathlib import Path
import numpy as np, cv2 as c
from PIL import Image, ImageFont, ImageDraw
from plan import (beam_envelope, beam_strokes, caption_term, cut_brightness,
                  terms, prepare, PACE, default_cuts, needle_angle, HOLD_FRAMES,
                  hold_frame)

c.setNumThreads(2)
cfg = prepare(json.loads(Path("city.json").read_text(encoding="utf8")))
if cfg != json.loads(Path("board.json").read_text(encoding="utf8")):
    sys.exit("Run plan.py after changing city.json")
shots = cfg["shots"]
pace = cfg.get("pace", "fast")
TOTAL = PACE[pace]["total_frames"]
SECONDS = PACE[pace]["total_seconds"]
FPT = PACE[pace]["frames_per_term"]
name = cfg["city"] + "二十四节气"
if any(i in name for i in "/\\\0"):
    raise ValueError(name)
dest = name + ".mp4"
cuts = cfg.get("cuts", default_cuts(pace))
assert (
    len(cuts) == 25
    and cuts[0] == 0
    and cuts[-1] == TOTAL
    and all(type(i) == int for i in cuts)
    and min(np.diff(cuts)) >= 12
)
titles = [s["title"] for s in shots]


def asset(f):
    p = Path(f).resolve()
    if not p.is_relative_to(Path.cwd()) or not p.is_file():
        raise ValueError(f)
    return p


def run(*cmd):
    sp.run(cmd, check=True)


def verify():
    meta = json.loads(
        sp.check_output(
            ["ffprobe", "-v", "error", "-show_streams", "-of", "json", dest]
        )
    )
    v = next(s for s in meta["streams"] if s["codec_type"] == "video")
    a = next(s for s in meta["streams"] if s["codec_type"] == "audio")
    assert (v["width"], v["height"], int(v["nb_frames"])) == (1920, 1080, TOTAL)
    assert (
        abs(float(a["duration"]) - SECONDS) < 0.08
        and abs(float(v["duration"]) - SECONDS) < 0.04
    )
    run("ffmpeg", "-v", "error", "-xerror", "-i", dest, "-f", "null", "-")


if sys.argv[1] == "pack":
    verify()
    with zipfile.ZipFile(name + "工程.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for f in sorted(
            {"master.wav", "city.json", "board.json", "check.jpg", "clean.jpg"}
            | {s["file"] for s in shots}
        ):
            path = asset(f)
            z.write(path, path.relative_to(Path.cwd()))
        for f in ("render.py", "plan.py", "beats.py", "compose_music.py"):
            z.write(Path(__file__).with_name(f), f)
        z.writestr(
            "使用说明.txt",
            "安装 Python 3.10+、FFmpeg、Noto Serif CJK Bold。运行 python -m pip install numpy opencv-python-headless pillow astral tzdata\n在解压目录调整 city.json 后依次执行 python plan.py、python render.py preview、python render.py movie。字体可设置 FONT 和 FONT_INDEX。画面为艺术化重构。默认快扫版约 21.6 秒, pace 改为 slow 可出 48 秒慢版(需重做 master.wav)。",
        )
    sys.exit()
font = os.environ.get("FONT", "/usr/share/fonts/opentype/noto/NotoSerifCJK-Bold.ttc")
fi = int(os.environ.get("FONT_INDEX", 2 if font.lower().endswith(".ttc") else 0))
scenes = []
for s in shots:
    img = c.imread(str(asset(s["file"])))
    if img is None:
        raise ValueError(s["file"])
    h, w = img.shape[:2]
    panel = s["panel"]
    if panel == "left":
        img = img[:, : w // 2]
    elif panel == "right":
        img = img[:, w // 2 :]
    elif panel != "full":
        raise ValueError(panel)
    h, w = img.shape[:2]
    if abs(w / h - 1) > 0.08 or h < 440:
        raise ValueError("Need square panels at least 440px: " + s["file"])
    margin = max(3, round(h * 0.006))
    img = img[margin:-margin, margin:-margin]
    scenes.append(
        c.convertScaleAbs(img.astype("f") * np.array(s["light"]["tone"], dtype="f"))
    )


def point(a, r):
    return round(960 + r * math.sin(math.radians(a))), round(
        540 - r * math.cos(math.radians(a))
    )


def smooth(x):
    x = max(0, min(1, x))
    return x * x * (3 - 2 * x)


def smooth_arr(x):
    """向量版 smoothstep, 用于整幅图的掩膜计算."""
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


def ease_out(x):
    """ease-out: 起步快、收尾缓, 用于 0.2 秒快扫的暗切, 与
    plan.needle_angle 的快扫曲线同步, 扫起来像"啪"地一下."""
    x = max(0, min(1, x))
    return 1 - (1 - x) ** 3


def glyph(t, size):
    m = Image.new("L", (560, 340))
    d = ImageDraw.Draw(m)
    f = ImageFont.truetype(font, size * 4, index=fi)
    for j, s in enumerate(t):
        d.text((280 + (j - 0.5) * size * 4.65, 170), s, font=f, fill=255, anchor="mm")
    b = m.getbbox()
    return c.resize(
        np.array(m.crop(b)),
        (round((b[2] - b[0]) / 4), round((b[3] - b[1]) / 4)),
        interpolation=c.INTER_AREA,
    )


letters = [[glyph(t, size) for size in (28, 46)] for t in terms]
Y, X = np.mgrid[-73:74, -95:96].astype("f")
halo = np.exp(-((X / 58) ** 2 + (Y / 36) ** 2) * 1.65)[:, :, None]
R = 350
dial = np.zeros((806, 806), np.uint8)
c.circle(dial, (403, 403), R, 64, 1, c.LINE_AA)
for j in range(120):

    def local(r):
        x, y = point(j * 3, r)
        return x - 557, y - 137

    c.line(
        dial,
        local(R - 1),
        local(R - (15 if j % 10 == 0 else 8 if j % 5 == 0 else 4)),
        155 if j % 10 == 0 else 86 if j % 5 == 0 else 47,
        1,
        c.LINE_AA,
    )
    if j % 10 == 0:  # 每 30 度一个节气刻度点
        c.circle(dial, local(R), 2, 190, -1, c.LINE_AA)


def captions(k):
    tile = Image.new("RGBA", (340, 600))
    d = ImageDraw.Draw(tile)

    def f(z):
        return ImageFont.truetype(font, z, index=fi)

    d.rounded_rectangle((135, 47, 205, 117), radius=6, fill=(155, 39, 25, 232))
    d.rounded_rectangle(
        (140, 52, 200, 112), radius=4, outline=(253, 207, 152, 190), width=1
    )
    for j, u in enumerate(cfg["seal"]):
        d.text(
            (
                170,
                82 + (j - (len(cfg["seal"]) - 1) / 2) * min(29, 58 / len(cfg["seal"])),
            ),
            u,
            font=f(min(27, 55 // len(cfg["seal"]))),
            anchor="mm",
            fill=(255, 236, 201),
        )
    d.line((170, 135, 170, 171), fill=(242, 202, 142, 185), width=1)
    for j, u in enumerate(titles[k]):
        d.text(
            (170, 212 + min(66, 246 // (len(titles[k]) - 1)) * j),
            u,
            font=f(50),
            anchor="mm",
            fill=(255, 244, 215),
        )
    bottom = 212 + min(246, 66 * (len(titles[k]) - 1))
    d.line((148, bottom + 57, 192, bottom + 57), fill=(255, 214, 153), width=2)
    d.text(
        (170, bottom + 99),
        f"{shots[k]['term']} {shots[k]['period']}",
        font=f(24),
        anchor="mm",
        fill=(251, 216, 165),
    )
    return np.array(tile)[:, :, [2, 1, 0, 3]]


tiles = [captions(k) for k in range(24)]
xx, yy = np.meshgrid(np.arange(-576, 576, dtype="f"), np.arange(-324, 324, dtype="f"))
rad = np.hypot(xx, yy)
vign = (
    0.27
    + 0.77 * np.exp(-((xx / 458) ** 2 + (yy / 338) ** 2) * 1.35)
    - 0.16 * np.exp(-(((rad - 236) / 46) ** 2))
)
leftshade = 1 - 0.61 * np.exp(-(((xx + 426) / 90) ** 2) - (yy / 242) ** 4)
rng = np.random.default_rng(354)
particles = rng.random((280, 5)).tolist()


def scene(k, p, q, ang):
    """渲染第 k 节的一帧. ang 为停顿 + 快扫的针角(表盘角度, 0=正上方,
    顺时针, 见 plan.needle_angle), 旋转角 theta 由 ang 算出, 每节画面
    按实测 axis 一次性转到当节角度; 沿主轴只做收敛的轻提亮, 让物件
    在光束下微微发亮, 光束本身(见 make)才是主角, 不做大面积软辉光洗."""
    img = scenes[k]
    H, W = img.shape[:2]
    shot = shots[k]
    fxname = shot["fx"]
    ax, ay, bx, by = shot["axis"]
    theta = np.deg2rad(ang - 90) - np.arctan2((by - ay) * H, (bx - ax) * W)
    # 停顿段几何冻结(见 plan.hold_frame): 停顿段内缩放、亮度、扭曲
    # 全部取停顿末帧的值, 指针和场景几何纹丝不动. t_geo 是几何时间
    # (水面/沸腾扭曲会带动指针, 随几何冻住); t 是特效时间, 蒸汽/
    # 粒子等环境氛围继续动, 不带动指针.
    p_geo, q_geo = hold_frame(p, q, pace)
    u = p_geo / (p_geo + q_geo)
    t = p / 30
    t_geo = p_geo / 30
    zoom = 1 + 0.080 * u + 0.026 * math.exp(-p_geo / 2.6) + 0.014 * math.exp(-q_geo / 1.8)
    scale = min(W, H) / 720 / shot["zoom"] / zoom
    x = (xx * math.cos(theta) + yy * math.sin(theta)) * scale
    y = (-xx * math.sin(theta) + yy * math.cos(theta)) * scale
    if shot["flip"]:
        y = -y
    if fxname in ("water", "wake"):
        gate = (
            np.clip((abs(y) - 74) / 54, 0, 1)
            if fxname == "water"
            else np.clip((rad - 69) / 70, 0, 1)
        )
        y += np.sin(x * 0.115 - t_geo * 5 + np.sin(y * 0.04)) * gate * 1.8
        x += np.cos(y * 0.16 + t_geo * 4 + np.sin(x * 0.09)) * gate * 1.7
    if fxname == "boil":
        y += (
            np.sin(x * 0.28 + t_geo * 7)
            * np.sin(y * 0.23 + t_geo * 5)
            * np.clip((rad - 99) / 40, 0, 1)
            * np.clip((256 - rad) / 20, 0, 1)
            * 1.35
        )
    if fxname == "tea":
        r = np.hypot(x - 61, y)
        x += np.cos(r * 0.22 - t_geo * 13) * np.clip((94 - rad) / 22, 0, 1) * 1.2
    x += ax * W
    y += ay * H
    border = np.minimum(np.minimum(x, W - x), np.minimum(y, H - y))

    def bend(z, w):
        return np.where(
            z < 70,
            70 + 66 * np.tanh((z - 70) / 66),
            np.where(z > w - 70, w - 70 + 66 * np.tanh((z - w + 70) / 66), z),
        )

    x = bend(x, W)
    y = bend(y, H)
    bg = c.remap(img, x, y, c.INTER_CUBIC, borderMode=c.BORDER_REFLECT_101)
    fall = np.clip((border + 45) / 145, 0, 1)
    blurred = c.resize(
        c.GaussianBlur(c.resize(bg, (144, 81)), (13, 13), 3), (1152, 648)
    )
    mix = (1 - fall)[:, :, None]
    # 暗色电影感: 整体压暗, 保留中央高光(亮度因子随几何冻住, 停顿
    # 段内不再漂移)
    bg = c.convertScaleAbs(
        (bg * (1 - mix) + blurred * mix)
        * ((0.62 + 0.38 * fall) * vign * leftshade * (1 + 0.13 * math.exp(-p_geo / 3)) * 0.86)[
            :, :, None
        ]
    )
    # 物件沿轴提亮(辅助, 收敛): 只在物体像素上(按存在度调制)微微发亮,
    # 不做大面积软辉光洗; 光束本身(见 make)才是主角, 是全画面最亮的东西.
    # 缓冲区 1152x648, 表盘半径约 210, 物体约伸到 330.
    ar = math.radians(ang)
    s = xx * math.sin(ar) - yy * math.cos(ar)  # 沿针方向坐标, 0=表心
    d = xx * math.cos(ar) + yy * math.sin(ar)  # 到针轴的垂直距离
    lum = bg.astype("f").mean(axis=2)
    sn_a, cs_a = math.sin(ar), math.cos(ar)
    s_pos = np.arange(0, 381, dtype="f")

    def _sample(offsets):
        # 沿针轴在横向偏移 offsets 处采样, 返回像素坐标
        xs = s_pos[:, None] * sn_a + offsets[None, :] * cs_a
        ys = -s_pos[:, None] * cs_a + offsets[None, :] * sn_a
        return (
            np.clip((576 + xs).astype(int), 0, 1151),
            np.clip((324 + ys).astype(int), 0, 647),
        )

    px_c, py_c = _sample(np.arange(-6, 7, dtype="f"))
    px_s, py_s = _sample(
        np.concatenate([np.arange(-24, -13, dtype="f"), np.arange(14, 25, dtype="f")])
    )
    band_lum = lum[py_c, px_c]  # (381, 13), 中心带亮度
    band_col = bg[py_c, px_c]   # (381, 13, 3) BGR
    # 细物件(枝条、筷子)在 13 像素宽的带里只占几像素, 带均值会被背
    # 景稀释、存在度算不出来; 取带内最亮的 4 个像素均值当物体亮度,
    # 颜色取带内最亮点, 两侧背景取中位数, 再扣 8 的噪声底.
    top4 = np.sort(band_lum, axis=1)[:, -4:]
    prof_c = top4.mean(axis=1)
    prof_b = np.median(lum[py_s, px_s], axis=1)
    amax = np.argmax(band_lum, axis=1)
    col_s = band_col[np.arange(381), amax]  # (381, 3) BGR, 物体颜色
    obj = np.clip((prof_c - prof_b - 8.0) / 40.0, 0, 1)
    ker = np.exp(-0.5 * (np.arange(-18, 19) / 6.0) ** 2)
    ker /= ker.sum()
    obj = np.convolve(np.pad(obj, (18, 18), mode="edge"), ker, mode="valid")
    idx = np.clip(np.round(s).astype(int), 0, 380)
    prof = obj[idx]
    col = col_s[idx]
    cmax = col.max(axis=2, keepdims=True)
    tint = np.where(cmax > 12, col / np.maximum(cmax, 12.0), 1.0)
    beam_col = (0.72 * tint + 0.28) * 255.0  # 提亮成色: 偏白但保留物体色相
    env = 0.35 + 0.65 * np.exp(-np.clip(s, 0, None) / 220.0)
    gate = smooth_arr(s / 25.0) * (1 - smooth_arr((s - 330.0) / 50.0))
    core = prof * np.exp(-((d / 5.5) ** 2)) * env * gate
    halo = prof * np.exp(-((d / 13.0) ** 2)) * env * gate
    glow = core + 0.55 * halo
    bloom = c.GaussianBlur(glow.astype("f"), (0, 0), 26)
    add = (glow + 0.6 * bloom)[:, :, None] * beam_col * 0.4
    # 物体本身提亮: 只在物体像素上(按存在度调制), 不平铺均匀亮色
    lift = 1 + 0.3 * prof * np.exp(-((d / 9.0) ** 2)) * env * gate
    bg = c.convertScaleAbs(np.clip(bg.astype("f") * lift[:, :, None] + add, 0, 255))
    fx = np.zeros_like(bg)
    if fxname in ("steam", "boil", "tea"):
        mist = np.zeros((324, 576), np.uint8)
        for i, (a, b, d, e, f) in enumerate(particles[:120]):
            u = (b + t * (0.35 + d * 0.1)) % 1
            sx = (
                288
                + (a - 0.5) * (120 if fxname == "boil" else 64)
                + 14 * math.sin(4 * u + 6 * f + t)
            )
            sy = 170 - u * 145
            c.circle(
                mist,
                (int(sx), int(sy)),
                int(5 + 11 * u),
                int(54 * math.sin(u * math.pi) * e),
                -1,
            )
        smoke = c.resize(c.GaussianBlur(mist, (41, 41), 9), (1152, 648))
        fx[:] = smoke[:, :, None]
    if fxname in ("water", "wake", "dust", "lantern"):
        for i, (a, b, d, e, f) in enumerate(particles[:88]):
            px = int(a * 1152 + 6 * math.sin(t * 2 + f * 6))
            py = int((b * 648 - 17 * t) % 648)
            c.circle(
                fx,
                (px, py),
                1 + int(d**4 * 2),
                tuple(np.array([54, 165, 242]) * (0.3 + 0.3 * math.sin(t * 4 + e * 6))),
                -1,
                c.LINE_AA,
            )
    if fxname == "lantern":
        for j in range(7):
            px, py = point(ang, round((58 + 49 * j) * 1.38 * zoom))
            c.circle(
                fx,
                (int(0.6 * px), int(0.6 * py)),
                11,
                (4, 24 + 19 * math.sin(t * 6 - j), 59 + 40 * math.sin(t * 6 - j)),
                -1,
                c.LINE_AA,
            )
    if fxname == "boil":
        for a, b, d, e, f in particles[:180]:
            r = 113 + a * 102
            u = (b + t * (1.2 + f)) % 1
            px = int(576 + r * math.cos(6.28 * e))
            py = int(324 + r * math.sin(6.28 * e))
            c.circle(
                fx,
                (px, py),
                int(2 + u * 5),
                tuple(np.array([41, 100, 150]) * math.sin(u * 3.14)),
                1,
                c.LINE_AA,
            )
    fx = c.GaussianBlur(fx, (7, 7), 0.85)
    if fxname == "lantern":
        fx = c.addWeighted(fx, 1.5, c.GaussianBlur(fx, (19, 19), 4), 3, 0)
    return c.resize(c.add(bg, fx), (1920, 1080), interpolation=c.INTER_CUBIC)


def term_scene(kk, n, ang):
    """第 kk 节在全局帧 n 的画面, 针角为当节固定角度 ang. p/q 钳在
    节内, 暗切时下一节的 p 会短暂越界, 钳住可避免缩放跳变."""
    p = n - cuts[kk]
    q = cuts[kk + 1] - n
    p = min(max(p, 0), FPT - 1)
    q = min(max(q, 0), FPT - 1)
    return scene(kk, p, q, ang)


HOLD = HOLD_FRAMES[pace]
SWEEP = FPT - HOLD  # 快扫版 6 帧(0.2 秒), 慢版 12 帧(0.4 秒)


def frame_scene(n):
    """全局帧 n 的场景. 每节画面按实测 axis 一次性转到当节角度后全程
    冻住, 场景不跟着针旋转; 快扫窗口内场景先暗到约 15% 亮度、再切到
    下一节(已转好角度的)画面、再亮回来——暗切(见 plan.cut_brightness),
    不是交叉淡化、不是旋转过渡."""
    k = min(23, n // FPT)
    f = n - cuts[k]
    ang_k = (k % 12) * 30.0
    if k < 23 and f >= HOLD:
        which, factor = cut_brightness(f, pace)
        kk = k + which
        ang = ang_k if which == 0 else (kk % 12) * 30.0
        img = term_scene(kk, n, ang)
        if factor < 1.0:
            img = c.convertScaleAbs(img, alpha=factor)
        return img
    return term_scene(k, n, ang_k)


def make(img, k, n):
    p = n - cuts[k]
    q = cuts[k + 1] - n
    # 文案所属节气与场景暗切同步(见 plan.caption_term): 快扫窗口
    # 中点之后场景已是下一节, 左侧文案(标题 + 日期同属一张 tile)
    # 与表盘当前节高亮必须同帧切到下一节, 不能等到下一节首帧.
    # 不透明度包络仍按本节 p/q 算, 只换内容, 其余不动.
    cap_k = caption_term(k, p, pace)
    # 停顿段冻结: 标签大小、标签光晕、文案淡入全部取停顿末帧的值,
    # 文案位置固定不再滑动; 否则停顿段内标签脉动 + 文案滑动, 画面
    # 一直在动, 停顿感全无.
    p_geo, _ = hold_frame(p, q, pace)
    fade = smooth((n + 1) / 6) * smooth((TOTAL - 2 - n) / 17)
    col = np.array(shots[k]["light"]["beam"], dtype="f")
    tint = col / 255
    # 停顿 + 快扫的针角(见 plan.needle_angle): 每节前 HOLD 帧静止指
    # 当前节, 后 SWEEP 帧快扫 30 度到下一节; 表盘每圈 12 节.
    ang = needle_angle(n, pace)
    im = frame_scene(n)
    if n > TOTAL - 20 or n < 4:
        im = c.convertScaleAbs(im, alpha=smooth((n + 2) / 6) * smooth((TOTAL - 1 - n) / 18))
    if not fade:
        return im
    ring = dial.copy()
    roi = im[137:943, 557:1363]
    # 表盘细圈用中性灰, 不跟光束色走(光束色只属于光束和当前节标签光晕)
    ring_tint = np.array([0.82, 0.82, 0.82], dtype="f")
    c.add(roi, (ring[:, :, None] * (ring_tint * 0.88 * fade)).astype("uint8"), dst=roi)
    # 光束指针(样片 10fps 实测): 一道细而亮的光束, 从表心亮点出发直指
    # 当节标签, 是全画面最亮的东西. 芯线 4 像素近白, 外包两层模糊光晕
    # (sigma 约 6 和约 18, 低透明度); 颜色按节取 light.beam(已按物件调
    # 过, 每节不同); 亮度包络见 plan.beam_envelope: 刚到达 1.0, 停顿段
    # 内缓慢衰到约 0.78. 快扫窗口里再以前面几个角度画 3 道递减透明度的
    # 残影(0.5/0.3/0.15), 形成扇形拖尾. 场景不转、光束自己扫.
    beam = np.zeros((910, 910), np.uint8)
    env = beam_envelope(p, pace) * fade

    def bp(r, ang_b):
        x, y = point(ang_b, r)
        return x - 505, y - 85

    strokes = [(ang_b, inten * fade)
               for ang_b, inten in beam_strokes(n, pace)]
    for ang_b, inten in strokes:
        c.line(beam, bp(10, ang_b), bp(404, ang_b),
               int(round(255 * inten)), 4, c.LINE_AA)
    c.circle(beam, (455, 455), 6, int(round(255 * env)), -1, c.LINE_AA)
    core = beam.astype("f")
    halo6 = c.GaussianBlur(core, (0, 0), 6)
    halo18 = c.GaussianBlur(core, (0, 0), 18)
    # 芯近白(只带一点光色), 光晕按节取色
    core_col = 0.72 + 0.28 * tint
    add = (core[:, :, None] * core_col
           + halo6[:, :, None] * (0.5 * tint)
           + halo18[:, :, None] * (0.22 * tint))
    roi = im[85:995, 505:1415]
    c.add(roi, np.clip(add, 0, 255).astype("uint8"), dst=roi)
    # 表盘每圈 12 个名、30 度一格: 前半圈春夏(0-11 节), 后半圈秋冬
    # (12-23 节), 立春/立秋在正上方. 大暑 -> 立秋的快扫窗口里两组
    # 标签淡入淡出, 在 10.8 秒(快扫版)处完成切换.
    half = 0 if k < 12 else 1
    if k == 11 and p >= HOLD:
        u = ease_out((p - HOLD + 1) / SWEEP)
        half_fade = [1 - u, u]
    else:
        half_fade = [1.0 if h == half else 0.0 for h in (0, 1)]
    for h in (0, 1):
        if half_fade[h] <= 0:
            continue
        for j in range(12):
            gj = h * 12 + j
            active = gj == cap_k
            x, y = point(30 * j, 392)
            zone = im[y - 73 : y + 74, x - 95 : x + 96]
            g = letters[gj][int(active)]
            if active:
                scale = 1 + 0.14 * math.exp(-p_geo / 4) * math.sin(p_geo * 0.7)
                g = c.resize(g, None, fx=scale, fy=scale, interpolation=c.INTER_CUBIC)
            hh, w = g.shape
            mask = np.zeros((147, 191), np.uint8)
            mask[73 - hh // 2 : 73 - hh // 2 + hh, 95 - w // 2 : 95 - w // 2 + w] = g
            temp = zone.astype("f") * (1 - halo * (0.98 if active else 0.65) * fade)
            if active:
                temp += halo * col * (0.065 + 0.16 * math.exp(-p_geo / 5)) * fade
                temp += c.GaussianBlur(mask, (25, 25), 5)[:, :, None] * tint * 0.62 * fade
            alpha = mask[:, :, None] * (fade * half_fade[h] * (1 if active else 0.77) / 255)
            zone[:] = np.minimum(
                255,
                temp * (1 - alpha)
                + alpha * ([247, 254, 255] if active else [215, 225, 229]),
            )
    tile = tiles[cap_k]
    tx = 80
    ty = 235  # 文案位置固定: 停顿段内不再滑动, 只原地淡入
    roi = im[ty : ty + 600, tx : tx + 340]
    opacity = tile[:, :, 3:4] * (
        fade * smooth((p_geo + 3) / 10) * smooth((q + 2) / 8) / 255
    )
    roi[:] = roi * (1 - opacity) + tile[:, :, :3] * opacity
    return im


def grid(arr, n, size):
    a = [c.resize(im, size, interpolation=c.INTER_AREA) for im in arr]
    return np.vstack([np.hstack(a[i : i + n]) for i in range(0, len(a), n)])


mode = sys.argv[1]
if mode == "preview":
    for clean in (True, False):
        samples = [
            (
                scene(k, FPT // 2, cuts[k + 1] - cuts[k] - FPT // 2,
                      needle_angle(cuts[k] + FPT // 2, pace))
                if clean
                else make(None, k, cuts[k] + FPT // 2)
            )
            for k in range(24)
        ]
        c.imwrite("clean.jpg" if clean else "check.jpg", grid(samples, 6, (480, 270)))
elif mode == "inspect":
    k = int(sys.argv[2])
    assert 0 <= k < 24
    c.imwrite(
        "inspect-%02d.jpg" % k,
        grid(
            [
                make(None, k, n)
                for n in (cuts[k] + 2, (cuts[k] + cuts[k + 1]) // 2, cuts[k + 1] - 4)
            ],
            1,
            (960, 540),
        ),
    )
elif mode == "movie":
    audio = asset("master.wav")
    duration = float(
        sp.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "csv=p=0",
                audio,
            ]
        )
    )
    if duration < SECONDS - 0.2:
        raise ValueError("Score too short")
    with sp.Popen(
        [
            "ffmpeg",
            "-y",
            "-loglevel",
            "error",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "bgr24",
            "-s",
            "1920x1080",
            "-r",
            "30",
            "-i",
            "-",
            "-i",
            str(audio),
            "-map",
            "0:v",
            "-map",
            "1:a",
            "-af",
            f"apad,atrim=duration={SECONDS},afade=t=out:st={SECONDS - 0.28:.2f}:d=0.28",
            "-c:a",
            "aac",
            "-b:a",
            "256k",
            "-c:v",
            "libx264",
            "-threads",
            "5",
            "-crf",
            "16",
            "-preset",
            "veryfast",
            "-pix_fmt",
            "yuv420p",
            "-movflags",
            "+faststart",
            dest,
        ],
        stdin=sp.PIPE,
    ) as proc:
        for k in range(24):
            for n in range(cuts[k], cuts[k + 1]):
                proc.stdin.write(make(None, k, n).tobytes())
        proc.stdin.close()
        if proc.wait():
            raise RuntimeError("encode failed")
    verify()
else:
    sys.exit("Use preview, inspect N, movie, or pack")
