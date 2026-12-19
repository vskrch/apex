from dataclasses import dataclass, field
from typing import Dict, List, Tuple


class CycleError(ValueError):
    """Raised when the dependency graph contains a cycle."""


class UnknownDependency(LookupError):
    """Raised when a job depends on an id that was never added."""


@dataclass(frozen=True)
class Job:
    id: str
    priority: int = 0
    deps: Tuple[str, ...] = ()
    max_retries: int = 0


@dataclass
class RunResult:
    order: List[str] = field(default_factory=list)
    succeeded: List[str] = field(default_factory=list)
    failed: List[str] = field(default_factory=list)
    blocked: List[str] = field(default_factory=list)
    attempts: Dict[str, int] = field(default_factory=dict)
