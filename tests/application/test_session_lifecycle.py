from mentor.application.session_manager import SessionManager


def test_session_create_and_task_association() -> None:
    mgr = SessionManager()
    sid = mgr.create_session()
    assert isinstance(sid, str)

    task = mgr.create_task(sid, {"cmd": "review"})
    assert task.id in mgr.resume_session(sid).task_ids

    ws = mgr.get_session_workspace(sid)
    assert ws.insights == []
    assert ws.recommendations == []
