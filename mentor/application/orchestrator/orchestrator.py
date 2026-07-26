from __future__ import annotations

from mentor.application.dto.orchestrator_dtos import (
    ExplainRequest,
    RefactorRequest,
    ReviewRequest,
)
from mentor.application.models.provider import IModelProvider, create_provider
from mentor.application.reasoning.architecture_reviewer import ArchitectureReviewer
from mentor.application.reasoning.code_reviewer import CodeReviewer
from mentor.application.reasoning.concept_teacher import ConceptTeacher
from mentor.application.reasoning.refactoring_planner import RefactoringPlanner
from mentor.application.repository.session_repository import SessionRepository
from mentor.application.synthesizer.synthesizer import KnowledgeSynthesizer
from mentor.domain.engineering_task.models import TaskContext
from mentor.domain.recommendation.models import PatchProposal
from mentor.execution.repo_scanner import RepositoryScanner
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
    ) -> None:
        if provider is not None:
            self.provider = provider
        else:
            self.settings = settings or Settings()
            self.provider = create_provider(self.settings)
        self.session_repo = session_repo

    def run_review(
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

        # 1) Repository scan
        repo_path = tc.workspace_snapshot.get("path", ".")
        scanner = RepositoryScanner(repo_path)
        repo_knowledge = scanner.scan()

        # 2) Reasoning modules
        arch = ArchitectureReviewer(provider=self.provider)
        arch_out = arch.run(tc)

        code = CodeReviewer(provider=self.provider)
        code_out = code.run(tc)

        teacher = ConceptTeacher(provider=self.provider)
        teach_out = teacher.run(tc, topic="architecture summary")

        # 3) Use the KnowledgeSynthesizer to construct typed artifacts
        synthesizer = KnowledgeSynthesizer()
        synthesized = synthesizer.synthesize(
            repo=repo_knowledge,
            arch_out=arch_out if isinstance(arch_out, dict) else None,
            code_out=code_out if isinstance(code_out, dict) else None,
            teach_out=teach_out if isinstance(teach_out, dict) else None,
            refactor_out=None,
        )

        # Persist synthesized artifacts and update session workspace when repository provided
        if self.session_repo and session_id:
            session = self.session_repo.load_session(session_id)
            if session is None:
                # create a new session object using the requested id if not found
                from uuid import UUID

                from mentor.domain.mentor_session.models import MentorSession

                try:
                    session = MentorSession(id=UUID(session_id))
                except ValueError:
                    session = MentorSession()

            # save artifacts into artifacts table and attach ids to workspace
            for f in synthesized.get("findings", []):
                try:
                    self.session_repo.save_artifact(f)
                    fid = getattr(f, "id", None)
                    if fid is not None:
                        session.workspace.insights.append(fid)
                        try:
                            self.session_repo.link_artifact_to_session(str(fid), str(session.id))
                        except Exception:
                            pass
                except Exception:
                    continue

            for r in synthesized.get("recommendations", []):
                try:
                    self.session_repo.save_artifact(r)
                    rid = getattr(r, "id", None)
                    if rid is not None:
                        session.workspace.recommendations.append(rid)
                        try:
                            self.session_repo.link_artifact_to_session(str(rid), str(session.id))
                        except Exception:
                            pass
                except Exception:
                    continue

            # persist repository knowledge as a session workspace entry
            try:
                from mentor.domain.repository.models import RepositoryKnowledge


                rk = RepositoryKnowledge(
                    file_list=repo_knowledge.file_list,
                    symbols=repo_knowledge.symbols,
                    git_metadata=repo_knowledge.git_metadata,
                )
                # save RK as artifact
                self.session_repo.save_artifact(rk)
                rkid = getattr(rk, "id", None)
                if rkid is not None:
                    session.workspace.repository_knowledge_ids.append(rkid)
                    try:
                        self.session_repo.link_artifact_to_session(str(rkid), str(session.id))
                    except Exception:
                        pass
            except Exception:
                pass

            self.session_repo.save_session(session)

        report_lines = [
            f"Repository files: {len(repo_knowledge.file_list)}",
            f"Repository symbols: {sum(len(v) for v in repo_knowledge.symbols.values())}",
            f"Findings: {len(synthesized.get('findings', []))}",
            f"Recommendations: {len(synthesized.get('recommendations', []))}",
            f"Teaching topic: {getattr(teach_out, 'topic', '')}",
        ]

        return "\n".join(report_lines)

    def run_explain(self, context: dict | ExplainRequest, symbol: str | None = None) -> str:
        if isinstance(context, ExplainRequest):
            symbol = context.symbol
            ctx = context.context or {}
        else:
            ctx = context or {}

        prompt = f"Explain the symbol {symbol} in the following context: {ctx}"
        return self.provider.generate(prompt)

    def run_refactor(
        self,
        context: dict | RefactorRequest,
        target: str | None = None,
        session_id: str | None = None,
    ) -> str:
        if isinstance(context, RefactorRequest):
            target = context.target
            ctx = context.context or {}
        else:
            ctx = context or {}

        # Build TaskContext
        if isinstance(ctx, dict) or ctx is None:
            tc = TaskContext(cli_args=(ctx or {}), config_snapshot={}, workspace_snapshot={})
        else:
            tc = ctx

        # Scan repository for context
        repo_path = tc.workspace_snapshot.get("path", ".")
        scanner = RepositoryScanner(repo_path)
        scanner.scan()

        # Use the RefactoringPlanner to produce a PatchProposal model
        planner = RefactoringPlanner(provider=self.provider)
        patch = planner.run(tc, target=target)

        # Persist patch via session repository when available
        if self.session_repo and patch is not None and isinstance(patch, PatchProposal):
            try:
                self.session_repo.save_artifact(patch)
                pid = getattr(patch, "id", None)
                if pid is not None and session_id:
                    # load or create session
                    session = self.session_repo.load_session(session_id)
                    if session is None:
                        from uuid import UUID

                        from mentor.domain.mentor_session.models import MentorSession

                        try:
                            session = MentorSession(id=UUID(session_id))
                        except Exception:
                            session = MentorSession()

                    session.workspace.recommendations.append(pid)
                    try:
                        self.session_repo.link_artifact_to_session(str(pid), str(session.id))
                    except Exception:
                        pass
                    self.session_repo.save_session(session)
            except Exception:
                pass

        # Return a concise human-readable summary
        try:
            return (
                "PatchProposal created: "
                f"id={getattr(patch, 'id', None)} "
                f"description={getattr(patch, 'description', '')[:200]}"
            )
        except Exception:
            return str(patch)

