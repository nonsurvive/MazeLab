"""GUI 冒烟测试：在无显示环境下自动跳过；验证界面可以构建、生成、求解。"""
import pytest

tkinter = pytest.importorskip("tkinter")


def test_gui_smoke():
    try:
        root = tkinter.Tk()
    except tkinter.TclError:
        pytest.skip("无可用显示环境，跳过 GUI 测试")
    try:
        from mazelab.gui import MazeApp
        app = MazeApp(root)

        app.loop_scale.set(30)          # 带环路生成，覆盖 braid 分支
        app.regenerate()
        assert app.phase == "generating"
        app.finish_generation_now()
        assert app.phase == "idle"
        assert app.maze.is_perfect() or app.maze.connected()

        app.solve_now()
        assert app.solve_result is not None
        assert app.solve_result.path is not None

        app.run_comparison()            # 一键对比不抛异常
        app._set_endpoint(type("E", (), {"x": app.ox + 5 * app.cell_px,
                                         "y": app.oy + 5 * app.cell_px})(),
                          is_start=True)  # 模拟点击换起点
        root.update()
    finally:
        root.destroy()

def test_challenge_controls():
    try:
        root = tkinter.Tk()
    except tkinter.TclError:
        pytest.skip("无可用显示环境")
    try:
        from mazelab.gui import MazeApp
        app = MazeApp(root)
        app.start_game()
        root.update()
        assert app.game.optimal == 54
        app.canvas.focus_force()
        root.update()
        app.canvas.event_generate("<KeyPress-h>")
        assert app.game.hints == 1
        app.canvas.event_generate("<KeyPress-Right>")
        assert app.game.steps == 1
        app.start_game()
        assert app.game.steps == app.game.hints == 0
        for cell in app.game.route[1:]:
            app._move(cell)
        assert app.phase == "won"
        app.clear_overlays()
        app.maze.end = app.maze.start
        app.solve_now()
        assert app.solve_result.path_len == 0
        app.size_var.set("122")
        app.regenerate()
        assert app.phase == "idle" and "121" in app.status_var.get()
    finally:
        root.destroy()
