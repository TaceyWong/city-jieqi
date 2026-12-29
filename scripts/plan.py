"""Build and verify the production manifest for 城市二十四节气.

节气日期按太阳视黄经计算: 立春 315 度起, 每 15 度一个节气,
用 astral 的太阳视黄经逐日采样 + 线性插值找出交节瞬间,
再换算成当地时区的日期. 与官方历表对照, 2026 年立春 2 月 4 日、
冬至 12 月 22 日, 误差在 1 天以内属正常(交节时刻靠近午夜时
日期可能差 1 天, 以紫金山天文台发布的时刻为准).

表盘(样片实测): 每圈只排 12 个节气名, 30 度一格, 立春/立秋在
正上方; 前半圈春夏 12 节, 后半圈秋冬 12 节, 针转两圈. 节气角度
angle = (序号 % 12) * 30, 不是序号 * 15.
指针是一道细而亮的光束(样片 10fps 实测), 不是物件本身: 芯线
3-4 像素近白, 外包两层模糊光晕, 从表心亮点出发直指当节标签,
是全画面最亮的东西; 颜色按节取 light.beam(已按物件调过, 每节
不同); 亮度刚到达时 1.0, 停顿段内缓慢衰到约 0.78(见 beam_envelope);
快扫窗口里再画 3 道递减透明度的残影, 形成扇形拖尾. 物件沿轴提
亮只作辅助, 让物件在光束下微微发亮, 不做大面积软辉光洗.
节奏是停顿 + 快扫: 每节前 0.7 秒(快扫)/1.6 秒(慢版)针和画面
静止, 后 0.2/0.4 秒针快速扫 30 度到下一节; 快扫窗口里场景先暗
到约 15% 亮度、再切到下一节(已转好角度的)画面、再亮回来——暗
切(见 cut_brightness), 不是交叉淡化, 更不是整幅画面跟着旋转
30 度. 每节画面按实测 axis 一次性转到当节角度后全程冻住.
停顿段内缩放、亮度、扭曲等几何量全部冻结在停顿末帧的值(见
hold_frame), 否则指针尖会一直 creep、停顿感全无; 快扫用
ease-out(起步快), 扫起来像"啪"地一下, 不能用 smoothstep 首尾
缓动. 匀速转动和每节跳变的做法都与样片不符, 禁止.
"""

import json, sys, math, datetime as dt
from pathlib import Path
from zoneinfo import ZoneInfo
from astral import Observer
from astral.sun import elevation, azimuth, sun_apparent_long

terms = "立春 雨水 惊蛰 春分 清明 谷雨 立夏 小满 芒种 夏至 小暑 大暑 立秋 处暑 白露 秋分 寒露 霜降 立冬 小雪 大雪 冬至 小寒 大寒".split()
longitudes = [315, 330, 345, 0, 15, 30, 45, 60, 75, 90, 105, 120,
              135, 150, 165, 180, 195, 210, 225, 240, 255, 270, 285, 300]
seasons = ["春", "夏", "秋", "冬"]
kinds = "地标 街巷 美食 技艺 器物 服饰 生态 交通 表演 生活".split()
effects = "water wake steam boil tea lantern dust none".split()

# 播放速度: 快扫版默认 24 x 0.9 秒 = 21.6 秒(648 帧), 慢版 24 x 2 秒 = 48 秒(1440 帧)
PACE = {
    "fast": dict(seconds_per_term=0.9, frames_per_term=27,
                 total_frames=648, total_seconds=21.6),
    "slow": dict(seconds_per_term=2.0, frames_per_term=60,
                 total_frames=1440, total_seconds=48.0),
}
FPS = 30

# 停顿 + 快扫的针角分段: 每节前 HOLD 帧静止, 后 SWEEP 帧快扫 30 度.
HOLD_FRAMES = {"fast": 21, "slow": 48}  # 0.7 秒 / 1.6 秒


