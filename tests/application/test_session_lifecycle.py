from pathlib import Path

from mentor.application.session_manager import SessionManager
from mentor.infrastructure.sqlite_store import SQLiteSessionRepository


def test_session_create_and_task_association() -> None:
    mgr = SessionManager()
    sid = mgr.create_session()
    assert isinstance(sid, str)

    task = mgr.create_task(sid, {"cmd": "review"})
    resumed = mgr.resume_session(sid)

    assert task.id in resumed.task_ids
    assert task.session_id == resumed.id

    ws = mgr.get_session_workspace(sid)
    assert ws.insights == []
    assert ws.recommendations == []


def test_resumed_session_retains_task_ids_and_workspace() -> None:
    mgr = SessionManager()
    sid = mgr.create_session()

    first_task = mgr.create_task(sid, {"cmd": "review"})
    second_task = mgr.create_task(sid, {"cmd": "explain"})

    resumed = mgr.resume_session(sid)

    assert resumed.task_ids == [first_task.id, second_task.id]
    assert resumed.workspace.insights == []
    assert resumed.workspace.recommendations == []


def test_session_survives_process_restart(tmp_path: Path) -> None:
    """A session created in one SessionManager instance must be resumable from
    a second instance backed by the same database file, simulating a process
    restart between the ingest and review CLI invocations.
    """
    db_file = str(tmp_path / "mentor.db")

    # --- "first process" ---
    first_repo = SQLiteSessionRepository(db_file)
    first_mgr = SessionManager(repository=first_repo)
    sid = first_mgr.create_session()
    first_mgr.create_task(sid, {"cmd": "review"})

    # --- "second process": new manager, same db ---
    second_repo = SQLiteSessionRepository(db_file)
    second_mgr = SessionManager(repository=second_repo)

    session = second_mgr.resume_session(sid)
    assert str(session.id) == sid
    assert len(session.task_ids) == 1
