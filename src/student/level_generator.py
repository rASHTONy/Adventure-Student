"""TODO: build a canonical level using the injected terrain generator."""
import random
from collections import deque

from src.api import (GenerationFailure, LevelDefinition, LevelSpecification, Position,
                     TerrainGeneratorContract, TerrainTopology, to_artifact_definition,
                     to_character_definition, to_enemy_definition)
from .artifact import Artifact
from .character import Character
from .enemy import Enemy

DIRECTIONS = ((-1, 0), (1, 0), (0, -1), (0, 1))


def floor_neighbors(floor, cell):
    return [(cell[0] + dr, cell[1] + dc) for dr, dc in DIRECTIONS
            if (cell[0] + dr, cell[1] + dc) in floor]


def distances_from(floor, source, banned_edge=None):
    dist = {source: 0}
    queue = deque([source])
    while queue:
        cell = queue.popleft()
        for nxt in floor_neighbors(floor, cell):
            if (cell, nxt) != banned_edge and (nxt, cell) != banned_edge and nxt not in dist:
                dist[nxt] = dist[cell] + 1
                queue.append(nxt)
    return dist


def has_second_route(floor, start, exit_):
    dist = distances_from(floor, start)
    route, cell = [], exit_
    while cell != start:
        before = next(n for n in floor_neighbors(floor, cell) if dist.get(n) == dist[cell] - 1)
        route.append((before, cell))
        cell = before
    return any(exit_ in distances_from(floor, start, edge) for edge in route)


class LevelGenerator:
    """Use the supplied TerrainGeneratorContract; do not instantiate a replacement."""

    def __init__(self, terrain_generator: TerrainGeneratorContract) -> None:
        # raise NotImplementedError("TODO LevelGenerator: retain injected generator and implement generate_level")
        self._terrain_generator = terrain_generator

    def generate_level(self, specification: LevelSpecification, seed: int) -> LevelDefinition:
        # Preserve specification identities and seed; choose valid opposite endpoints.
        # raise NotImplementedError("TODO LevelGenerator.generate_level")
        for attempt in range(specification.max_attempts):
            terrain = self._terrain_generator.generate_terrain(specification.terrain_spec, seed + attempt)
            rng = random.Random(seed * 1_000_003 + attempt)
            level = self._build_level(specification, seed, terrain, rng)
            if level is not None:
                return level
        raise GenerationFailure("LevelGenerator", "no acceptable level within the attempt budget")

    def _build_level(self, spec, seed, terrain, rng):
        floor = {(r, c) for r, row in enumerate(terrain.terrain_rows) for c, ch in enumerate(row) if ch == "."}
        dead_ends = sum(len(floor_neighbors(floor, cell)) == 1 for cell in floor)
        junctions = sum(len(floor_neighbors(floor, cell)) >= 3 for cell in floor)
        if junctions < spec.min_branch_tiles or dead_ends > spec.max_dead_end_tiles:
            return None

        leaves_only = spec.terrain_spec.topology is not TerrainTopology.GENERAL
        pairs = []
        for start in sorted(floor):
            for exit_, moves in distances_from(floor, start).items():
                is_leaf_pair = len(floor_neighbors(floor, start)) == 1 and len(floor_neighbors(floor, exit_)) == 1
                if (moves and spec.min_route_moves <= moves <= spec.max_route_moves
                        and moves + spec.enemy_count + 1 <= spec.max_turns
                        and (is_leaf_pair or not leaves_only)):
                    pairs.append((start, exit_, moves))
        if not pairs:
            return None
        longest = max(moves for _, _, moves in pairs)
        pairs = [p for p in pairs if p[2] * 5 >= longest * 3]
        rng.shuffle(pairs)
        for start, exit_, _ in pairs:
            if not spec.require_alternate_path or has_second_route(floor, start, exit_):
                break
        else:
            return None

        free = sorted(floor if spec.allow_entities_on_endpoints else floor - {start, exit_})
        enemy_cells = [c for c in free if c != start]
        if not spec.allow_entity_overlap and spec.artifact_count + spec.enemy_count > len(free):
            return None
        if spec.enemy_count > len(enemy_cells):
            return None
        enemy_spots = rng.sample(enemy_cells, spec.enemy_count)
        if spec.allow_entity_overlap:
            artifact_spots = [rng.choice(free) for _ in range(spec.artifact_count)]
        else:
            rest = [c for c in free if c not in enemy_spots]
            if spec.artifact_count > len(rest):
                return None
            artifact_spots = rng.sample(rest, spec.artifact_count)

        artifacts = tuple(to_artifact_definition(Artifact(
            f"artifact-{i}", Position(*cell), rng.randint(spec.artifact_value_min, spec.artifact_value_max)))
            for i, cell in enumerate(artifact_spots))
        enemies = tuple(to_enemy_definition(Enemy(
            f"enemy-{i}", Position(*cell), rng.randint(spec.enemy_penalty_min, spec.enemy_penalty_max)))
            for i, cell in enumerate(enemy_spots))
        return LevelDefinition(
            level_id=spec.level_id, profile_id=spec.profile_id, seed=seed, terrain=terrain,
            start=Position(*start), exit=Position(*exit_),
            character=to_character_definition(Character(spec.agent_id)),
            artifacts=artifacts, enemies=enemies)