def _smooth(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _ease_out(x):
    """ease-out: 起步快、收尾缓. 快扫 0.2 秒内针要像"啪"地一下到位,
    不能用 smoothstep 首尾缓动(扫起来像滑过去, 没有停顿感)."""
    x = max(0.0, min(1.0, x))
    return 1 - (1 - x) ** 3


def hold_frame(p, q, pace="fast"):
    """停顿段几何冻结: 返回几何计算用的 (p_geo, q_geo).

    停顿段(每节前 HOLD 帧)内缩放、亮度、扭曲全部取停顿末帧的值,
    指针和场景几何纹丝不动——否则缓慢放大 + 亮度漂移会让指针尖
    一直 creep, 停顿感全无. 快扫段恢复真实 p/q, 与停顿末帧连续
    衔接(停顿末 u=(HOLD-1)/(FPT-1), 快扫首 u=HOLD/(FPT-1), 无跳变).
    """
    fpt = PACE[pace]["frames_per_term"]
    hold = HOLD_FRAMES[pace]
    if p < hold:
        return hold - 1, fpt - hold
    return p, q


def beam_envelope(p, pace="fast"):
    """光束亮度包络(样片 10fps 实测): 刚到达一节时 1.0, 停顿段内缓慢
    衰到约 0.78(实测针角亮度 232 -> 179); 快扫段保持 0.78."""
    hold = HOLD_FRAMES[pace]
    if p < hold:
        return 1.0 - 0.22 * (p / max(1, hold - 1))
    return 0.78


def cut_brightness(f, pace="fast"):
    """快扫窗口内的场景亮度与切点(样片实测: 场景先暗下去接近全黑、
    再切到下一节, 不是交叉淡化、不是整幅旋转): 返回 (which, factor),
    which=0 当前节、1 下一节. 前半段亮度 1 -> 0.15, 中点切, 后半段
    0.15 -> 1."""
    hold = HOLD_FRAMES[pace]
    fpt = PACE[pace]["frames_per_term"]
    u = _ease_out((f - hold + 1) / (fpt - hold))
    if u < 0.5:
        return 0, 1 - 0.85 * (u / 0.5)
    return 1, 0.15 + 0.85 * ((u - 0.5) / 0.5)


def caption_term(k, f, pace="fast"):
    """左侧文案(标题 + 日期)所属的节气序号.

    文案必须与场景暗切同步(见 cut_brightness): 快扫窗口中点
    (u=0.5)之后场景已切到下一节, 文案必须同帧切到下一节, 不能
    等到下一节首帧才换——否则扫中帧画面是新节、文案还是旧节.
    标题和日期同属一张 tile, 一起切. 末节无下一节, 恒返回 23.
    """
    if k >= 23 or f < HOLD_FRAMES[pace]:
        return k
    return k + cut_brightness(f, pace)[0]


def beam_strokes(n, pace="fast"):
    """光束描画(样片实测): 返回 [(角度, 强度)].
    停顿段: 只有主束, 角度为当节角, 强度按 beam_envelope 衰减;
    快扫段: 主束(当前扫到角, 强度 0.78) + 3 道残影, 在主束后方
    8/16/24 度、透明度 0.5/0.3/0.15, 形成扇形拖尾."""
    fpt = PACE[pace]["frames_per_term"]
    hold = HOLD_FRAMES[pace]
    k = min(23, n // fpt)
    f = n - k * fpt
    a = needle_angle(n, pace)
    env = beam_envelope(f, pace)
    if f < hold:
        return [(a, env)]
    base = (k % 12) * 30.0
    return [(a, env)] + [
        (max(base, a - 8 * j), env * w)
        for j, w in enumerate((0.5, 0.3, 0.15), start=1)
    ]


def needle_angle(n, pace="fast"):
    """第 n 帧(全局帧号)的针角(度, 0=正上方, 顺时针).

    表盘每圈 12 节、30 度一格, 前半圈春夏、后半圈秋冬, 针转两圈:
    第 k 节静止时针指 (k % 12) * 30 度; 每节最后 SWEEP 帧内针快扫
    30 度到下一节角度, 到下一节首帧正好到位, 全程无跳变. 快扫用
    ease-out(起步快): 第 1 帧就扫过 40%, 第 2 帧过 70%.
    """
    fpt = PACE[pace]["frames_per_term"]
    hold = HOLD_FRAMES[pace]
    k = min(23, n // fpt)
    f = n - k * fpt
    base = (k % 12) * 30.0
    if f < hold:
        return base
    return base + 30.0 * _ease_out((f - hold + 1) / (fpt - hold))


def default_cuts(pace="fast"):
    """25 个切点: 0 和总帧首尾, 每节气一格."""
    fpt = PACE[pace]["frames_per_term"]
    total = PACE[pace]["total_frames"]
    return list(range(0, total + 1, fpt))


def _juliancentury(d):
    """儒略世纪: d 为 date, 取当天 0 时 UT."""
    jd = d.toordinal() + 1721424.5
    return (jd - 2451545.0) / 36525.0


def apparent_longitude(d):
    """太阳视黄经(度, 0-360), d 为 date, 取当天 0 时 UT."""
    return sun_apparent_long(_juliancentury(d)) % 360


def term_dates(year, zone="Asia/Shanghai"):
    """返回当年 24 节气 [(节气名, 黄经, 当地日期 date, 当地交节时刻 HH:MM)].

    周期从当年立春(2 月)到次年大寒(1 月). 逐日采样视黄经并展开
    成单调递增序列, 每个节气取第一个达到目标黄经的时刻, 线性插值.
    """
    tz = ZoneInfo(zone)
    start = dt.date(year, 1, 1)
    days = 420
    longs = [apparent_longitude(start + dt.timedelta(days=i)) for i in range(days + 1)]
    unwrapped = [longs[0]]
    for i in range(1, len(longs)):
        unwrapped.append(unwrapped[-1] + (longs[i] - longs[i - 1]) % 360)
    out = []
    prev_u = unwrapped[0]
    for name, lon in zip(terms, longitudes):
        step = (lon - prev_u % 360) % 360
        target_u = prev_u + step
        j = next(i for i, u in enumerate(unwrapped) if u >= target_u)
        if j == 0:
            frac = 0.0
        else:
            frac = (target_u - unwrapped[j - 1]) / (unwrapped[j] - unwrapped[j - 1])
        instant_utc = (dt.datetime.combine(start + dt.timedelta(days=j - 1),
                                           dt.time(0, 0), dt.timezone.utc)
                       + dt.timedelta(days=frac))
        local = instant_utc.astimezone(tz)
        out.append((name, lon, local.date(), local.strftime("%H:%M")))
        prev_u = target_u
    return out


def aim_text(angle):
    """把表盘角度(立春为正上方 0 度, 顺时针)写成钟点方向."""
    if angle % 30 == 0:
        h = int(angle // 30) % 12 or 12
        return f"{h} o'clock straight"
    h = int(angle // 30) % 12 or 12
    return f"{h}:30 direction"


def light(obs, t):
    """沿用十二时辰版的太阳高度 -> 布光提示, 取节气日当地正午."""
    h = elevation(obs, t)
    az = azimuth(obs, t)
    rising = elevation(obs, t + dt.timedelta(minutes=10)) > h
    if h < -12:
        mode = "深蓝夜色, 局部暖灯与反光"
        tone = [1.09, 0.97, 0.94]
        beam = [235, 212, 166]
    elif h < -3:
        mode = "暮蓝初灯, 冷暖交错"
        tone = [1.09, 1, 0.98]
        beam = [237, 223, 200]
    elif h < 10:
        mode = "低角度金色晨光, 细长投影" if rising else "落日逆光, 橘红边缘与长影"
        tone = [0.88, 0.99, 1.09]
        beam = [130, 199, 255]
    elif h < 33:
        mode = "清晨斜光, 通透柔亮" if rising else "午后暖斜光, 纹理清晰"
        tone = [0.95, 1, 1.045]
        beam = [154, 219, 255]
    else:
        mode = "上午明亮自然光" if rising and t.hour < 12 else "高位日光, 影子短而清楚"
        tone = [1, 1.01, 1.01]
        beam = [194, 237, 255]
    return dict(elevation=round(h, 1), azimuth=round(az, 1), cue=mode,
                tone=tone, beam=beam)


def prepare(p):
    assert 1 <= len(p["city"]) <= 16 and 1 <= len(p["seal"]) <= 4
    assert -90 <= p["lat"] <= 90 and -180 <= p["lon"] <= 180
    pace = p.get("pace", "fast")
    assert pace in PACE, f"pace 只能是 fast 或 slow, 不是 {pace}"
    year = int(p["year"])
    obs = Observer(p["lat"], p["lon"])
    tz = ZoneInfo(p["zone"])
    dates = term_dates(year, p["zone"])
    shots = p["shots"]
    assert len(shots) == 24 and len({s["title"] for s in shots}) == 24, "需要二十四个不同意象"
    assert len({s["kind"] for s in shots}) >= 6, "至少六类意象"
    for k, s in enumerate(shots):
        name, lon, date, moment = dates[k]
        assert s["term"] == name, (k, s["term"], name)
        assert s["date"] == str(date), (k, s["date"], date)
        assert s["longitude"] == lon, (k, s)
        assert 2 <= len(s["title"]) <= 5, (k, s)
        assert (s["kind"] in kinds and s["fx"] in effects
                and s["scene"].strip() and s["line"].strip()), s
        assert s["source"].startswith(("https://", "http://", "用户提供:")), s
        t = dt.datetime.combine(date, dt.time(12, 0), tz)
        s["light"] = light(obs, t)
        # 光束颜色: 默认取正午光线算出的 light.beam; 但那是场景光色,
        # 每节几乎一样. city.json 里每节可写 "beam": [B, G, R] 按物件
        # 指定光束色(谷雨绿黄、惊蛰青色、雨水白色、大暑白色、立秋金色
        # 等), 写了就优先用它, prepare() 只校验格式不改值.
        if "beam" in s:
            b = s["beam"]
            assert (isinstance(b, list) and len(b) == 3
                    and all(isinstance(v, int) and 0 <= v <= 255 for v in b)), s
            s["light"]["beam"] = list(b)
        s["angle"] = (k % 12) * 30  # 表盘每圈 12 节, 30 度一格, 两圈
        s["season"] = seasons[k // 6]
        s["period"] = date.strftime("%m-%d")
        s["moment"] = moment
        x, y, X, Y = s["axis"]
        assert all(0 <= a <= 1 for a in s["axis"]) and ((x - X) ** 2 + (y - Y) ** 2) > 0.025
        # axis 必须按生成好的实图逐张目视实测后填写, 模板默认值
        # [0.5, 0.5, 0.96, 0.5] 只是占位, 原样保留就是没测, 直接报错.
        # 实测: 在实图上找到从基部出发的单一线性主轴, 基部为 (x, y),
        # 方向角 phi(像素坐标, x 向右、y 向下, atan2(dy, dx)), 第二点
        # 写 (x + 0.46*cos phi, y + 0.46*sin phi). 没有清晰主轴的图
        # 必须重生成, 不得编一个 axis 蒙过去.
        assert list(s["axis"]) != [0.5, 0.5, 0.96, 0.5], \
            f"axis 未实测: {s['term']} 仍是模板默认值, 请按实图目视测量后填写"
        assert 0.55 <= s["zoom"] <= 1.65
        s["prompt"] = (
            f"""Create a square fine-art documentary photograph of {p['city']}. {s['scene']}. {s['light']['cue']}. Dark cinematic grade, deep shadows, muted warm highlights, macro or aerial perspective, natural phenology of {name} ({date.strftime('%B %d')}). Natural texture, deep edge shadows, crisp center. {s['line']}. The single dominant natural linear feature starts precisely at frame center, extends toward {aim_text((k % 12) * 30)} for 45% of picture width. Keep the point of contact unobstructed. Physically correct overlaps. No graphic lines, clock, text, signs, watermark, border or collage."""
        )
    p["cuts"] = p.get("cuts") or default_cuts(pace)
    return p


def write(p, path):
    path.write_text(json.dumps(p, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


if __name__ == "__main__":
    args = sys.argv[1:]
    if args[:1] == ["--terms"]:
        year = int(args[1]) if len(args) > 1 else dt.date.today().year
        zone = args[2] if len(args) > 2 else "Asia/Shanghai"
        for name, lon, date, moment in term_dates(year, zone):
            print(f"{name}  {lon:>3}°  {date} {moment}")
    elif args[:1] == ["--light"]:
        p = json.loads(Path("city.json").read_text(encoding="utf8"))
        obs = Observer(p["lat"], p["lon"])
        tz = ZoneInfo(p["zone"])
        for name, lon, date, moment in term_dates(int(p["year"]), p["zone"]):
            t = dt.datetime.combine(date, dt.time(12, 0), tz)
            print(name, str(date), light(obs, t)["cue"])
    elif args and args[0].startswith("-"):
        sys.exit("用法: plan.py 城市名 [年份] | plan.py --terms [年份] [时区] | plan.py --light | plan.py (校验 city.json 并写出 board.json)")
    elif len(args) in (1, 2):
        path = Path("city.json")
        if path.exists():
            sys.exit("city.json already exists")
        city = args[0].strip()
        year = int(args[1]) if len(args) == 2 else dt.date.today().year
        dates = term_dates(year)
        write(
            dict(
                city=city,
                seal=city[:4],
                year=year,
                pace="fast",
                lat=None,
                lon=None,
                zone="",
                shots=[
                    dict(
                        term=name,
                        date=str(date),
                        longitude=lon,
                        title="",
                        kind="",
                        scene="",
                        line="",
                        source="",
                        fx="none",
                        file=f"{k:02}.png",
                        panel="full",
                        axis=[0.5, 0.5, 0.96, 0.5],
                        aim="the right edge horizontally",
                        zoom=1.0,
                        flip=False,
                    )
                    for k, (name, lon, date, moment) in enumerate(dates)
                ],
            ),
            path,
        )
        print(f"{city} {year} 年二十四节气模板已生成, 请填好经纬度、时区和 24 项分镜")
    else:
        p = prepare(json.loads(Path("city.json").read_text(encoding="utf8")))
        write(p, Path("board.json"))
        for s in p["shots"]:
            print(s["term"], s["date"], s["title"], s["light"]["cue"], s["angle"])
