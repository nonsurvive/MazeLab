"""用六种收集顺序的独立距离计算校验状态 BFS。"""
from itertools import permutations
from random import Random

import pytest

from mazelab.challenge import Challenge
from mazelab.generators import GENERATORS, braid
from mazelab.maze import Maze
from mazelab.solvers import bfs_solve


@pytest.mark.parametrize("method", GENERATORS)
@pytest.mark.parametrize("loops", [0, 0.6])
def test_route_matches_all_orders(method, loops):
    maze = Maze(8, 9)
    list(GENERATORS[method]["func"](maze, rng=Random(12)))
    list(braid(maze, loops, rng=Random(12)))
    game = Challenge(maze, 2026)
    assert game.gems == Challenge(maze, 2026).gems
    assert len(game.gems) == 3
    assert not {maze.start, maze.end}.intersection(game.gems)
    start, end = maze.start, maze.end
    totals = []
    for order in permutations(game.gems):
        total = 0
        for a, b in zip((start, *order), (*order, end)):
            maze.start, maze.end = a, b
            total += bfs_solve(maze).path_len
        totals.append(total)
    maze.start, maze.end = start, end
    assert game.optimal == min(totals)
    for cell in game.route[1:]:
        assert game.move(cell)
    assert game.won and game.stars == 3
    assert not game.move(game.route[-2])


def test_locked_exit_backtracking_and_hint():
    maze = Maze(1, 5, end=(0, 1))
    for i in range(4):
        maze.carve((0, i), (0, i+1))
    game = Challenge(maze, 1)
    assert not game.move((0, 2)) and game.steps == 0
    assert game.move(maze.end) and not game.won
    assert game.optimal == 7 and game.stars == 0
    while not game.won:
        assert game.steps < 7 and game.move(game.hint())
    assert game.stars == 2 and game.hint() is None


def test_closed_wall_and_long_detour():
    maze = Maze(2, 2)
    for a, b in [((0, 0), (0, 1)), ((0, 1), (1, 1)), ((1, 1), (1, 0))]:
        maze.carve(a, b)
    game = Challenge(maze, 0)
    assert not game.move((1, 0))
    assert game.move((0, 1)) and game.move((0, 0))
    for cell in game.shortest_route()[1:]:
        game.move(cell)
    assert game.stars == 1


def test_disconnected():
    with pytest.raises(ValueError):
        Challenge(Maze(3, 3), 0)
