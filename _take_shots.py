"""截图驱动：以受控节奏运行 GUI 的各阶段，并用 PowerShell 捕获窗口截图。

关键点：截屏期间置 app.paused = True，禁用 GUI 自身的定时器推进，
由本脚本显式调用 _tick_generate/_tick_solve 精确控制动画进度；
否则 root.update() 处理重绘时会连带触发定时器，动画会提前跑完。

运行后屏幕上会短暂出现 MazeLab 窗口（约 10 秒），属于正常现象。
产出 docs/screenshot_generation.png、screenshot_solving.png、
screenshot_path.png、screenshot_compare.png，尺寸写入 docs/_shot_dims.txt。
"""
import ctypes
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import tkinter as tk  # noqa: E402

from mazelab.gui import MazeApp  # noqa: E402

DOCS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs")
CAP = os.path.join(DOCS, "_cap.ps1")
DIMS = os.path.join(DOCS, "_shot_dims.txt")

GA_ROOT = 2


def top_hwnd(root):
    """Tk 客户区窗口 -> 顶层窗口句柄（带标题栏的那个）。"""
    return ctypes.windll.user32.GetAncestor(root.winfo_id(), GA_ROOT)


def capture(root, name, widget=None):
    root.update_idletasks()
    root.update()
    time.sleep(0.35)
    out = os.path.join(DOCS, name)
    hwnd = ctypes.windll.user32.GetAncestor(widget.winfo_id(), GA_ROOT) if widget is not None else top_hwnd(root)
    result = subprocess.run(
        ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", CAP, out, str(hwnd)],
        capture_output=True,
    )
    raw = (result.stdout or result.stderr or b"").decode("gbk", errors="replace").strip()
    line = raw.splitlines()[-1] if raw else "NO_OUTPUT"
    print(name, "->", line)
    if "SAVED" not in line:
        raise SystemExit(f"capture failed for {name}")


def main():
    root = tk.Tk()
    root.geometry("+40+20")
    root.attributes("-topmost", True)
    app = MazeApp(root)
    dims = {}
    app.start_game()
    for cell in app.game.route[1:13]:
        app._move(cell)
    app.hint()
    capture(root, "screenshot_challenge.png")
    app.clear_overlays()
    app.loop_scale.set(0)

    # 图1：生成动画进行中（31x31 递归回溯，约四成时截取）
    app.size_var.set("31")
    app.seed_var.set("42")
    app.speed_scale.set(60)
    app.regenerate()
    app.paused = True  # 冻结定时器推进，动画进度完全由脚本控制
    for _ in range(13):
        app._tick_generate()
        root.update()
        time.sleep(0.01)
    capture(root, "screenshot_generation.png")

    # 图2：求解动画进行中（A*，消费约五成半事件时截取）
    app.paused = False
    app.finish_generation_now()
    root.update()
    app.speed_scale.set(40)
    app.solve_animated()
    app.paused = True
    total = len(app.solve_events)
    while app.solve_idx < total * 0.55 and app.phase == "solving":
        app._tick_solve()
        root.update()
        time.sleep(0.01)
    capture(root, "screenshot_solving.png")

    # 图3：求解完成（金色路径 + 底部指标）
    app.paused = False
    while app.phase == "solving":
        app._tick_solve()
        root.update()
    capture(root, "screenshot_path.png")

    # 图4：一键对比（独立弹窗，完整展示四种算法指标）
    app.run_comparison()
    capture(root, "screenshot_compare.png", widget=app._compare_popup)

    for name in ("screenshot_challenge.png", "screenshot_generation.png", "screenshot_solving.png",
                 "screenshot_path.png", "screenshot_compare.png"):
        with open(os.path.join(DOCS, name), "rb") as f:
            data = f.read(33)
        w = int.from_bytes(data[16:20], "big")
        h = int.from_bytes(data[20:24], "big")
        dims[name] = (w, h)
    with open(DIMS, "w", encoding="utf-8") as f:
        for name, (w, h) in dims.items():
            f.write(f"{name} {w} {h}\n")
    print(dims)
    root.destroy()


if __name__ == "__main__":
    main()
