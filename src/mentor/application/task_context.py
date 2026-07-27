from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from mentor.domain.engineering_task.models import TaskContext


@dataclass(frozen=True)
class TaskContextBuilder:
    cli_args: dict[str, Any]
    config_snapshot: dict[str, Any]
    workspace_snapshot: dict[str, Any]

    def build(self) -> TaskContext:
        return TaskContext(
            cli_args=self.cli_args,
            config_snapshot=self.config_snapshot,
            workspace_snapshot=self.workspace_snapshot,
        )
