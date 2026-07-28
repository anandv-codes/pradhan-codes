from __future__ import annotations

from uuid import UUID

import structlog
from pydantic import BaseModel

from mentor.application.dto.orchestrator_dtos import (
    ExplainRequest,
    RefactorRequest,
    ReviewRequest,
)
from mentor.application.models.provider import IModelProvider, create_provider
from mentor.application.repository.session_repository import SessionRepository
from mentor.application.tools.definitions import AGENT_POLICIES, TOOL_DEFINITIONS
from mentor.application.tools.registry import ToolRegistry
from mentor.application.workflows.explain_workflow import ExplainWorkflow
from mentor.application.workflows.refactor_workflow import RefactorWorkflow
from mentor.application.workflows.review_workflow import ReviewWorkflow
from mentor.domain.engineering_task.models import EngineeringTask, TaskContext
from mentor.domain.mentor_session.models import MentorSession
from mentor.infrastructure.settings import Settings


class Orchestrator:
    """Workflow orchestrator. Accepts a model provider via dependency injection.

    If no provider is supplied, the orchestrator will construct one from
    `Settings` using the provider factory.
    """

    def __init__(
        self,
        provider: IModelProvider | None = None,
        settings: Settings | None = None,
        session_repo: SessionRepository | None = None,
        tool_registry: ToolRegistry | None = None,
    ) -> None:
        if provider is not None:
            self.provider = provider
        else:
            self.settings = settings or Settings()
            self.provider = create_provider(self.settings)
        self.session_repo = session_repo
        self.tool_registry = tool_registry or self._build_default_registry()

    @staticmethod
    def _build_default_registry() -> ToolRegistry:
        """Build a ToolRegistry pre-loaded with all built-in tool definitions and agent policies."""
        registry = ToolRegistry()
        registry.register_tools(TOOL_DEFINITIONS)
        for policy in AGENT_POLICIES.values():
            registry.set_agent_policy(policy)
        return registry

    def _load_or_create_session(self, session_id: str) -> MentorSession:
        """Load an existing session by id, or start a new one under that id.

        Falls back to a session with a freshly generated id when `session_id`
        is not a valid UUID, since `MentorSession` would otherwise reject it.
        """
        assert self.session_repo is not None
        session = self.session_repo.load_session(session_id)
        if session is not None:
            return session

        try:
            return MentorSession(id=UUID(session_id))
        except ValueError:
            return MentorSession()

    def _persist_artifact(
        self,
        session: MentorSession,
        artifact: BaseModel,
        workspace_ids: list[UUID],
        task: EngineeringTask | None = None,
        task_ids: list[UUID] | None = None,
    ) -> None:
        """Save an artifact, link it to the session workspace, and optionally
        append its id to a task-level list.

        A failure while saving or linking a single artifact is swallowed so
        it does not abort persistence of the rest of the workflow's output.
        """
        log = structlog.get_logger()
        assert self.session_repo is not None
        try:
            self.session_repo.save_artifact(artifact)
        except Exception:
            return

        artifact_id = getattr(artifact, "id", None)
        if artifact_id is None:
            return

        artifact_type = artifact.__class__.__name__

        workspace_ids.append(artifact_id)
        if task_ids is not None:
            task_ids.append(artifact_id)

        log.info("artifact.persisted", artifact_type=artifact_type, artifact_id=str(artifact_id))
        try:
            self.session_repo.link_artifact_to_session(str(artifact_id), str(session.id))
        except Exception:
            pass

    def _create_and_persist_task(
        self,
        session: MentorSession,
        input_args: dict,
    ) -> EngineeringTask:
        """Create an EngineeringTask owned by the session and persist it.

        The task id is appended to the session's task_ids list. The session is
        saved back to the repository after the id is recorded.
        """
        assert self.session_repo is not None
        task = EngineeringTask(input_args=input_args, session_id=session.id)
        if task.id not in session.task_ids:
            session.task_ids.append(task.id)
        self.session_repo.save_task(task)
        self.session_repo.save_session(session)
        return task

    async def run_review(
        self,
        context: TaskContext | dict | ReviewRequest | None = None,
        session_id: str | None = None,
    ) -> str:
        """Run the Review workflow: repository scan -> architecture -> code -> teaching -> synth.

        Returns a human-readable synthesized report string.
        """
        # Normalize context
        if isinstance(context, ReviewRequest):
            context = context.context

        if isinstance(context, dict) or context is None:
            tc = TaskContext(cli_args=(context or {}), config_snapshot={}, workspace_snapshot={})
        else:
            tc = context

        # Delegate reasoning to workflow
        workflow = ReviewWorkflow(provider=self.provider, tool_registry=self.tool_registry)
        result = await workflow.execute(tc)

        # Persist artifacts and update session workspace when repository provided
        if self.session_repo and session_id:
            session = self._load_or_create_session(session_id)
            task = self._create_and_persist_task(session, {"workflow": "review"})

            for finding in result.findings:
                self._persist_artifact(
                    session, finding, session.workspace.insights, task_ids=task.findings
                )

            for recommendation in result.recommendations:
                self._persist_artifact(
                    session,
                    recommendation,
                    session.workspace.recommendations,
                    task_ids=task.recommendations,
                )

            for insight in result.insights:
                self._persist_artifact(
                    session, insight, session.workspace.insights, task_ids=task.insights
                )

            self.session_repo.save_task(task)
            self.session_repo.save_session(session)

        return result.report

    async def run_explain(
        self,
        context: dict | TaskContext | ExplainRequest | None = None,
        symbol: str | None = None,
        session_id: str | None = None,
    ) -> str:
        """Run the Explain workflow: build context -> ConceptTeacher -> persist -> format.

        Returns a human-readable explanation for `symbol`.
        """
        if isinstance(context, ExplainRequest):
            symbol = context.symbol
            context = context.context

        if isinstance(context, TaskContext):
            tc = context
        else:
            tc = TaskContext(cli_args=(context or {}), config_snapshot={}, workspace_snapshot={})

        if not symbol:
            raise ValueError("run_explain requires a symbol or concept name to explain")

        # Delegate reasoning to workflow
        workflow = ExplainWorkflow(provider=self.provider)
        result = await workflow.execute(tc, symbol=symbol)

        # Persist artifacts and update session workspace when repository provided
        if self.session_repo and session_id:
            session = self._load_or_create_session(session_id)
            task = self._create_and_persist_task(
                session, {"workflow": "explain", "symbol": symbol or ""}
            )
            for insight in result.insights:
                self._persist_artifact(
                    session, insight, session.workspace.insights, task_ids=task.insights
                )
            self.session_repo.save_task(task)
            self.session_repo.save_session(session)

        return result.report

    async def run_refactor(
        self,
        context: dict | TaskContext | RefactorRequest | None = None,
        target: str | None = None,
        session_id: str | None = None,
    ) -> str:
        """Run the Refactor workflow: repository scan -> RefactoringPlanner -> persist.

        Returns a concise human-readable summary of the created PatchProposal.
        """
        if isinstance(context, RefactorRequest):
            target = context.target
            context = context.context

        if isinstance(context, TaskContext):
            tc = context
        else:
            tc = TaskContext(cli_args=(context or {}), config_snapshot={}, workspace_snapshot={})

        if not target:
            raise ValueError("run_refactor requires a target parameter")

        # Delegate reasoning to workflow
        workflow = RefactorWorkflow(provider=self.provider, tool_registry=self.tool_registry)
        result = await workflow.execute(tc, target=target)

        # Persist artifacts and update session workspace when repository provided
        if self.session_repo and session_id:
            session = self._load_or_create_session(session_id)
            task = self._create_and_persist_task(
                session, {"workflow": "refactor", "target": target or ""}
            )
            for patch in result.patch_proposals:
                self._persist_artifact(
                    session, patch, session.workspace.recommendations, task_ids=task.patch_proposals
                )
            self.session_repo.save_task(task)
            self.session_repo.save_session(session)

        return result.report

