from __future__ import annotations

import json
import sqlite3

from pydantic import BaseModel, create_model

from mentor.application.repository.artifact_registry import instantiate_from_payload
from mentor.application.repository.session_repository import SessionRepository
from mentor.domain.engineering_task.models import EngineeringTask
from mentor.domain.mentor_session.models import MentorSession


class SQLiteSessionRepository(SessionRepository):
    def __init__(self, db_path: str = "mentor.db") -> None:
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._init_tables()

    def _init_tables(self) -> None:
        cur = self.conn.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                id TEXT PRIMARY KEY,
                payload TEXT NOT NULL
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS artifacts (
                id TEXT PRIMARY KEY,
                type TEXT,
                payload TEXT
            )
            """
        )
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS artifact_sessions (
                artifact_id TEXT,
                session_id TEXT,
                PRIMARY KEY (artifact_id, session_id)
            )
            """
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_artifacts_type ON artifacts(type)")
        idx_sql = (
            "CREATE INDEX IF NOT EXISTS idx_artifact_sessions_session "
            "ON artifact_sessions(session_id)"
        )
        cur.execute(idx_sql)
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS tasks (
                id TEXT PRIMARY KEY,
                session_id TEXT,
                payload TEXT NOT NULL
            )
            """
        )
        cur.execute("CREATE INDEX IF NOT EXISTS idx_tasks_session ON tasks(session_id)")
        self.conn.commit()

    def save_session(self, session: MentorSession) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO sessions (id, payload) VALUES (?, ?)",
            (str(session.id), session.model_dump_json()),
        )
        self.conn.commit()

    def load_session(self, session_id: str) -> MentorSession | None:
        cur = self.conn.cursor()
        cur.execute("SELECT payload FROM sessions WHERE id = ?", (session_id,))
        row = cur.fetchone()
        if not row:
            return None
        payload = row[0]
        try:
            return MentorSession.model_validate_json(payload)
        except Exception:
            return None

    def save_task(self, task: EngineeringTask) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO tasks (id, session_id, payload) VALUES (?, ?, ?)",
            (
                str(task.id),
                str(task.session_id) if task.session_id else None,
                task.model_dump_json(),
            ),
        )
        self.conn.commit()

    def load_task(self, task_id: str) -> EngineeringTask | None:
        cur = self.conn.cursor()
        cur.execute("SELECT payload FROM tasks WHERE id = ?", (task_id,))
        row = cur.fetchone()
        if not row:
            return None
        try:
            return EngineeringTask.model_validate_json(row[0])
        except Exception:
            return None

    def save_artifact(self, artifact: BaseModel) -> None:
        # artifact is expected to be a pydantic BaseModel with `id` and
        # `model_dump_json()` available.
        aid = getattr(artifact, "id", None)
        if aid is None:
            return
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO artifacts (id, type, payload) VALUES (?, ?, ?)",
            (str(aid), artifact.__class__.__name__, artifact.model_dump_json()),
        )
        self.conn.commit()

    def get_artifact(self, artifact_id: str) -> BaseModel | None:
        cur = self.conn.cursor()
        cur.execute("SELECT id, type, payload FROM artifacts WHERE id = ?", (artifact_id,))
        row = cur.fetchone()
        if not row:
            return None
        aid, typ, payload = row
        # Attempt to reconstruct a concrete artifact model using the registry.
        try:
            # payload is JSON text stored earlier; try to instantiate directly
            inst = None
            inst = instantiate_from_payload(typ or "", payload)
            if inst is not None:
                return inst
            payload_obj = json.loads(payload)
        except Exception:
            payload_obj = {"raw": payload}

        # Return a generic wrapper model if we cannot reconstruct original class
        Generic = create_model(
            "GenericArtifact",
            id=(str, ...),
            type=(str, ...),
            payload=(dict, ...),
        )
        return Generic(id=aid, type=typ or "", payload=payload_obj)

    def list_artifacts(
        self,
        type_name: str | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[BaseModel]:
        cur = self.conn.cursor()
        if type_name:
            cur.execute(
                "SELECT id FROM artifacts WHERE type = ? LIMIT ? OFFSET ?",
                (type_name, limit, offset),
            )
        else:
            cur.execute("SELECT id FROM artifacts LIMIT ? OFFSET ?", (limit, offset))
        rows = cur.fetchall()
        results: list[BaseModel] = []
        for r in rows:
            if not r:
                continue
            art = self.get_artifact(r[0])
            if art:
                results.append(art)
        return results

    def link_artifact_to_session(self, artifact_id: str, session_id: str) -> None:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT OR REPLACE INTO artifact_sessions (artifact_id, session_id) VALUES (?, ?)",
            (artifact_id, session_id),
        )
        self.conn.commit()

    def list_artifacts_by_session(self, session_id: str) -> list[BaseModel]:
        cur = self.conn.cursor()
        cur.execute(
            "SELECT artifact_id FROM artifact_sessions WHERE session_id = ?",
            (session_id,),
        )
        rows = cur.fetchall()
        results: list[BaseModel] = []
        for r in rows:
            if not r:
                continue
            art = self.get_artifact(r[0])
            if art:
                results.append(art)
        return results
