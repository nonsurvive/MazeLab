"""tkinter 图形界面：迷宫生成动画、求解动画、指标面板与一键算法对比。

设计：核心算法在 generators/solvers 包中，GUI 只负责「事件回放」——
算法以事件流（carve/visit/frontier）输出过程，界面按帧应用事件并着色，
核心逻辑与界面完全分离。
"""
from __future__ import annotations

import itertools
import random
import time

import tkinter as tk
from tkinter import ttk

from .maze import Maze
from .generators import GENERATORS, braid
from .solvers import SOLVERS

from .challenge import Challenge

CANVAS_W = CANVAS_H = 576
PAD = 12
BG, PANEL, INK, MUTED = "#0b1222", "#152239", "#ecf6ff", "#a5bbd4"
C_UNCARVED, C_CARVED, C_WALL = "#0b1326", "#213654", "#78a3c6"
C_VISITED, C_FRONTIER, C_ACTIVE = "#14657a", "#917036", "#ffc965"
C_START, C_END, C_PATH = "#50efd0", "#ff8297", "#ffd172"
FONT = "Microsoft YaHei UI"

TICK_MS = 15  # 动画帧间隔


class MazeApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        root.title("MazeLab — 迷宫生成与求解可视化")
        root.resizable(False, False)

        self.maze: Maze | None = None
        self.phase = "empty"            # empty / generating / idle / solving / playing / won
        self.paused = False
        self.gen_iter = None            # 生成器事件流
        self.solve_events: list = []
        self.solve_idx = 0
        self.solve_result = None
        self.cell_ids: dict = {}        # cell -> canvas 矩形 id
        self.path_id = None
        self._active_cell = None
        self.cell_px = 10
        self.ox = PAD
        self.oy = PAD

        self.game = None
        self.root.configure(bg=BG)
        self._build_controls()
        self._build_canvas()
        self._build_status()
        self.regenerate()
        self.root.bind("<KeyPress>", self._key)
        self.root.after(TICK_MS, self._tick)

    # ---------- 界面搭建 ----------

    def _build_controls(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        for name in ("TEntry", "TSpinbox", "TCombobox"):
            style.configure(name, fieldbackground=BG, foreground=INK, background="#28405f",
                            arrowcolor=INK, bordercolor="#314968", lightcolor=PANEL,
                            darkcolor=PANEL, insertcolor=INK)
            style.map(name, fieldbackground=[("readonly", BG)],
                      foreground=[("readonly", INK)], background=[("active", "#376086")])
        bar = tk.Frame(self.root, bg=PANEL, width=286, height=CANVAS_H)
        bar.pack(side="right", padx=(0, 12), pady=12)
        self.gen_labels = {v["label"]: k for k, v in GENERATORS.items()}
        self.solve_labels = {v["label"]: k for k, v in SOLVERS.items()}
        self.size_var = tk.StringVar(value="13")
        self.seed_var = tk.StringVar(value="2026")
        self.score = tk.StringVar(value="收集水晶  /  抵达粉色出口")

        def label(text, y, x=18, color=MUTED, size=13, **kw):
            tk.Label(bar, text=text, bg=PANEL, fg=color, font=(FONT, -size, "bold"),
                     **kw).place(x=x, y=y)

        def button(text, command, x, y, width, accent=False):
            b = tk.Button(bar, text=text, command=command, relief="flat", bd=0,
                          font=(FONT, -14, "bold"), cursor="hand2",
                          bg=C_START if accent else "#28405f", fg=BG if accent else INK,
                          activebackground="#90efdf", activeforeground=BG)
            b.place(x=x, y=y, width=width, height=33)
            return b

        def field(widget, x, y, width):
            widget.configure(font=(FONT, -14))
            widget.place(x=x, y=y, width=width, height=28)
            return widget

        def slider(y, minimum, value):
            scale = tk.Scale(bar, from_=minimum, to=100, orient="horizontal",
                             bg=PANEL, fg=INK, troughcolor="#314968", highlightthickness=0,
                             activebackground=C_START, bd=0, width=8, sliderlength=18,
                             font=("Consolas", -13))
            scale.place(x=94, y=y, width=174)
            scale.set(value)
            return scale

        label("MazeLab", 10, color=INK, size=27)
        label("迷宫实验室", 20, x=177, color=C_START)
        label("01    水晶挑战", 60, color=C_START, size=15)
        label("", 88, color=INK, textvariable=self.score)
        self.play = button("开始挑战", self.start_game, 18, 118, 122, True)
        button("提示  H", self.hint, 146, 118, 122)
        label("方向键 / WASD 移动     Esc 退出", 158)
        for y in (190, 390):
            tk.Frame(bar, bg="#314968").place(x=18, y=y, width=250, height=1)
        label("02    地图设置", 202, color=C_START, size=15)
        label("生成方式", 232)
        label("边长", 232, 128)
        label("种子", 232, 190)
        self.gen_box = field(ttk.Combobox(bar, values=list(self.gen_labels),
                                          state="readonly"), 18, 257, 102)
        self.gen_box.current(0)
        field(ttk.Spinbox(bar, from_=3, to=121, textvariable=self.size_var), 128, 257, 56)
        field(ttk.Entry(bar, textvariable=self.seed_var), 190, 257, 78)
        label("环路 %", 303)
        self.loop_scale = slider(291, 0, 30)
        button("生成迷宫", self.regenerate, 18, 341, 122)
        button("随机新图", self.random_map, 146, 341, 122)
        label("03    路径实验", 401, color=C_START, size=15)
        self.solve_box = field(ttk.Combobox(bar, values=list(self.solve_labels),
                                            state="readonly"), 18, 436, 146)
        self.solve_box.current(2)
        button("一键对比", self.run_comparison, 170, 434, 98)
        label("动画速度", 484)
        self.speed_scale = slider(472, 1, 8)
        button("求解动画", self.solve_animated, 18, 522, 98)
        self.pause_btn = button("暂停", self.toggle_pause, 122, 522, 68)
        button("清除", self.clear_overlays, 196, 522, 72)

    def _build_canvas(self):
        self.canvas = tk.Canvas(self.root, width=CANVAS_W, height=CANVAS_H,
                                bg=PANEL, highlightthickness=0)
        self.canvas.pack(padx=12, pady=(12, 0))
        self.canvas.bind("<Button-1>", self.on_left_click)
        self.canvas.bind("<Button-3>", self.on_right_click)

    def _build_status(self):
        self.status_var = tk.StringVar()
        tk.Label(self.root, textvariable=self.status_var, anchor="w", justify="left",
                 wraplength=570, height=2, font=(FONT, -13), bg=BG, fg=INK).pack(fill="x", padx=14)

    def random_map(self):
        self.seed_var.set(str(random.randrange(1000000)))
        self.regenerate()

    def start_game(self):
        if self.phase == "generating":
            self.finish_generation_now()
        if self.phase == "solving":
            self.status_var.set("请先结束动画，可点清除停止。")
            return
        self.clear_overlays()
        self.trail = set()
        self.game = Challenge(self.maze, self.seed)
        self.phase = "playing"
        self.play.config(text="重新挑战")
        self.canvas.focus_set()
        self._paint(self.maze.end, C_END)
        self._draw_game()
        self.status_var.set("收齐金色水晶，再到粉色出口。无提示且步数最少可获三星。")

    def _center(self, cell):
        r, c = cell
        return self.ox + (c + .5) * self.cell_px, self.oy + (r + .5) * self.cell_px

    def _draw_game(self):
        g = self.game
        self.canvas.delete("piece")
        x, y = self._center(self.maze.end)
        d = self.cell_px * .32
        if d > 3:
            self.canvas.create_rectangle(x-d*.65, y-d, x+d*.65, y+d,
                                         fill=BG, outline=INK, tags="piece")
            self.canvas.create_oval(x+d*.18, y, x+d*.42, y+d*.24,
                                    fill=C_END, outline="", tags="piece")
        d = max(2, self.cell_px * .30)
        for cell, bit in g.gems.items():
            if not g.mask & bit:
                x, y = self._center(cell)
                self.canvas.create_polygon(x, y-d, x+d*.8, y, x, y+d, x-d*.8, y,
                                           fill="#ffb72e", outline="#ffebad", tags="piece")
                self.canvas.create_polygon(x, y-d, x, y, x-d*.8, y, fill="#fff6c5", tags="piece")
        x, y = self._center(g.position)
        self.canvas.create_oval(x-d, y-d, x+d, y+d, fill=C_START, outline=INK,
                                width=2, tags="piece")
        for dx in (-.3, .3):
            self.canvas.create_line(x+d*dx, y-d*.22, x+d*dx, y+d*.19, width=max(1,d/5),
                                    fill=BG, tags="piece")
        self.score.set(f"水晶 {g.mask.bit_count()}/3   步数 {g.steps}   最少 {g.optimal}   提示 {g.hints}")

    def _key(self, event):
        key = event.keysym.lower()
        if key == "escape":
            self.clear_overlays()
            return
        if self.phase != "playing" or event.widget != self.canvas:
            return
        if key == "h":
            self.hint()
        directions = {"up":"N", "w":"N", "down":"S", "s":"S",
                      "left":"W", "a":"W", "right":"E", "d":"E"}
        if key in directions:
            self._move(self.maze.neighbor(self.game.position, directions[key]))

    def _move(self, cell):
        g = self.game
        old = g.position
        if not g.move(cell):
            self.status_var.set("这里有墙，请沿通道移动。")
            return
        self.canvas.delete("hint")
        self._paint(old, "#195561" if old != self.maze.end else C_END)
        if self.cell_px >= 12 and old != self.maze.end and old not in self.trail:
            x, y = self._center(old)
            radius = min(3, self.cell_px / 14)
            self.canvas.create_oval(x-radius, y-radius, x+radius, y+radius,
                                    fill="#65baae", outline="", tags="trail")
            self.trail.add(old)
        self._draw_game()
        if g.won:
            self.phase = "won"
            self.status_var.set(f"通关！ {'★' * g.stars}    用了 {g.steps} 步，比最优多 {g.steps-g.optimal} 步。可重试或随机换图。")
        elif cell == self.maze.end:
            self.status_var.set("出口尚未解锁，请先收齐三颗水晶。")
        else:
            self.status_var.set("水晶已集齐，前往粉色出口！" if g.mask == g.full else "沿通道收集金色水晶，深青色是走过的路。")

    def hint(self):
        if self.phase != "playing":
            self.status_var.set("开始挑战后可提示下一步。")
            return
        self.canvas.focus_set()
        if self.canvas.find_withtag("hint"):
            return
        x, y = self._center(self.game.hint())
        self._draw_game()
        d = self.cell_px * .4
        self.canvas.create_rectangle(x-d, y-d, x+d, y+d, outline=INK, width=2, tags="hint")
        self.status_var.set("白框标出最优路线的下一步。本局最高可获两星。")

    # ---------- 生成迷宫 ----------

    def regenerate(self):
        try:
            n = int(self.size_var.get())
            if not 3 <= n <= 121:
                raise ValueError
        except ValueError:
            self.status_var.set("大小必须是 3~121 的整数。")
            return

        seed_text = self.seed_var.get().strip()
        try:
            seed = int(seed_text) if seed_text else random.randrange(2**31)
        except ValueError:
            self.status_var.set("种子必须是整数，或留空表示随机。")
            return

        gen_key = self.gen_labels[self.gen_box.get()]
        loops = self.loop_scale.get() / 100.0

        self.seed = seed
        self.seed_var.set(str(seed))
        self.game = self._active_cell = None
        self.play.config(text="开始挑战")
        self.score.set("收集水晶  /  抵达粉色出口")
        self.canvas.delete("all")
        self.maze = Maze(n, n)
        self.cell_px = max(3, min(184, min((CANVAS_W - 2 * PAD) // n, (CANVAS_H - 2 * PAD) // n)))
        self.ox = (CANVAS_W - self.cell_px * n) // 2
        self.oy = (CANVAS_H - self.cell_px * n) // 2
        self.cell_ids.clear()
        self.path_id = None
        for r in range(n):
            for c in range(n):
                x0 = self.ox + c * self.cell_px
                y0 = self.oy + r * self.cell_px
                self.cell_ids[(r, c)] = self.canvas.create_rectangle(
                    x0, y0, x0 + self.cell_px, y0 + self.cell_px,
                    fill=C_UNCARVED, outline="")

        main_gen = GENERATORS[gen_key]["func"](self.maze, rng=random.Random(seed))
        self.gen_iter = itertools.chain(
            main_gen, braid(self.maze, loops, rng=random.Random(seed)) if loops > 0 else iter(())
        )
        self.phase = "generating"
        self.paused = False
        self.pause_btn.config(text="暂停", state=tk.NORMAL)
        self.solve_events, self.solve_idx, self.solve_result = [], 0, None
        self.status_var.set(f"生成中… 算法={GENERATORS[gen_key]['label']} 大小={n}x{n} 种子={seed} 环路={loops:.0%}")

    def _finish_generation(self):
        self.paused = False
        self._paint_active(None)
        self._draw_walls()
        self._draw_markers()
        self.phase = "idle"
        self.pause_btn.config(state=tk.DISABLED, text="暂停")
        edges = self.maze.edges()
        self.status_var.set(f"{self.maze.rows} × {self.maze.cols}    {edges} 条通道    种子 {self.seed}    左键设起点，右键设终点。")

    def _draw_walls(self):
        """生成结束后一次性画出全部墙线。n 最大 121，总量约 3 万条线，可接受。"""
        n, s = self.maze.rows, self.cell_px
        w = max(1, min(4, self.cell_px // 12))  # 格子越小线越细
        for r in range(n):
            for c in range(n):
                x0, y0 = self.ox + c * s, self.oy + r * s
                cell = (r, c)
                walls = self.maze.walls[cell]
                if "N" in walls:
                    self.canvas.create_line(x0, y0, x0 + s, y0, fill=C_WALL, width=w)
                if "W" in walls:
                    self.canvas.create_line(x0, y0, x0, y0 + s, fill=C_WALL, width=w)
        # 右、下边界
        x1, y1 = self.ox + n * s, self.oy + n * s
        self.canvas.create_line(x1, self.oy, x1, y1, fill=C_WALL, width=w)
        self.canvas.create_line(self.ox, y1, x1, y1, fill=C_WALL, width=w)

    def _draw_markers(self):
        for cell, color in ((self.maze.start, C_START), (self.maze.end, C_END)):
            self._paint(cell, color)

    # ---------- 求解 ----------

    def solve_animated(self):
        if self.phase not in ("idle",):
            self.status_var.set("生成结束后可求解。挑战中请先按 Esc 退出。")
            return
        solver_key = self.solve_labels[self.solve_box.get()]
        self.clear_overlays()
        events = []
        t0 = time.perf_counter()
        result = SOLVERS[solver_key]["func"](self.maze, on_event=lambda k, c: events.append((k, c)))
        ms = (time.perf_counter() - t0) * 1000
        self.solve_events, self.solve_idx, self.solve_result = events, 0, result
        self.pending_label = SOLVERS[solver_key]["label"]
        self.pending_ms = ms
        self.status_var.set("搜索中    青色为已探索区域，金色为待探索区域。")
        self.phase = "solving"
        self.paused = False
        self.pause_btn.config(text="暂停", state=tk.NORMAL)

    def _finish_solving(self):
        self._draw_markers()
        self._draw_path()
        r = self.solve_result
        if r.path is None:
            text = f"求解完成 [{self.pending_label}]：终点不可达！探索 {r.expanded}，标记 {r.seen}，耗时 {self.pending_ms:.2f} ms"
        else:
            text = (f"求解完成 [{self.pending_label}]：路径长度 {r.path_len} 步 | 探索 {r.expanded} | "
                    f"标记 {r.seen} | 峰值前沿 {r.frontier_peak} | 耗时 {self.pending_ms:.2f} ms")
        self.status_var.set(text)
        self.phase = "idle"
        self.pause_btn.config(state=tk.DISABLED, text="暂停")

    def _draw_path(self):
        r = self.solve_result
        if r is None or not r.path or len(r.path) < 2:
            return
        pts = []
        for (row, col) in r.path:
            pts.extend((self.ox + (col + 0.5) * self.cell_px,
                        self.oy + (row + 0.5) * self.cell_px))
        width = max(2, self.cell_px // 4)
        self.path_id = self.canvas.create_line(*pts, fill=C_PATH, width=width,
                                               capstyle=tk.ROUND, joinstyle=tk.ROUND)

    # ---------- 一键对比 ----------

    def run_comparison(self):
        if self.phase != "idle":
            self.status_var.set("动画结束后可对比。挑战中请先按 Esc 退出。")
            return
        self.clear_overlays()
        rows = []
        for name, info in SOLVERS.items():
            best, result = float("inf"), None
            for _ in range(5):
                t0 = time.perf_counter()
                result = info["func"](self.maze)
                best = min(best, (time.perf_counter() - t0) * 1000)
            p = str(result.path_len) if result.path is not None else "不可达"
            rows.append((info["label"], result.expanded, result.seen, result.frontier_peak,
                         p, f"{best:.2f}"))
        if self.maze.is_perfect():
            note = ("说明：完美迷宫任意两点路径唯一，四种算法找到的路径必然一致（DFS 亦最优）；\n"
                    "差异体现在探索规模与峰值前沿（空间开销）。")
        else:
            note = ("说明：本迷宫含环路，BFS/A* 给出最短路，DFS/贪心可能更长；\n"
                    "对比「路径长度」与「探索节点」可见最优性与启发式剪枝的取舍。")
        self._compare_popup = self._show_comparison_popup(rows, note)
        self.status_var.set("对比完成：四种算法指标见弹出窗口。")

    def _show_comparison_popup(self, rows, note):
        """在独立弹窗中展示对比表（状态栏放不下五行表格）。"""
        popup = tk.Toplevel(self.root)
        popup.title("MazeLab — 四种求解算法对比")
        popup.resizable(False, False)
        popup.transient(self.root)
        popup.configure(bg=BG, padx=18, pady=16)
        header = ("算法", "探索", "标记", "峰值前沿", "步数", "耗时 ms")
        for i, row in enumerate([header, *rows]):
            for j, value in enumerate(row):
                tk.Label(popup, text=value, bg=PANEL if i % 2 else BG,
                         fg=C_START if i == 0 or j == 4 else INK,
                         font=(FONT, -15), padx=14, pady=8).grid(row=i, column=j, sticky="ew")
        tk.Label(popup, text=note, justify="left", bg=BG, fg=MUTED,
                 font=(FONT, -14)).grid(row=5, columnspan=6, pady=(12, 0))
        return popup

    # ---------- 交互 ----------

    def toggle_pause(self):
        if self.phase not in ("generating", "solving"):
            return
        self.paused = not self.paused
        self.pause_btn.config(text="继续" if self.paused else "暂停")

    def clear_overlays(self):
        if self.maze is None or self.phase == "generating":
            return
        self.phase = "idle"
        self.paused = False
        self.pause_btn.config(text="暂停", state=tk.DISABLED)
        self.game = None
        self.canvas.delete("piece")
        self.canvas.delete("trail")
        self.canvas.delete("hint")
        self.play.config(text="开始挑战")
        self.score.set("收集水晶  /  抵达粉色出口")
        self.status_var.set("左键设起点，右键设终点。可开始挑战或求解。")
        if self.path_id is not None:
            self.canvas.delete(self.path_id)
            self.path_id = None
        for cell, cid in self.cell_ids.items():
            color = C_CARVED
            if cell == self.maze.start:
                color = C_START
            elif cell == self.maze.end:
                color = C_END
            self.canvas.itemconfig(cid, fill=color)
        self.solve_events, self.solve_idx, self.solve_result = [], 0, None

    def on_left_click(self, event):
        if self.phase == "playing":
            self.canvas.focus_set()
            return
        self._set_endpoint(event, is_start=True)

    def on_right_click(self, event):
        self._set_endpoint(event, is_start=False)

    def _set_endpoint(self, event, is_start: bool):
        if self.phase != "idle" or self.maze is None:
            return
        c = (event.x - self.ox) // self.cell_px
        r = (event.y - self.oy) // self.cell_px
        cell = (int(r), int(c))
        if not self.maze.in_bounds(cell):
            return
        if is_start:
            self.maze.start = cell
        else:
            self.maze.end = cell
        self.clear_overlays()
        self._draw_markers()

    # ---------- 动画循环 ----------

    def _tick(self):
        try:
            if not self.paused:
                if self.phase == "generating":
                    self._tick_generate()
                elif self.phase == "solving":
                    self._tick_solve()
        finally:
            self.root.after(TICK_MS, self._tick)

    def _tick_generate(self):
        k = self.speed_scale.get()
        for _ in range(k):
            try:
                kind, *payload = next(self.gen_iter)
            except StopIteration:
                self._finish_generation()
                return
            if kind == "carve":
                a, b = payload
                self._paint(a, C_CARVED)
                self._paint(b, C_CARVED)
                self._paint_active(b)
            elif kind == "active":
                self._paint_active(payload[0])

    def _tick_solve(self):
        k = self.speed_scale.get()
        for _ in range(k):
            if self.solve_idx >= len(self.solve_events):
                self._finish_solving()
                return
            kind, cell = self.solve_events[self.solve_idx]
            self.solve_idx += 1
            if kind == "visit":
                self._paint(cell, C_VISITED)
            elif kind == "frontier":
                self._paint(cell, C_FRONTIER)

    # ---------- 绘制辅助 ----------

    def _paint(self, cell, color):
        cid = self.cell_ids.get(cell)
        if cid is not None:
            self.canvas.itemconfig(cid, fill=color)

    def _paint_active(self, cell):
        if self._active_cell is not None:
            self._paint(self._active_cell, C_CARVED)
        self._active_cell = cell
        if cell is not None:
            self._paint(cell, C_ACTIVE)

    # ---------- 测试辅助（同步跑完全部动画） ----------

    def finish_generation_now(self):
        if self.phase == "generating":
            while self.phase == "generating":
                self._tick_generate()

    def solve_now(self):
        if self.phase == "idle":
            self.solve_animated()
            while self.phase == "solving":
                self._tick_solve()


def run():
    root = tk.Tk()
    MazeApp(root)
    root.mainloop()
