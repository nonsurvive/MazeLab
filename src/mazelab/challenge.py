"""水晶挑战。位置相同、持有水晶不同的局面必须分别搜索。"""
from collections import deque
from random import Random

from .maze import Cell, Maze


class Challenge:
    def __init__(self, maze: Maze, seed: int):
        self.maze = maze
        cells = [c for c in maze.walls if c not in (maze.start, maze.end)]
        self.gems = {c: 1 << i for i, c in enumerate(Random(seed).sample(cells, min(3, len(cells))))}
        self.full = (1 << len(self.gems)) - 1
        self.position = maze.start
        self.mask = self.steps = self.hints = 0
        self.route = self.shortest_route()
        self.optimal = len(self.route) - 1

    @property
    def won(self):
        return self.position == self.maze.end and self.mask == self.full

    @property
    def stars(self):
        if not self.won:
            return 0
        if self.steps == self.optimal and not self.hints:
            return 3
        return 2 if self.steps * 4 <= self.optimal * 5 else 1

    def move(self, destination: Cell) -> bool:
        if self.won or destination not in self.maze.open_neighbors(self.position):
            return False
        self.position = destination
        self.mask |= self.gems.get(destination, 0)
        self.steps += 1
        return True

    def hint(self) -> Cell | None:
        if self.won:
            return None
        self.hints += 1
        return self.shortest_route()[1]

    def shortest_route(self) -> list[Cell]:
        start = (self.position, self.mask)
        goal = (self.maze.end, self.full)
        parent = {start: None}
        queue = deque([start])
        while queue:
            state = queue.popleft()
            if state == goal:
                path = []
                while state is not None:
                    path.append(state[0])
                    state = parent[state]
                return path[::-1]
            cell, mask = state
            for neighbor in self.maze.open_neighbors(cell):
                nxt = (neighbor, mask | self.gems.get(neighbor, 0))
                if nxt not in parent:
                    parent[nxt] = state
                    queue.append(nxt)
        raise ValueError("无法收齐水晶并抵达出口")
