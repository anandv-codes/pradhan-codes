"""Session context assembly and filtering.

Public contract for governed context handover:

- `ContextBroker` — decides whether a session's cached `RepositoryKnowledge`
  is still usable, or whether a fresh scan is required (see `freshness.py`
  for the staleness rule).
- `AgentContextPolicy` / `AGENT_CONTEXT_POLICIES` — coarse, type-level
  allow-lists governing which `ContextType`s a given agent/workflow/tool may
  receive (mirrors `mentor.application.tools.models.AgentToolPolicy`).
- `ContextBundle` / `filter_context_bundle` — the filtered payload shape
  handed to a workflow after policy enforcement.

`ContextBundle` is also the payload shape a future `MCPToolAdapter` will use
when handing session context to an external MCP-based tool or agent — the
same governed, filtered bundle a local workflow receives today, so external
handoff is filtered by construction rather than needing separate enforcement
logic bolted on later.

NOTE (scope, revisit if this stops being true): only `repository_knowledge`
carries real session-cached data today. `findings`, `recommendations`, and
`insights` remain empty until a workflow actually needs prior-session
artifacts as input — populating them without a consumer would be dead data.
`ContextBundle` is currently a plain dataclass, not (de)serializable; add
that once `MCPToolAdapter`'s actual wire format is known, rather than
guessing at a shape now.
"""

from mentor.application.context.broker import ContextBroker
from mentor.application.context.models import ContextBundle, ContextType
from mentor.application.context.policies import (
    AGENT_CONTEXT_POLICIES,
    AgentContextPolicy,
    filter_context_bundle,
)

__all__ = [
    "ContextBroker",
    "ContextBundle",
    "ContextType",
    "AgentContextPolicy",
    "AGENT_CONTEXT_POLICIES",
    "filter_context_bundle",
]
