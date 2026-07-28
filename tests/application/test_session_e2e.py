"""End-to-end session scenario test: full workflow integration."""

from pathlib import Path

import pytest
from git import Repo
from mentor.application.orchestrator.orchestrator import Orchestrator
from mentor.application.session_manager import SessionManager
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


def setup_test_repo(tmp_path: Path) -> Path:
    """Create a minimal git repository for testing."""
    repo_dir = tmp_path / "test_repo"
    repo_dir.mkdir()

    # Create a simple Python file
    src_dir = repo_dir / "src"
    src_dir.mkdir()
    module = src_dir / "calculator.py"
    module.write_text(
        """
def add(a, b):
    '''Add two numbers.'''
    return a + b

def multiply(a, b):
    '''Multiply two numbers.'''
    return a * b

class Calculator:
    '''Simple calculator class.'''
    def __init__(self):
        self.result = 0
    
    def reset(self):
        self.result = 0
""",
        encoding="utf8",
    )

    # Initialize git repo
    git_repo = Repo.init(repo_dir)
    git_repo.index.add([str(module.relative_to(repo_dir))])
    git_repo.index.commit("Initial commit")

    return repo_dir


@pytest.mark.asyncio
async def test_end_to_end_session_workflow(tmp_path: Path) -> None:
    """End-to-end test: create session, run review, run explain, verify accumulation."""
    # Setup
    repo_dir = setup_test_repo(tmp_path)
    db_path = tmp_path / "mentor.db"

    # 1. Create SessionManager with persistent repository
    repo = SQLiteSessionRepository(str(db_path))
    manager = SessionManager(repository=repo)

    # 2. Create a session (persists to DB)
    session_id = manager.create_session()
    assert session_id is not None

    # Verify session is in database
    loaded_session = repo.load_session(session_id)
    assert loaded_session is not None
    assert str(loaded_session.id) == session_id

    # 3. Create Orchestrator with session repository for persistence
    orch = Orchestrator(session_repo=repo)

    # 4. Run review workflow with session persistence
    review_report = await orch.run_review(context={"repo": str(repo_dir)}, session_id=session_id)
    assert "Repository files" in review_report
    assert "Recommendations" in review_report

    # Verify session was updated with review artifacts
    updated_session = repo.load_session(session_id)
    assert len(updated_session.workspace.insights) > 0
    assert len(updated_session.workspace.recommendations) > 0

    # Verify task was created and attached to session
    initial_task_count = len(updated_session.task_ids)
    assert initial_task_count >= 1

    # 5. Run explain workflow (should accumulate, not replace)
    explain_report = await orch.run_explain(
        context={"repo": str(repo_dir)}, symbol="Calculator", session_id=session_id
    )
    assert len(explain_report) > 0

    # Verify session has more artifacts after explain
    final_session = repo.load_session(session_id)
    assert len(final_session.workspace.insights) >= 1
    final_task_count = len(final_session.task_ids)
    assert final_task_count > initial_task_count  # New task created

    # 6. Simulate cross-process resumption: load session from same DB in new SessionManager
    manager2 = SessionManager(repository=repo)
    resumed_session = manager2.resume_session(session_id)

    # Verify all artifacts survived round-trip
    assert len(resumed_session.workspace.insights) == len(final_session.workspace.insights)
    assert len(resumed_session.workspace.recommendations) == len(
        final_session.workspace.recommendations
    )
    assert len(resumed_session.task_ids) == len(final_session.task_ids)

    # 7. Create another task in resumed session
    new_task = manager2.create_task(session_id, {"workflow": "explain", "symbol": "add"})
    assert new_task.id is not None

    # Verify new task is in the session
    final_resumed_session = manager2.resume_session(session_id)
    assert len(final_resumed_session.task_ids) == final_task_count + 1

    print(f"✅ Session {session_id} successfully completed full workflow")
    print(f"   - Review artifacts: {len(final_session.workspace.insights)}")
    print(f"   - Recommendations: {len(final_session.workspace.recommendations)}")
    print(f"   - Tasks created: {len(final_session.task_ids)}")
