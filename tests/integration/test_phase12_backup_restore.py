"""Phase 12 backup and restore verification against a real app database and blobs."""

from __future__ import annotations

import hashlib
import sqlite3
from pathlib import Path

from fastapi.testclient import TestClient
from scripts.backup_restore import (
    BackupError,
    backup_data,
    restore_backup,
    verify_backup,
)

from dynamism.config import Settings
from dynamism.main import create_app
from phase07_helpers import make_project, make_task

BLOB_TEXT = b"synthetic backup payload for Phase 12 restore verification"


def _settings(data_dir: Path, *, db_name: str = "dynamism.db") -> Settings:
    data_dir.mkdir(parents=True, exist_ok=True)
    return Settings(
        environment="test",
        data_dir=data_dir,
        database_url=f"sqlite:///{(data_dir / db_name).as_posix()}",
        log_level="WARNING",
        gateway_url="http://127.0.0.1:9",
        gateway_timeout_seconds=0.2,
        assistant_provider="mock",
    )


def test_backup_verify_and_restore_real_data(tmp_path: Path) -> None:
    data_dir = tmp_path / "source"
    settings = _settings(data_dir)
    app = create_app(settings)
    with TestClient(app) as client:
        project_id = make_project(client, "Backup project")
        task_id = make_task(client, project_id, "Backup task")

    # Store a content-addressed blob the same way the storage service does.
    sha = hashlib.sha256(BLOB_TEXT).hexdigest()
    blob = data_dir / "blobs" / "sha256" / sha[:2] / sha[2:4] / sha
    blob.parent.mkdir(parents=True, exist_ok=True)
    blob.write_bytes(BLOB_TEXT)

    archive = tmp_path / "backup.zip"
    backup = backup_data(data_dir, archive)
    assert backup["verified"] is True
    assert backup["sqlite_integrity"] == "ok"
    assert backup["file_count"] == 1
    assert backup["archive_bytes"] > 0

    checked = verify_backup(archive)
    assert checked["verified"] is True
    assert checked["database_sha256"] == backup["database_sha256"]

    restored = tmp_path / "restored"
    result = restore_backup(archive, restored)
    assert result["verified"] is True
    assert result["sqlite_integrity"] == "ok"
    restored_blob = restored / "blobs" / "sha256" / sha[:2] / sha[2:4] / sha
    assert restored_blob.read_bytes() == BLOB_TEXT
    for folder in ("tmp", "logs", "backups"):
        assert (restored / folder).is_dir()

    connection = sqlite3.connect(str(restored / "dynamism.db"))
    try:
        assert connection.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
        project_row = connection.execute(
            "SELECT id, name FROM project WHERE id = ?", (project_id,)
        ).fetchone()
        task_row = connection.execute(
            "SELECT id, title FROM task WHERE id = ?", (task_id,)
        ).fetchone()
    finally:
        connection.close()
    assert project_row == (project_id, "Backup project")
    assert task_row == (task_id, "Backup task")

    # The restored data directory starts a real app and serves the restored records.
    restored_settings = _settings(restored)
    restored_app = create_app(restored_settings)
    with TestClient(restored_app) as client:
        response = client.get("/api/v1/projects")
        assert response.status_code == 200, response.text
        names = {item["name"] for item in response.json()["items"]}
        assert "Backup project" in names

    # Restore refuses to replace a non-empty target without --force.
    try:
        restore_backup(archive, restored)
    except BackupError as exc:
        assert "not empty" in str(exc)
    else:  # pragma: no cover - assertion guard
        raise AssertionError("restore must refuse a non-empty target without force")


def test_backup_detects_tampered_archive(tmp_path: Path) -> None:
    data_dir = tmp_path / "source"
    settings = _settings(data_dir)
    with TestClient(create_app(settings)):
        pass
    archive = tmp_path / "backup.zip"
    backup_data(data_dir, archive)
    raw = bytearray(archive.read_bytes())
    raw[-10] ^= 0xFF
    tampered = tmp_path / "tampered.zip"
    tampered.write_bytes(raw)
    try:
        verify_backup(tampered)
    except (BackupError, Exception) as exc:  # zip CRC / hash / format failure
        assert exc is not None
    else:  # pragma: no cover - assertion guard
        raise AssertionError("a modified archive must fail verification")
