import datetime as dt
import unittest
from pathlib import Path

import numpy as np

from scripts.plan import (PACE, beam_envelope, beam_strokes, caption_term,
                          cut_brightness, default_cuts, hold_frame, longitudes,
                          needle_angle, prepare, term_dates, terms)
from scripts.beats import check_kick_grid, suggest_cuts
from scripts.compose_music import BAR_SECONDS, FAST_KICKS


def make_plan(year=2026):
    dates = term_dates(year, "Asia/Shanghai")
    shots = [
        dict(term=name, date=str(date), longitude=lon,
             title=name + "景", kind=["地标", "美食", "技艺", "器物", "生态", "生活"][i % 6],
             scene="示例", line="直线", source="用户提供:测试", fx="none",
             file=f"{i:02}.png", panel="full", flip=False,
             aim="right", axis=[.5, .5, 1, .5], zoom=1)
        for i, (name, lon, date, moment) in enumerate(dates)
    ]
    return dict(city="郑州", seal="郑州", year=year, pace="fast",
                lat=34.75, lon=113.63, zone="Asia/Shanghai", shots=shots)


class JieqiTest(unittest.TestCase):
    def test_term_order_and_longitudes(self):
        self.assertEqual(len(terms), 24)
        self.assertEqual(terms[0], "立春")
        self.assertEqual(terms[-1], "大寒")
        self.assertEqual(longitudes,
                         [315, 330, 345, 0, 15, 30, 45, 60, 75, 90, 105, 120,
                          135, 150, 165, 180, 195, 210, 225, 240, 255, 270, 285, 300])

    def test_term_dates_2026(self):
        dates = term_dates(2026, "Asia/Shanghai")
        self.assertEqual(len(dates), 24)
        by_name = {n: d for n, _, d, _ in dates}
        # 与官方历表对照(交节时刻靠近午夜时日期可能差 1 天, 这里取 published 值)
        self.assertEqual(by_name["立春"], dt.date(2026, 2, 4))
        self.assertEqual(by_name["春分"], dt.date(2026, 3, 20))
        self.assertEqual(by_name["夏至"], dt.date(2026, 6, 21))
        self.assertEqual(by_name["秋分"], dt.date(2026, 9, 23))
        self.assertEqual(by_name["冬至"], dt.date(2026, 12, 22))
        self.assertEqual(by_name["大寒"], dt.date(2027, 1, 20))
        days = [d for _, _, d, _ in dates]
        self.assertEqual(days, sorted(days))
        self.assertTrue(all(dt.date(2026, 2, 1) <= d <= dt.date(2027, 1, 31)
                            for d in days))

    def test_prepare_valid(self):
        shots = prepare(make_plan())["shots"]
        # 表盘每圈 12 节、30 度一格, 两圈: 立春 0 度, 大暑 330 度,
        # 立秋回到 0 度, 大寒 330 度
        self.assertEqual([s["angle"] for s in shots],
                         [(k % 12) * 30 for k in range(24)])
        self.assertEqual(shots[0]["term"], "立春")
        self.assertEqual(shots[0]["date"], "2026-02-04")
        self.assertEqual(shots[-1]["term"], "大寒")
        self.assertEqual(shots[-1]["date"], "2027-01-20")
        self.assertEqual(shots[11]["term"], "大暑")

    def test_bad_axis(self):
        bad = make_plan()
        bad["shots"][5]["axis"] = [.5] * 4
        with self.assertRaises(AssertionError):
            prepare(bad)

    def test_duplicate_motif(self):
        bad = make_plan()
        bad["shots"][0]["title"] = bad["shots"][1]["title"]
        with self.assertRaises(AssertionError):
            prepare(bad)

    def test_cuts_fast_and_slow(self):
        fast = default_cuts("fast")
        slow = default_cuts("slow")
        self.assertEqual(len(fast), 25)
        self.assertEqual((fast[0], fast[-1]), (0, 648))
        self.assertEqual(set(np.diff(fast)), {27})
        self.assertEqual(len(slow), 25)
        self.assertEqual((slow[0], slow[-1]), (0, 1440))
        self.assertEqual(set(np.diff(slow)), {60})
        self.assertEqual(PACE["fast"]["total_seconds"], 21.6)
        self.assertEqual(PACE["slow"]["total_seconds"], 48.0)

    def test_default_axis_rejected(self):
        bad = make_plan()
        bad["shots"][3]["axis"] = [.5, .5, .96, .5]
        with self.assertRaises(AssertionError):
            prepare(bad)

    def test_needle_angle_hold_and_sweep(self):
        # 快扫版: 每节前 21 帧(0.7 秒)静止, 后 6 帧快扫 30 度到下一节
        self.assertEqual(needle_angle(0, "fast"), 0.0)
        self.assertEqual(needle_angle(13, "fast"), 0.0)
        self.assertEqual(needle_angle(20, "fast"), 0.0)
        self.assertEqual(needle_angle(26, "fast"), 30.0)
        self.assertEqual(needle_angle(27, "fast"), 30.0)
        self.assertEqual(needle_angle(297, "fast"), 330.0)  # 大暑静止
        self.assertEqual(needle_angle(323, "fast"), 360.0)  # 扫到立秋 0 度
        self.assertEqual(needle_angle(324, "fast"), 0.0)    # 立秋
        self.assertEqual(needle_angle(647, "fast"), 360.0)
        # 慢版: 前 48 帧(1.6 秒)静止, 后 12 帧快扫
        self.assertEqual(needle_angle(0, "slow"), 0.0)
        self.assertEqual(needle_angle(47, "slow"), 0.0)
        self.assertEqual(needle_angle(59, "slow"), 30.0)
        self.assertEqual(needle_angle(60, "slow"), 30.0)
        self.assertEqual(needle_angle(720, "slow"), 0.0)

    def test_hold_frame_freeze(self):
        # 停顿段几何冻结: 停顿段内 (p_geo, q_geo) 恒为停顿末帧的值,
        # 快扫段恢复真实 p/q, 与停顿末帧连续衔接(u 不跳变)
        for p in range(21):
            self.assertEqual(hold_frame(p, 26 - p, "fast"), (20, 6))
        for p in range(21, 27):
            self.assertEqual(hold_frame(p, 26 - p, "fast"), (p, 26 - p))
        self.assertLess(abs(21 / 26 - 20 / 26), 0.05)
        for p in range(48):
            self.assertEqual(hold_frame(p, 59 - p, "slow"), (47, 12))
        for p in range(48, 60):
            self.assertEqual(hold_frame(p, 59 - p, "slow"), (p, 59 - p))

    def test_needle_angle_ease_out_sweep(self):
        # 快扫是 ease-out: 起步快, 第 1 帧扫过 40%, 第 2 帧过 70%
        self.assertGreater(needle_angle(21, "fast"), 10.0)
        self.assertGreater(needle_angle(22, "fast"), 20.0)
        self.assertEqual(needle_angle(26, "fast"), 30.0)
        angs = [needle_angle(n, "fast") for n in range(21, 27)]
        self.assertEqual(angs, sorted(angs))
        # 慢版同理
        self.assertGreater(needle_angle(48, "slow"), 0.0)
        self.assertEqual(needle_angle(59, "slow"), 30.0)

    def test_hold_frozen_and_glow(self):
        # 端到端: 停顿段几何冻结 + 指针辉光跟物体走.
        # 在临时工程里跑 render.py inspect 5, 实测输出帧.
        import importlib.util
        import json
        import math
        import os
        import shutil
        import subprocess
        import sys
        import tempfile
        from PIL import Image, ImageDraw
        if importlib.util.find_spec("cv2") is None:
            self.skipTest("need opencv for frame analysis")
        import cv2
        root = Path(__file__).resolve().parent.parent
        tmp = tempfile.mkdtemp(prefix="jieqi-hold-")
        try:
            for k in range(24):
                im = Image.new("RGB", (480, 480), (25, 25, 25))
                if k == 5:  # 谷雨: 亮横杠当指针, 沿 axis 向右
                    ImageDraw.Draw(im).rectangle([240, 232, 475, 248],
                                                 fill=(140, 120, 100))
                if k == 21:  # 冬至: 细深色筷子当指针, 5 像素宽、深褐色
                    ImageDraw.Draw(im).rectangle([240, 238, 475, 242],
                                                 fill=(70, 55, 40))
                im.save(os.path.join(tmp, f"{k:02}.png"))
            plan = make_plan()
            prepared = prepare(plan)
            with open(os.path.join(tmp, "city.json"), "w", encoding="utf8") as f:
                json.dump(plan, f, ensure_ascii=False, indent=2)
            with open(os.path.join(tmp, "board.json"), "w", encoding="utf8") as f:
                json.dump(prepared, f, ensure_ascii=False, indent=2)
            for name in ("render.py", "plan.py"):
                shutil.copy(root / "scripts" / name, os.path.join(tmp, name))
            subprocess.run(
                [sys.executable, "render.py", "inspect", "5"],
                cwd=tmp, check=True, capture_output=True, timeout=600,
            )
            img = cv2.imread(os.path.join(tmp, "inspect-05.jpg"),
                             cv2.IMREAD_GRAYSCALE).astype("f")
            self.assertEqual(img.shape, (1620, 960))
            # 停顿段两帧(第 2 帧与中点帧, 都在 0.7 秒停顿内): 几何冻住,
            # 像素应基本相同(取两格内同一相对行)
            t1 = img[40:504, 0:960]
            t2 = img[540 + 40:540 + 504, 0:960]
            mad = float(np.mean(np.abs(t1 - t2)))
            self.assertLess(mad, 1.0, f"停顿段两帧平均绝对差 {mad:.3f}, 几何没冻住")
            # 辉光: 第 2 格(静止段中点帧), 谷雨针角 150 度, 沿针轴采样
            tile = img[540:1080, 0:960]
            cx, cy = 480, 270

            def band(deg):
                a = math.radians(deg)
                dx, dy = math.sin(a), -math.cos(a)
                vals = []
                for r in range(30, 151, 4):
                    x = int(round(cx + dx * r))
                    y = int(round(cy + dy * r))
                    vals.append(tile[y, x])
                return float(np.mean(vals))

            axis_mean = band(150)
            perp_mean = band(60)
            self.assertGreater(axis_mean, 100.0, f"针轴平均亮度 {axis_mean:.1f}")
            self.assertGreater(axis_mean, 2.5 * perp_mean,
                               f"针轴 {axis_mean:.1f} vs 垂直方向 {perp_mean:.1f}")
            # 细深色指针(冬至筷子): 带均值会被背景稀释, 辉光采样必须
            # 用带内最亮像素检出, 针轴仍须明显亮于垂直方向
            subprocess.run(
                [sys.executable, "render.py", "inspect", "21"],
                cwd=tmp, check=True, capture_output=True, timeout=600,
            )
            img21 = cv2.imread(os.path.join(tmp, "inspect-21.jpg"),
                               cv2.IMREAD_GRAYSCALE).astype("f")
            self.assertEqual(img21.shape, (1620, 960))
            tile21 = img21[540:1080, 0:960]

            def band21(deg):
                a = math.radians(deg)
                dx, dy = math.sin(a), -math.cos(a)
                vals = []
                for r in range(30, 151, 4):
                    x = int(round(cx + dx * r))
                    y = int(round(cy + dy * r))
                    vals.append(tile21[y, x])
                return float(np.mean(vals))

            axis21 = band21(270)
            perp21 = band21(0)
            self.assertGreater(axis21, 35.0, f"冬至针轴平均亮度 {axis21:.1f}")
            self.assertGreater(axis21, 1.8 * perp21,
                               f"冬至针轴 {axis21:.1f} vs 垂直方向 {perp21:.1f}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_kick_grid_follows_music(self):
        # 鼓点必须落在背景音重拍网格(每小节开头, 每 2 秒)上
        self.assertEqual(FAST_KICKS, [0.0, 6.0, 10.0, 16.0, 20.0])
        self.assertEqual(BAR_SECONDS, 2.0)
        for t in FAST_KICKS:
            self.assertLess(abs(t % BAR_SECONDS), 1 / 30)
        # 音频里 5 记鼓处确有强重音, 且与重拍网格对齐
        v = np.full(5000, 0.1)
        for t in FAST_KICKS:
            v[int(round(200 * t))] = 1.0
        grid = check_kick_grid(v, "fast")
        self.assertEqual(len(grid), 5)
        self.assertTrue(all(ok for _, _, _, ok in grid))
        self.assertTrue(all(abs(d) < 0.033 for _, _, d, _ in grid))

    def test_beam_envelope(self):
        # 光束亮度包络(样片实测): 刚到达 1.0, 停顿段内缓慢衰到约 0.78,
        # 快扫段保持 0.78
        self.assertEqual(beam_envelope(0, "fast"), 1.0)
        self.assertAlmostEqual(beam_envelope(10, "fast"), 0.89)
        self.assertEqual(beam_envelope(20, "fast"), 0.78)
        self.assertEqual(beam_envelope(21, "fast"), 0.78)
        self.assertEqual(beam_envelope(26, "fast"), 0.78)
        envs = [beam_envelope(p, "fast") for p in range(21)]
        self.assertEqual(envs, sorted(envs, reverse=True))
        self.assertEqual(beam_envelope(0, "slow"), 1.0)
        self.assertEqual(beam_envelope(47, "slow"), 0.78)
        self.assertEqual(beam_envelope(48, "slow"), 0.78)

    def test_cut_brightness(self):
        # 暗切(样片实测): 快扫前半段当前节 1 -> 0.15, 中点切下一节,
        # 后半段 0.15 -> 1; 不是交叉淡化
        which, f = cut_brightness(21, "fast")
        self.assertEqual(which, 0)
        self.assertAlmostEqual(f, 0.284, places=2)
        which, f = cut_brightness(23, "fast")
        self.assertEqual(which, 1)
        self.assertAlmostEqual(f, 0.7875, places=3)
        self.assertEqual(cut_brightness(26, "fast"), (1, 1.0))
        dims = [cut_brightness(p, "fast")[1] for p in range(21, 24)]
        self.assertLess(dims[0], 0.5)  # 快扫首帧已明显暗下去
        brights = [cut_brightness(p, "fast")[1] for p in range(24, 27)]
        self.assertEqual(brights, sorted(brights))
        self.assertEqual(cut_brightness(48, "slow")[0], 0)
        self.assertEqual(cut_brightness(59, "slow"), (1, 1.0))

    def test_caption_switches_with_scene_cut(self):
        # 左侧文案(标题 + 日期)必须与场景暗切同步: 快扫窗口中点
        # (u=0.5, cut_brightness 切到下一节的那一帧)起文案就切到
        # 下一节, 不能等到下一节首帧; 标题、日期同属一张 tile, 一起切
        for pace in ("fast", "slow"):
            fpt = PACE[pace]["frames_per_term"]
            for k in range(24):
                for f in range(fpt):
                    scene_k = k if k == 23 else k + cut_brightness(f, pace)[0]
                    self.assertEqual(caption_term(k, f, pace), scene_k,
                                     f"{pace} 第 {k} 节第 {f} 帧: 文案 "
                                     f"{caption_term(k, f, pace)} != 场景 {scene_k}")
        # 关键帧: 扫前最后一帧仍是旧节, 扫中第一帧已是新节
        self.assertEqual(caption_term(0, 21, "fast"), 0)
        self.assertEqual(caption_term(0, 22, "fast"), 1)
        self.assertEqual(caption_term(11, 22, "fast"), 12)
        self.assertEqual(caption_term(23, 26, "fast"), 23)
        self.assertEqual(caption_term(5, 49, "slow"), 5)
        self.assertEqual(caption_term(5, 50, "slow"), 6)

    def test_beam_strokes(self):
        # 停顿段只有主束; 快扫段主束 + 3 道残影, 在主束后方 8/16/24 度、
        # 透明度 0.5/0.3/0.15, 形成扇形拖尾
        strokes = beam_strokes(13, "fast")
        self.assertEqual(len(strokes), 1)
        self.assertEqual(strokes[0][0], 0.0)
        self.assertAlmostEqual(strokes[0][1], 0.857)
        self.assertEqual(len(beam_strokes(26, "fast")), 4)
        strokes = beam_strokes(24, "fast")
        self.assertEqual(len(strokes), 4)
        angs = [a for a, _ in strokes]
        self.assertEqual(angs, sorted(angs, reverse=True))
        self.assertGreaterEqual(angs[-1], 0.0)
        ints = [v for _, v in strokes]
        self.assertEqual(ints, sorted(ints, reverse=True))
        self.assertAlmostEqual(ints[1] / ints[0], 0.5)
        self.assertAlmostEqual(ints[2] / ints[0], 0.3)
        self.assertAlmostEqual(ints[3] / ints[0], 0.15)
        self.assertAlmostEqual(angs[0] - angs[1], 8.0, places=6)
        self.assertAlmostEqual(angs[0] - angs[2], 16.0, places=6)
        self.assertAlmostEqual(angs[0] - angs[3], 24.0, places=6)
        self.assertEqual(len(beam_strokes(40, "slow")), 1)
        self.assertEqual(len(beam_strokes(55, "slow")), 4)

    def test_explicit_beam_override(self):
        # city.json 每节可写 "beam": [B, G, R] 按物件指定光束色,
        # prepare() 只校验格式、原样保留; 不写则取正午光线算出的值
        plan = make_plan()
        plan["shots"][5]["beam"] = [120, 255, 190]
        shots = prepare(plan)["shots"]
        self.assertEqual(shots[5]["light"]["beam"], [120, 255, 190])
        self.assertEqual(shots[0]["light"]["beam"], [194, 237, 255])
        beams = [
            [200, 238, 255], [245, 245, 245], [255, 235, 150],
            [140, 225, 255], [250, 230, 200], [120, 255, 190],
            [130, 220, 250], [120, 230, 140], [150, 230, 220],
            [60, 165, 255], [110, 220, 160], [245, 245, 245],
            [90, 200, 255], [235, 240, 250], [170, 220, 250],
            [80, 180, 250], [100, 215, 255], [90, 205, 255],
            [180, 220, 250], [230, 235, 245], [250, 245, 240],
            [200, 225, 250], [120, 200, 250], [240, 240, 245],
        ]
        plan = make_plan()
        for s, b in zip(plan["shots"], beams):
            s["beam"] = b
        shots = prepare(plan)["shots"]
        self.assertEqual([s["light"]["beam"] for s in shots], beams)
        self.assertGreaterEqual(len({tuple(s["light"]["beam"])
                                     for s in shots}), 15)
        bad = make_plan()
        bad["shots"][0]["beam"] = [300, 0, 0]
        with self.assertRaises(AssertionError):
            prepare(bad)

    def test_beam_per_term_color(self):
        # 渲染级: 光束颜色按节取色. 中性灰底图上, 谷雨绿黄光束沿轴
        # G-B 为正、冬至橙金光束沿轴 R-G 为正, 且光束是画面最亮的线.
        import importlib.util
        import json
        import math
        import os
        import shutil
        import subprocess
        import sys
        import tempfile
        from PIL import Image
        if importlib.util.find_spec("cv2") is None:
            self.skipTest("need opencv for frame analysis")
        import cv2
        root = Path(__file__).resolve().parent.parent
        tmp = tempfile.mkdtemp(prefix="jieqi-beam-")
        try:
            for k in range(24):
                Image.new("RGB", (480, 480), (40, 40, 40)).save(
                    os.path.join(tmp, f"{k:02}.png"))
            plan = make_plan()
            plan["shots"][5]["beam"] = [120, 255, 190]   # 谷雨绿黄
            plan["shots"][21]["beam"] = [60, 165, 255]   # 冬至橙金
            prepared = prepare(plan)
            with open(os.path.join(tmp, "city.json"), "w", encoding="utf8") as f:
                json.dump(plan, f, ensure_ascii=False, indent=2)
            with open(os.path.join(tmp, "board.json"), "w", encoding="utf8") as f:
                json.dump(prepared, f, ensure_ascii=False, indent=2)
            for name in ("render.py", "plan.py"):
                shutil.copy(root / "scripts" / name, os.path.join(tmp, name))
            for k, deg, ch in ((5, 150, "gb"), (21, 270, "rg")):
                subprocess.run(
                    [sys.executable, "render.py", "inspect", str(k)],
                    cwd=tmp, check=True, capture_output=True, timeout=600,
                )
                img = cv2.imread(
                    os.path.join(tmp, f"inspect-{k:02}.jpg")).astype("f")
                self.assertEqual(img.shape, (1620, 960, 3))
                tile = img[540:1080, 0:960]
                cx, cy = 480, 270
                a = math.radians(deg)
                dx, dy = math.sin(a), -math.cos(a)
                px, py = dy, -dx  # 垂直方向
                diffs, brights = [], []
                for r in range(40, 161, 6):
                    best_d, best_b = -1e9, 0.0
                    for off in range(-8, 9, 2):
                        x = int(round(cx + dx * r + px * off))
                        y = int(round(cy + dy * r + py * off))
                        b, g, rr = tile[y, x]
                        d = (g - b) if ch == "gb" else (rr - g)
                        best_d = max(best_d, d)
                        best_b = max(best_b, float(np.mean([b, g, rr])))
                    diffs.append(best_d)
                    brights.append(best_b)
                self.assertGreater(float(np.mean(diffs)), 8.0,
                                   f"第 {k} 节光束色差 {np.mean(diffs):.1f}")
                self.assertGreater(float(np.mean(brights)), 150.0,
                                   f"第 {k} 节光束亮度 {np.mean(brights):.1f}")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_caption_term_in_rendered_frame(self):
        # 渲染级: 扫中帧(inspect 第 3 格, 快扫窗口内已过中点)的左侧
        # 文案已是新节, 与下一节静止帧的文案一致, 与本节静止帧不同.
        import importlib.util
        import json
        import os
        import shutil
        import subprocess
        import sys
        import tempfile
        from PIL import Image
        if importlib.util.find_spec("cv2") is None:
            self.skipTest("need opencv for frame analysis")
        import cv2
        root = Path(__file__).resolve().parent.parent
        tmp = tempfile.mkdtemp(prefix="jieqi-caption-")
        try:
            for k in range(24):
                Image.new("RGB", (480, 480), (25, 25, 25)).save(
                    os.path.join(tmp, f"{k:02}.png"))
            plan = make_plan()
            prepared = prepare(plan)
            with open(os.path.join(tmp, "city.json"), "w", encoding="utf8") as f:
                json.dump(plan, f, ensure_ascii=False, indent=2)
            with open(os.path.join(tmp, "board.json"), "w", encoding="utf8") as f:
                json.dump(prepared, f, ensure_ascii=False, indent=2)
            for name in ("render.py", "plan.py"):
                shutil.copy(root / "scripts" / name, os.path.join(tmp, name))
            for k in (0, 1):
                subprocess.run(
                    [sys.executable, "render.py", "inspect", str(k)],
                    cwd=tmp, check=True, capture_output=True, timeout=600,
                )

            def caption_mask(path, tile):
                # 左侧文案区(标题 + 日期): tile 在帧内 y 235 起, 标题在帧
                # y 447..579、日期在帧 y ~678, 半分辨率格内取 y 210..360,
                # x 40..210; 文案字亮、底暗, 二值化后比对字形
                img = cv2.imread(path, cv2.IMREAD_GRAYSCALE).astype("f")
                region = img[tile * 540 + 210:tile * 540 + 360, 40:210]
                return (region > 120).astype("f")

            sweep = caption_mask(os.path.join(tmp, "inspect-00.jpg"), 2)
            next_hold = caption_mask(os.path.join(tmp, "inspect-01.jpg"), 0)
            # 对照用本节中点帧(第 2 格, 停顿段内、淡入已完成), 不用第 1 格
            # (片头淡入中, 文案亮度只有一半, 二值化会丢字)
            prev_hold = caption_mask(os.path.join(tmp, "inspect-00.jpg"), 1)
            def norm_diff(a, b):
                # 亮部并集归一化的字形差异: 同节只剩描边误差, 不同节接近 1
                union = float(np.mean((a + b) > 0))
                return float(np.mean(np.abs(a - b))) / union
            same = norm_diff(sweep, next_hold)
            diff = norm_diff(prev_hold, next_hold)
            self.assertLess(same, 0.30,
                            f"扫中帧文案与下一节静止帧文案字形差 {same:.3f}, 文案没跟场景一起切")
            self.assertGreater(diff, 0.45,
                               f"两节文案字形差只有 {diff:.3f}, 对照失效")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_beats_fast_sparse_kicks(self):
        # 快扫版底鼓只在音乐重拍 0、6、10、16、20 秒: 切点保留 0.9 秒网格
        v = np.full(5000, 0.1)
        for t in FAST_KICKS:
            v[int(round(200 * t))] = 1.0
        cuts = suggest_cuts(v, "fast")
        self.assertEqual(cuts, list(range(0, 649, 27)))

    def test_beats_suggest_cuts(self):
        v = np.full(5000, 0.1)
        for k in range(1, 24):
            v[int(round(200 * 0.9 * k))] = 1.0
        cuts = suggest_cuts(v, "fast")
        self.assertEqual(len(cuts), 25)
        self.assertEqual(cuts[0], 0)
        self.assertEqual(cuts[-1], 648)
        self.assertEqual(cuts, list(range(0, 649, 27)))


if __name__ == "__main__":
    unittest.main()
