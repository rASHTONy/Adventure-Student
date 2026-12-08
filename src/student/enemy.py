"""TODO: implement initial enemy data; introductory gameplay has no enemies."""
from src.api import EnemyDefinition, Position


class Enemy:
    """Expose read-only identity, position, and nonnegative encounter penalty."""

    def __init__(self, enemy_id: str, position: Position, encounter_penalty: int) -> None:
        # raise NotImplementedError("TODO Enemy: implement constructor and properties")
        data = EnemyDefinition(enemy_id, position, encounter_penalty)
        self._enemy_id = data.enemy_id
        self._position = data.position
        self._encounter_penalty = data.encounter_penalty

    @property
    def enemy_id(self) -> str:
        # raise NotImplementedError("TODO Enemy.enemy_id")
        return self._enemy_id

    @property
    def position(self) -> Position:
        # raise NotImplementedError("TODO Enemy.position")
        return self._position

    @property
    def encounter_penalty(self) -> int:
        # raise NotImplementedError("TODO Enemy.encounter_penalty")
        return self._encounter_penalty
