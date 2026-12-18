#!/usr/bin/env python3
"""DYNAMISM Phase 12 backup, verification and restore utility.

The backup is one ZIP archive that contains a consistent SQLite snapshot made with
the SQLite online backup API plus the content-addressed blob store. It includes a
``manifest.json`` with SHA-256 hashes and sizes for every stored file. The SQLite
snapshot includes committed WAL content, so the app does not need to be stopped.

Backup:
    python scripts/backup_restore.py backup --data-dir <data> --output <file.zip>
Verify:
    python scripts/backup_restore.py verify --backup <file.zip>
Restore:
    python scripts/backup_restore.py restore --backup <file.zip> --target <data-dir>

The script uses only the Python standard library.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import sqlite3
import sys
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

FORMAT = "dynamism-backup/1"
MANIFEST_NAME = "manifest.json"
DB_NAME = "dynamism.db"


class BackupError(RuntimeError):
    """A backup or restore operation failed validation."""


def _utc_now() -> str:
    return datetime.now(UTC).isoformat().replace("+00:00", "Z")


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sqlite_integrity(path: Path) -> str:
    try:
        connection = sqlite3.connect(f"file:{path.as_posix()}?mode=ro", uri=True)
        try:
            row = connection.execute("PRAGMA integrity_check").fetchone()
        finally:
            connection.close()
    except sqlite3.Error as exc:
        raise BackupError(f"SQLite integrity check failed: {exc}") from exc
    result = str(row[0]) if row else "unknown"
    if result.lower() != "ok":
        raise BackupError(f"SQLite integrity check returned {result!r}.")
    return result


def _snapshot_database(source: Path, destination: Path) -> None:
    if not source.is_file():
        raise BackupError(f"Database not found: {source}")
    destination.parent.mkdir(parents=True, exist_ok=True)
    # The backup API takes a transactionally consistent snapshot, including WAL pages.
    try:
        source_connection = sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True)
        destination_connection = sqlite3.connect(str(destination))
        try:
            source_connection.backup(destination_connection)
        finally:
            destination_connection.close()
            source_connection.close()
    except sqlite3.Error as exc:
        raise BackupError(f"Cannot snapshot the SQLite database: {exc}") from exc
    _sqlite_integrity(destination)


def _safe_member(name: str) -> bool:
    if not name or name.startswith("/") or name.startswith("\\") or ":" in name:
        return False
    parts = Path(name).parts
    return all(part not in ("..", "") for part in parts)


def backup_data(
    data_dir: Path,
    output: Path,
    *,
    database_name: str = DB_NAME,
    include_derived: bool = True,
) -> dict[str, Any]:
    """Write a verified backup archive and return a summary."""
    data_dir = Path(data_dir).resolve()
    output = Path(output).resolve()
    source_db = data_dir / database_name
    if not source_db.is_file():
        raise BackupError(f"Database not found: {source_db}")
    output.parent.mkdir(parents=True, exist_ok=True)

    files: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="dynamism-backup-") as temp_name:
        temp = Path(temp_name)
        snapshot = temp / DB_NAME
        _snapshot_database(source_db, snapshot)
        database_entry = {
            "path": DB_NAME,
            "sha256": _sha256_file(snapshot),
            "size_bytes": snapshot.stat().st_size,
        }

        blob_root = data_dir / "blobs"
        blob_entries: list[tuple[str, Path]] = []
        if blob_root.is_dir():
            for path in sorted(blob_root.rglob("*")):
                if not path.is_file():
                    continue
                relative = path.relative_to(data_dir).as_posix()
                if not include_derived and relative.startswith("blobs/derived/"):
                    continue
                blob_entries.append((relative, path))

        manifest: dict[str, Any] = {
            "format": FORMAT,
            "created_at": _utc_now(),
            "database": database_entry,
            "files": files,
            "file_count": len(blob_entries),
        }
        for relative, path in blob_entries:
            files.append(
                {
                    "path": relative,
                    "sha256": _sha256_file(path),
                    "size_bytes": path.stat().st_size,
                }
            )
        manifest["blob_bytes"] = sum(item["size_bytes"] for item in files)

        temporary_archive = output.with_suffix(output.suffix + ".part")
        try:
            with zipfile.ZipFile(temporary_archive, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr(MANIFEST_NAME, json.dumps(manifest, indent=2, sort_keys=True))
                archive.write(snapshot, DB_NAME)
                for relative, path in blob_entries:
                    archive.write(path, relative)
            os.replace(temporary_archive, output)
        finally:
            temporary_archive.unlink(missing_ok=True)

    summary = verify_backup(output)
    summary["output"] = str(output)
    return summary


def _read_manifest(archive: zipfile.ZipFile) -> dict[str, Any]:
    try:
        raw = archive.read(MANIFEST_NAME)
    except KeyError as exc:
        raise BackupError("The archive has no manifest.json.") from exc
    try:
        manifest = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise BackupError("The archive manifest is not valid JSON.") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        raise BackupError("Unsupported backup format.")
    if not isinstance(manifest.get("database"), dict) or not isinstance(manifest.get("files"), list):
        raise BackupError("The archive manifest is incomplete.")
    return manifest


def _verify_archive(archive: zipfile.ZipFile) -> tuple[dict[str, Any], dict[str, bytes]]:
    manifest = _read_manifest(archive)
    entries = [manifest["database"], *manifest["files"]]
    names = set(archive.namelist())
    contents: dict[str, bytes] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            raise BackupError("Invalid manifest entry.")
        name = str(entry.get("path") or "")
        if not _safe_member(name) or name == MANIFEST_NAME:
            raise BackupError(f"Unsafe archive path: {name!r}")
        if name not in names:
            raise BackupError(f"Archive is missing {name}.")
        data = archive.read(name)
        if len(data) != int(entry.get("size_bytes", -1)):
            raise BackupError(f"Size mismatch for {name}.")
        if hashlib.sha256(data).hexdigest() != entry.get("sha256"):
            raise BackupError(f"SHA-256 mismatch for {name}.")
        contents[name] = data
    if DB_NAME not in contents:
        raise BackupError("The archive does not contain the SQLite database.")
    with tempfile.TemporaryDirectory(prefix="dynamism-verify-") as temp_name:
        check_path = Path(temp_name) / DB_NAME
        check_path.write_bytes(contents[DB_NAME])
        integrity = _sqlite_integrity(check_path)
    return manifest, {**contents, "_integrity": integrity}


def verify_backup(archive_path: Path) -> dict[str, Any]:
    """Verify archive structure, every file hash and the SQLite integrity."""
    archive_path = Path(archive_path).resolve()
    if not archive_path.is_file():
        raise BackupError(f"Backup archive not found: {archive_path}")
    try:
        with zipfile.ZipFile(archive_path) as archive:
            manifest, verified = _verify_archive(archive)
    except zipfile.BadZipFile as exc:
        raise BackupError("The backup file is not a valid ZIP archive.") from exc
    return {
        "archive": str(archive_path),
        "format": manifest["format"],
        "created_at": manifest.get("created_at"),
        "database_sha256": manifest["database"].get("sha256"),
        "database_size_bytes": manifest["database"].get("size_bytes"),
        "file_count": len(manifest["files"]),
        "blob_bytes": manifest.get("blob_bytes", 0),
        "sqlite_integrity": verified["_integrity"],
        "verified": True,
        "archive_bytes": archive_path.stat().st_size,
    }


def restore_backup(archive_path: Path, target_data_dir: Path, *, force: bool = False) -> dict[str, Any]:
    """Restore a verified backup into a new data directory.

    The target must not exist or must be empty unless ``force`` is true. Extraction
    happens in a sibling temporary directory and is moved into place only after all
    hashes and the SQLite integrity check pass.
    """
    archive_path = Path(archive_path).resolve()
    target = Path(target_data_dir).resolve()
    if not archive_path.is_file():
        raise BackupError(f"Backup archive not found: {archive_path}")
    if target.exists() and any(target.iterdir()) and not force:
        raise BackupError(
            f"Target directory is not empty: {target}. Use --force only after stopping the app and keeping a copy."
        )

    parent = target.parent
    parent.mkdir(parents=True, exist_ok=True)
    staging = parent / f".{target.name}.restore-{os.getpid()}"
    if staging.exists():
        shutil.rmtree(staging)
    try:
        with zipfile.ZipFile(archive_path) as archive:
            manifest, verified = _verify_archive(archive)
            staging.mkdir(parents=True)
            for name, data in verified.items():
                if name == "_integrity":
                    continue
                destination = staging / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
        _sqlite_integrity(staging / DB_NAME)
        for folder in ("tmp", "logs", "backups"):
            (staging / folder).mkdir(parents=True, exist_ok=True)
        if target.exists():
            shutil.rmtree(target)
        staging.rename(target)
    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise
    return {
        "restored_to": str(target),
        "format": manifest["format"],
        "created_at": manifest.get("created_at"),
        "database_size_bytes": manifest["database"].get("size_bytes"),
        "file_count": len(manifest["files"]),
        "blob_bytes": manifest.get("blob_bytes", 0),
        "sqlite_integrity": "ok",
        "verified": True,
    }


def _default_data_dir() -> Path:
    override = os.environ.get("DYNAMISM_DATA_DIR")
    if override:
        return Path(override).expanduser().resolve()
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / "AppData" / "Local")
        return Path(base) / "Dynamism"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "Dynamism"
    return Path.home() / ".local" / "share" / "dynamism"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="DYNAMISM local backup and restore utility")
    sub = parser.add_subparsers(dest="command", required=True)

    backup_parser = sub.add_parser("backup", help="Create a verified backup archive")
    backup_parser.add_argument("--data-dir", type=Path, default=None)
    backup_parser.add_argument("--output", type=Path, default=None)

    verify_parser = sub.add_parser("verify", help="Verify hashes and SQLite integrity of a backup")
    verify_parser.add_argument("--backup", type=Path, required=True)

    restore_parser = sub.add_parser("restore", help="Restore a backup archive to a data directory")
    restore_parser.add_argument("--backup", type=Path, required=True)
    restore_parser.add_argument("--target", type=Path, default=None)
    restore_parser.add_argument("--force", action="store_true", help="Replace a non-empty target directory")

    args = parser.parse_args(argv)
    try:
        if args.command == "backup":
            data_dir = (args.data_dir or _default_data_dir()).resolve()
            stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%SZ")
            output = args.output or (data_dir / "backups" / f"dynamism-backup-{stamp}.zip")
            result = backup_data(data_dir, output)
        elif args.command == "verify":
            result = verify_backup(args.backup)
        else:
            target = (args.target or _default_data_dir()).resolve()
            result = restore_backup(args.backup, target, force=args.force)
    except (BackupError, OSError) as exc:
        print(json.dumps({"ok": False, "error": str(exc)}), file=sys.stderr)
        return 1
    print(json.dumps({"ok": True, **result}, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
