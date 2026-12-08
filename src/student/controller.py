"""TODO: select one public action from each immutable world observation."""
from collections import deque

from src.api import WorldAction, WorldActionType, WorldSnapshot

MOVES = (
    (WorldActionType.MOVE_NORTH, -1, 0),
    (WorldActionType.MOVE_SOUTH, 1, 0),
    (WorldActionType.MOVE_WEST, 0, -1),
    (WorldActionType.MOVE_EAST, 0, 1),
)


class AgentController:
    """A new controller is constructed for each run; arrival still needs EXIT."""

    def __init__(self) -> None:
        # raise NotImplementedError("TODO AgentController: implement constructor and choose_action")
        self._plan = []
        self._expected = None

        self.state = None
        self.allowed = ()
        self.start = None
        self.goal = None
        self.patrols = []
        self.artifacts = []
        self.enemies = []
        self.last_turn = 0

    def choose_action(self, state: WorldSnapshot, agent_id: str) -> WorldAction:
        # Return an exact WorldAction; illegal responses are rejected, not changed to WAIT.
        # raise NotImplementedError("TODO AgentController.choose_action")
        now = (state.agent_position, state.turn, state.collected_artifact_ids, state.defeated_enemy_ids)
        if now != self._expected or not self._plan:
            self._plan = self.make_plan(state)
        if not self._plan:
            return WorldAction.wait()
        action, self._expected = self._plan.pop(0)
        return action

    def make_plan(self, state):
        self.read_world(state)

        finished_nodes, came_from = self.search()
        if not finished_nodes:
            return []

        best = max(finished_nodes, key=self.score)

        actions = self.actions_to(best, came_from)
        return self.add_expectations(actions)

    def read_world(self, state):
        level = state.level
        self.state = state
        self.allowed = state.allowed_actions
        self.start = (state.agent_position.row, state.agent_position.column)
        self.goal = (level.exit.row, level.exit.column)

        self.patrols = list(level.patrols)
        patrol_ids = [p.enemy_id for p in self.patrols]

        self.artifacts = []
        if WorldActionType.COLLECT in self.allowed:
            self.artifacts = [a for a in level.artifacts
                              if a.artifact_id not in state.collected_artifact_ids]

        self.enemies = [e for e in level.enemies if e.enemy_id not in patrol_ids]

        self.last_turn = state.max_turns - 1
        if state.deadline_turn is not None:
            self.last_turn = min(self.last_turn, state.deadline_turn - 1)

    def search(self):
        state = self.state
        first = (self.start, frozenset(state.collected_artifact_ids),
                 frozenset(state.defeated_enemy_ids), state.turn)

        came_from = {self.key(first): None}
        queue = deque([first])
        finished_nodes = []

        while queue:
            node = queue.popleft()
            cell, collected, defeated, turn = node
            if cell == self.goal:
                finished_nodes.append(node)
            if turn + 1 > self.last_turn:
                continue
            for new_cell, new_collected, new_defeated, action in self.options_from(node):
                if new_cell in self.patrol_cells(turn + 1):
                    continue
                new_node = (new_cell, new_collected, new_defeated, turn + 1)
                if self.key(new_node) not in came_from:
                    came_from[self.key(new_node)] = (node, action)
                    queue.append(new_node)

        return finished_nodes, came_from

    def options_from(self, node):
        cell, collected, defeated, turn = node
        options = []

        for kind, row_change, column_change in MOVES:
            target = (cell[0] + row_change, cell[1] + column_change)
            if (kind in self.allowed and self.is_floor(target)
                    and not self.enemy_standing_at(target, defeated)
                    and target not in self.patrol_cells(turn)):
                options.append((target, collected, defeated, WorldAction(kind)))

        for artifact in self.artifacts:
            here = (artifact.position.row, artifact.position.column) == cell
            if here and artifact.artifact_id not in collected:
                action = WorldAction(WorldActionType.COLLECT, target_id=artifact.artifact_id)
                options.append((cell, collected | {artifact.artifact_id}, defeated, action))

        if WorldActionType.ENGAGE in self.allowed:
            for enemy in self.enemies:
                distance = abs(enemy.position.row - cell[0]) + abs(enemy.position.column - cell[1])
                if distance == 1 and enemy.enemy_id not in defeated:
                    action = WorldAction(WorldActionType.ENGAGE, target_id=enemy.enemy_id)
                    options.append((cell, collected, defeated | {enemy.enemy_id}, action))

        if self.patrols and WorldActionType.WAIT in self.allowed:
            options.append((cell, collected, defeated, WorldAction.wait()))

        return options

    def key(self, node):
        return node if self.patrols else node[:3]

    def is_floor(self, cell):
        row, column = cell
        terrain = self.state.terrain
        return (0 <= row < terrain.rows and 0 <= column < terrain.columns
                and terrain.terrain_rows[row][column] == ".")

    def patrol_cells(self, turn):
        cells = set()
        for patrol in self.patrols:
            spot = patrol.positions[(patrol.initial_phase + turn) % patrol.period]
            cells.add((spot.row, spot.column))
        return cells

    def enemy_standing_at(self, cell, defeated):
        for enemy in self.enemies:
            if (enemy.position.row, enemy.position.column) == cell and enemy.enemy_id not in defeated:
                return True
        return False

    def score(self, node):
        state = self.state
        cell, collected, defeated, turn = node
        points = sum(a.value for a in self.artifacts if a.artifact_id in collected)
        penalties = sum(e.encounter_penalty for e in self.enemies if e.enemy_id in defeated)
        total_cost = turn + 1 + penalties
        too_costly = total_cost - state.baseline_cost >= state.zero_score_excess
        return (not too_costly,
                points - state.deduction_rate * total_cost,
                -turn)

    def actions_to(self, node, came_from):
        actions = []
        while came_from[self.key(node)] is not None:
            node, action = came_from[self.key(node)]
            actions.append(action)
        actions.reverse()
        return actions

    def add_expectations(self, actions):
        state = self.state
        position = state.agent_position
        collected = set(state.collected_artifact_ids)
        defeated = set(state.defeated_enemy_ids)
        turn = state.turn
        plan = []
        for action in actions:
            for move, row_change, column_change in MOVES:
                if action.action_type is move:
                    position = type(position)(position.row + row_change, position.column + column_change)
            if action.action_type is WorldActionType.COLLECT:
                collected.add(action.target_id)
            if action.action_type is WorldActionType.ENGAGE:
                defeated.add(action.target_id)
            turn += 1
            plan.append((action, (position, turn, tuple(sorted(collected)), tuple(sorted(defeated)))))
        plan.append((WorldAction(WorldActionType.EXIT), None))
        return plan
