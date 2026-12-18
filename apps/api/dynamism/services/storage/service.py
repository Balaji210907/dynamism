"""Controlled local file storage.

Design (STORAGE_AND_DATA_LIFECYCLE.md §4):
* Original blobs are content-addressed: ``blobs/sha256/<aa>/<bb>/<sha256>``.
* Uploads stream to ``tmp/``, are hashed while writing, then moved atomically.
* User file names are labels, never paths.
* Every path is resolved and checked against the storage root before use.
* Derived previews live under ``blobs/derived`` and can be removed with the source.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import tempfile
import unicodedata
from dataclasses import dataclass, field
from pathlib import Path
from typing import BinaryIO

from ...errors import DynamismError, ErrorCode
from ..ingestion.registry import BY_EXTENSION, Detection, detect_format

MAX_FILENAME_LENGTH = 180
_WINDOWS_RESERVED = {
    "con",
    "prn",
    "aux",
    "nul",
    *(f"com{i}" for i in range(1, 10)),
    *(f"lpt{i}" for i in range(1, 10)),
}
_SAFE_CHARS = re.compile(r"[^A-Za-z0-9._ -]+")


@dataclass(frozen=True)
class StoredFile:
    sha256: str
    size_bytes: int
    mime_type: str
    safe_filename: str
    relative_path: str
    format_id: str = ""
    format_label: str = ""
    category: str = ""
    support: str = ""
    warnings: tuple[str, ...] = field(default_factory=tuple)


def sanitize_filename(raw: str) -> str:
    """Return a file-name label that cannot escape a directory or break Windows."""
    name = unicodedata.normalize("NFKC", raw or "").strip()
    name = name.replace("\\", "/").split("/")[-1]
    name = name.replace("\x00", "")
    name = re.sub(r"[\r\n\t]", " ", name)
    stem, dot, suffix = name.rpartition(".")
    if not dot:
        stem, suffix = name, ""
    stem = _SAFE_CHARS.sub("_", stem).strip(" ._") or "file"
    suffix = _SAFE_CHARS.sub("", suffix).lower()[:12]
    if stem.lower() in _WINDOWS_RESERVED:
        stem = f"_{stem}"
    result = f"{stem[:MAX_FILENAME_LENGTH]}.{suffix}" if suffix else stem[:MAX_FILENAME_LENGTH]
    return result


class LocalFileStore:
    def __init__(
        self,
        root: Path,
        staging_root: Path,
        *,
        max_file_bytes: int,
        workspace_hard_limit_bytes: int,
    ) -> None:
        self.root = root.resolve()
        self.staging_root = staging_root.resolve()
        self.max_file_bytes = max_file_bytes
        self.workspace_hard_limit_bytes = workspace_hard_limit_bytes
        self.root.mkdir(parents=True, exist_ok=True)
        self.staging_root.mkdir(parents=True, exist_ok=True)

    # -- paths ---------------------------------------------------------
    def _contained(self, base: Path, candidate: Path) -> Path:
        resolved = candidate.resolve()
        try:
            resolved.relative_to(base)
        except ValueError as exc:
            raise DynamismError(
                ErrorCode.PATH_TRAVERSAL_BLOCKED,
                400,
                "Path rejected",
                "The requested path is outside the storage root.",
            ) from exc
        return resolved

    def blob_path(self, sha256: str) -> Path:
        if not re.fullmatch(r"[0-9a-f]{64}", sha256 or ""):
            raise DynamismError(
                ErrorCode.PATH_TRAVERSAL_BLOCKED, 400, "Path rejected", "Invalid content hash."
            )
        return self._contained(self.root, self.root / "sha256" / sha256[:2] / sha256[2:4] / sha256)

    def derived_path(self, relative_path: str) -> Path:
        candidate = self.root / relative_path
        return self._contained(self.root, candidate)

    def project_dir(self, project_id: str) -> Path:
        if not re.fullmatch(r"prj_[0-9A-Z]{26}", project_id or ""):
            raise DynamismError(ErrorCode.PATH_TRAVERSAL_BLOCKED, 400, "Path rejected", "Invalid project id.")
        path = self._contained(self.staging_root, self.staging_root / "projects" / project_id)
        path.mkdir(parents=True, exist_ok=True)
        return path

    # -- usage ---------------------------------------------------------
    def usage_bytes(self) -> int:
        # os.scandir avoids constructing a Path for every file. Measured in Phase 12
        # with 300 stored blobs: the upload path spends ~10 ms less here per request.
        total = 0
        stack = [str(self.root)]
        while stack:
            directory = stack.pop()
            try:
                with os.scandir(directory) as entries:
                    for entry in entries:
                        try:
                            if entry.is_dir(follow_symlinks=False):
                                stack.append(entry.path)
                            elif entry.is_file(follow_symlinks=False):
                                total += entry.stat(follow_symlinks=False).st_size
                        except OSError:
                            continue
            except OSError:
                continue
        return total

    def ensure_capacity(self, incoming_bytes: int) -> None:
        if incoming_bytes > self.max_file_bytes:
            raise DynamismError(
                ErrorCode.FILE_TOO_LARGE,
                413,
                "File too large",
                f"The file exceeds the {self.max_file_bytes // (1024 * 1024)} MB limit.",
            )
        if self.usage_bytes() + incoming_bytes > self.workspace_hard_limit_bytes:
            raise DynamismError(
                ErrorCode.STORAGE_LIMIT_REACHED,
                507,
                "Storage limit reached",
                "The workspace storage limit is reached. Delete files or raise the limit.",
            )

    # -- write / read --------------------------------------------------
    def stage_stream(self, stream: BinaryIO, *, max_bytes: int | None = None) -> tuple[Path, str, int, bytes]:
        """Stream to a private temp file, hash it, and return (path, sha256, size, head)."""
        limit = max_bytes if max_bytes is not None else self.max_file_bytes
        self.staging_root.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=self.staging_root, prefix="up_", suffix=".part")
        digest = hashlib.sha256()
        size = 0
        head = b""
        try:
            with os.fdopen(fd, "wb") as handle:
                while True:
                    chunk = stream.read(1024 * 1024)
                    if not chunk:
                        break
                    size += len(chunk)
                    if size > limit:
                        raise DynamismError(
                            ErrorCode.FILE_TOO_LARGE,
                            413,
                            "File too large",
                            f"The file exceeds the {limit // (1024 * 1024)} MB limit.",
                        )
                    if len(head) < 512:
                        head += chunk[: 512 - len(head)]
                    digest.update(chunk)
                    handle.write(chunk)
                handle.flush()
                os.fsync(handle.fileno())
        except Exception:
            Path(tmp_name).unlink(missing_ok=True)
            raise
        return Path(tmp_name), digest.hexdigest(), size, head

    def commit_blob(self, tmp_path: Path, sha256: str) -> str:
        final = self.blob_path(sha256)
        final.parent.mkdir(parents=True, exist_ok=True)
        if final.exists():
            tmp_path.unlink(missing_ok=True)
        else:
            os.replace(tmp_path, final)
        return f"sha256/{sha256[:2]}/{sha256[2:4]}/{sha256}"

    def store_upload(
        self,
        stream: BinaryIO,
        *,
        filename: str,
        declared_mime: str | None,
    ) -> StoredFile:
        safe_name = sanitize_filename(filename)
        suffix = Path(safe_name).suffix.lower()
        spec = BY_EXTENSION.get(suffix)
        if spec is None:
            raise DynamismError(
                ErrorCode.UNSUPPORTED_FILE_TYPE,
                415,
                "File type rejected",
                f"Extension {suffix or '(none)'} is not supported. See the format registry.",
            )
        if spec.support == "unsupported":
            raise DynamismError(
                ErrorCode.UNSUPPORTED_FILE_TYPE,
                415,
                "Format not supported",
                " ".join(spec.limitations) or "This format has no reliable parser in Phase 03.",
            )
        tmp_path, sha256, size, _head = self.stage_stream(stream)
        try:
            detection: Detection = detect_format(tmp_path, filename=safe_name, declared_mime=declared_mime)
            self.ensure_capacity(size)
            relative = self.commit_blob(tmp_path, sha256)
        finally:
            tmp_path.unlink(missing_ok=True)
        return StoredFile(
            sha256=sha256,
            size_bytes=size,
            mime_type=detection.mime_type,
            safe_filename=safe_name,
            relative_path=relative,
            format_id=detection.format.id,
            format_label=detection.format.label,
            category=detection.format.category,
            support=detection.format.support,
            warnings=detection.warnings,
        )

    def store_bytes(self, data: bytes, *, filename: str, declared_mime: str | None = None) -> StoredFile:
        import io

        return self.store_upload(io.BytesIO(data), filename=filename, declared_mime=declared_mime)

    def store_artifact(self, data: bytes, *, suffix: str) -> tuple[str, str]:
        """Store a derived preview. Returns (sha256, relative_path)."""
        suffix = re.sub(r"[^a-z0-9.]", "", (suffix or ".bin").lower())[-8:]
        digest = hashlib.sha256(data).hexdigest()
        relative = f"derived/{digest}{suffix}"
        target = self.derived_path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            fd, temp_name = tempfile.mkstemp(dir=self.staging_root, prefix="der_", suffix=".part")
            try:
                with os.fdopen(fd, "wb") as handle:
                    handle.write(data)
                os.replace(temp_name, target)
            except Exception:
                Path(temp_name).unlink(missing_ok=True)
                raise
        return digest, relative

    def open_blob(self, sha256: str) -> BinaryIO:
        path = self.blob_path(sha256)
        if not path.exists():
            raise DynamismError(ErrorCode.NOT_FOUND, 404, "File not found", "The stored file is missing.")
        return path.open("rb")

    def has_blob(self, sha256: str) -> bool:
        return self.blob_path(sha256).exists()

    def delete_blob(self, sha256: str) -> bool:
        path = self.blob_path(sha256)
        if path.exists():
            path.unlink()
            return True
        return False

    def delete_artifact(self, relative_path: str | None) -> bool:
        if not relative_path or not relative_path.startswith("derived/"):
            return False
        path = self.derived_path(relative_path)
        if path.exists():
            path.unlink()
            return True
        return False

    def sweep_staging(self) -> int:
        """Delete stale temp files older than one hour. Called at startup."""
        removed = 0
        if not self.staging_root.exists():
            return removed
        import time

        cutoff = time.time() - 3600
        for path in self.staging_root.rglob("*.part"):
            try:
                if path.stat().st_mtime < cutoff:
                    path.unlink()
                    removed += 1
            except OSError:
                continue
        return removed


def clear_directory(path: Path) -> None:
    """Test helper: remove a directory tree if it exists."""
    if path.exists():
        shutil.rmtree(path)
