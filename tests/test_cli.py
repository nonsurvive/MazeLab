"""命令行与字符画的单元测试。"""
import pytest

from mazelab import Maze
from mazelab.bench import build_maze
from mazelab.cli import run_cli
from mazelab.render import to_ascii


@pytest.mark.parametrize("rows,cols", [(1, 1), (1, 4), (4, 1), (3, 5)])
def test_ascii_border_is_closed(rows, cols):
    lines = to_ascii(Maze(rows, cols)).split("\n")
    assert lines[0] == lines[-1] == "+-" * cols + "+"
    assert all(line[0] in "+|" and line[-1] in "+|" for line in lines)


def test_solve_all_with_ascii_prints_maze(capsys):
    """README 的示例命令：--solve all 与 --ascii 同用时也要打印字符画。"""
    assert run_cli(["--size", "9", "--seed", "42", "--solve", "all", "--ascii"]) == 0
    out = capsys.readouterr().out
    assert "BFS 广度优先" in out
    assert to_ascii(build_maze("backtracker", 9, 42)) in out


def test_cli_maze_matches_bench_and_gui_seed(capsys):
    """带环路时，CLI 与 bench/GUI 的同种子迷宫必须相同。"""
    run_cli(["--size", "13", "--seed", "2026", "--loops", "0.3", "--solve", "none", "--ascii"])
    assert to_ascii(build_maze("backtracker", 13, 2026, 0.3)) in capsys.readouterr().out


@pytest.mark.parametrize("argv", [
    ["--size", "0"], ["--rows", "-1"], ["--cols", "0"],
    ["--loops", "30"], ["--loops", "-0.1"], ["--loops", "nan"],
    ["--bench", "--loops", "30"], ["--bench", "--trials", "0"],
])
def test_invalid_arguments_rejected(argv, capsys):
    with pytest.raises(SystemExit) as exc:
        run_cli(argv)
    assert exc.value.code == 2
    assert "必须" in capsys.readouterr().err
