"""TODO: generate canonical terrain deterministically from specification and seed."""
import random

from src.api import GenerationFailure, Terrain, TerrainGenerationSpec, TerrainTopology

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def neighbors(cell, rows, columns):
    return [(cell[0] + dr, cell[1] + dc) for dr, dc in DIRECTIONS
            if 0 <= cell[0] + dr < rows and 0 <= cell[1] + dc < columns]


def straight_path(rows, columns, n, rng):
    can_go_across, can_go_down = n <= columns, n <= rows
    if can_go_across and (not can_go_down or rng.random() < 0.5):
        row, first = rng.randrange(rows), rng.randrange(columns - n + 1)
        return {(row, first + i) for i in range(n)}
    column, first = rng.randrange(columns), rng.randrange(rows - n + 1)
    return {(first + i, column) for i in range(n)}


def bent_path(rows, columns, n, rng):
    path = []
    steps = [5000]

    def extend():
        steps[0] -= 1
        if steps[0] < 0:
            return False
        if len(path) == n:
            return len({r for r, _ in path}) > 1 and len({c for _, c in path}) > 1
        options = neighbors(path[-1], rows, columns)
        rng.shuffle(options)
        for cell in options:
            touching = [x for x in neighbors(cell, rows, columns) if x in path]
            if cell not in path and touching == [path[-1]]:
                path.append(cell)
                if extend():
                    return True
                path.pop()
        return False

    for _ in range(50):
        path[:] = [(rng.randrange(rows), rng.randrange(columns))]
        if steps[0] < 0:
            return None
        if extend():
            return set(path)
    return None


def branching_tree(rows, columns, n, rng):
    for _ in range(150):
        cells = {(rng.randrange(rows), rng.randrange(columns))}
        while len(cells) < n:
            options = sorted({x for cell in cells for x in neighbors(cell, rows, columns)
                              if x not in cells
                              and sum(y in cells for y in neighbors(x, rows, columns)) == 1})
            if not options:
                break
            cells.add(rng.choice(options))
        has_junction = any(sum(y in cells for y in neighbors(c, rows, columns)) >= 3 for c in cells)
        if len(cells) == n and has_junction:
            return cells
    return None


def general_blob(rows, columns, n, rng):
    cells = {(rng.randrange(rows), rng.randrange(columns))}
    while len(cells) < n:
        weight = {}
        for cell in cells:
            for x in neighbors(cell, rows, columns):
                if x not in cells:
                    weight[x] = weight.get(x, 0) + 1
        options = sorted(weight)
        cells.add(rng.choices(options, [weight[x] for x in options])[0])
    return cells


class TerrainGenerator:
    """Keep state local; identical inputs must also agree across fresh instances."""

    def __init__(self) -> None:
        # raise NotImplementedError("TODO TerrainGenerator: implement constructor and generate_terrain")
        pass

    def generate_terrain(self, specification: TerrainGenerationSpec, seed: int) -> Terrain:
        # This workbench accepts only its documented public introductory family.
        # raise NotImplementedError("TODO TerrainGenerator.generate_terrain")
        rows, columns = specification.rows, specification.columns
        topology = specification.topology
        builder = {TerrainTopology.STRAIGHT_PATH: straight_path,
                   TerrainTopology.BENT_PATH: bent_path,
                   TerrainTopology.BRANCHING_TREE: branching_tree,
                   TerrainTopology.GENERAL: general_blob}[topology]

        smallest = {TerrainTopology.STRAIGHT_PATH: 2, TerrainTopology.BENT_PATH: 3,
                    TerrainTopology.BRANCHING_TREE: 4, TerrainTopology.GENERAL: 1}[topology]
        largest = specification.max_open_tiles
        if topology is TerrainTopology.STRAIGHT_PATH:
            largest = min(largest, max(rows, columns))
        smallest = max(smallest, specification.min_open_tiles)

        sizes = list(range(smallest, largest + 1))
        if sizes:
            first = sizes[seed % len(sizes)]
            sizes = [first] + [n for n in sizes if n != first]

        for n in sizes:
            for attempt in range(specification.max_attempts):
                rng = random.Random((seed * 1_000_003 + n) * 101 + attempt)
                cells = builder(rows, columns, n, rng)
                if cells:
                    return Terrain(tuple("".join("." if (r, c) in cells else "#" for c in range(columns))
                                         for r in range(rows)))
        raise GenerationFailure("TerrainGenerator", "could not build a floor plan for this specification")
