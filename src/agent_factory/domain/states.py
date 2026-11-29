"""Explicit state machine definitions and transition table (INV-04, Section 4)."""

from collections import deque
from enum import StrEnum


class ProjectState(StrEnum):
    """Valid states for a project in Agent Factory."""

    IDLE = "IDLE"
    INTERVIEW = "INTERVIEW"
    DEBATE = "DEBATE"
    MEDIATION = "MEDIATION"
    WAITING_APPROVAL = "WAITING_APPROVAL"
    BUILDING = "BUILDING"
    VERIFYING = "VERIFYING"
    DELIVERED = "DELIVERED"
    FAILED = "FAILED"
    CHANGE_REQUEST = "CHANGE_REQUEST"


class IllegalTransition(Exception):
    """Raised when attempting a state transition not in ALLOWED_TRANSITIONS (INV-04)."""

    def __init__(self, current: ProjectState, target: ProjectState) -> None:
        self.current = current
        self.target = target
        super().__init__(f"Illegal transition from {current} to {target}")


ALLOWED_TRANSITIONS: dict[ProjectState, frozenset[ProjectState]] = {
    ProjectState.IDLE: frozenset({ProjectState.INTERVIEW}),
    ProjectState.INTERVIEW: frozenset({ProjectState.DEBATE, ProjectState.FAILED}),
    ProjectState.DEBATE: frozenset({ProjectState.MEDIATION, ProjectState.FAILED}),
    ProjectState.MEDIATION: frozenset({ProjectState.WAITING_APPROVAL, ProjectState.FAILED}),
    ProjectState.WAITING_APPROVAL: frozenset(
        {
            ProjectState.INTERVIEW,
            ProjectState.DEBATE,
            ProjectState.BUILDING,
            ProjectState.FAILED,
        }
    ),
    ProjectState.BUILDING: frozenset({ProjectState.VERIFYING, ProjectState.FAILED}),
    ProjectState.VERIFYING: frozenset(
        {
            ProjectState.BUILDING,
            ProjectState.DELIVERED,
            ProjectState.FAILED,
        }
    ),
    ProjectState.DELIVERED: frozenset({ProjectState.CHANGE_REQUEST, ProjectState.VERIFYING}),
    ProjectState.CHANGE_REQUEST: frozenset({ProjectState.INTERVIEW, ProjectState.FAILED}),
    ProjectState.FAILED: frozenset(),
}


RETRYABLE_SOURCE_STATES: frozenset[ProjectState] = frozenset(
    {
        ProjectState.FAILED,
        ProjectState.INTERVIEW,
        ProjectState.BUILDING,
        ProjectState.VERIFYING,
        ProjectState.DEBATE,
        ProjectState.MEDIATION,
    }
)

RETRYABLE_TARGET_STATES: frozenset[ProjectState] = frozenset(
    {
        ProjectState.INTERVIEW,
        ProjectState.DEBATE,
        ProjectState.MEDIATION,
        ProjectState.WAITING_APPROVAL,
        ProjectState.BUILDING,
        ProjectState.VERIFYING,
    }
)


def can_transition(current: ProjectState, target: ProjectState) -> bool:
    """Return True if transitioning from current to target is allowed."""
    allowed = ALLOWED_TRANSITIONS.get(current, frozenset())
    return target in allowed


def validate_transition(
    current: ProjectState,
    target: ProjectState,
    *,
    allow_retry: bool = False,
) -> ProjectState:
    """Validate transition from current to target or raise IllegalTransition."""
    if allow_retry and current in RETRYABLE_SOURCE_STATES and target in RETRYABLE_TARGET_STATES:
        return target
    if not can_transition(current, target):
        raise IllegalTransition(current, target)
    return target


def reconcile_state(
    current_state: ProjectState,
    target_state: ProjectState,
    *,
    allow_retry: bool = False,
) -> list[ProjectState]:
    """Compute and validate a step-by-step legal transition path from current_state to target_state."""
    if current_state == target_state:
        return []

    queue: deque[tuple[ProjectState, list[ProjectState]]] = deque([(current_state, [])])
    visited: set[ProjectState] = {current_state}

    while queue:
        node, path = queue.popleft()
        neighbors: list[ProjectState] = sorted(
            ALLOWED_TRANSITIONS.get(node, frozenset()),
            key=lambda s: s.value,
        )
        if allow_retry and node == current_state and node in RETRYABLE_SOURCE_STATES:
            for retry_target in sorted(RETRYABLE_TARGET_STATES, key=lambda s: s.value):
                if retry_target not in neighbors:
                    neighbors.append(retry_target)

        for nxt in neighbors:
            if nxt in visited:
                continue
            new_path = [*path, nxt]
            if nxt == target_state:
                cursor = current_state
                for idx, step_state in enumerate(new_path):
                    validate_transition(
                        cursor,
                        step_state,
                        allow_retry=(allow_retry and idx == 0 and not can_transition(cursor, step_state)),
                    )
                    cursor = step_state
                return new_path
            visited.add(nxt)
            queue.append((nxt, new_path))

    raise IllegalTransition(current_state, target_state)
