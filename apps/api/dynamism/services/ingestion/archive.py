"""Bounded, defanged ZIP expansion.

Nothing is written to a path taken from the archive. Each entry is streamed to a
random temp file, size-capped, and only then inspected by the normal upload rules.
"""

from __future__ import annotations

import os
import stat
import tempfile
import zipfile
from dataclasses import dataclass, field
from pathlib import Path

from ...config import Settings
from ...errors import ErrorCode
from .registry import BY_EXTENSION
from .types import ExtractionLimits, IngestionFailure


@dataclass
class ArchiveFile:
    entry_name: str
    temp_path: Path
    size_bytes: int
    format_id: str
    mime_type: str


@dataclass
class ArchiveExpansion:
    files: list[ArchiveFile] = field(default_factory=list)
    skipped: list[dict[str, str]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    total_bytes: int = 0


def _reject(detail: str) -> IngestionFailure:
    return IngestionFailure(ErrorCode.ARCHIVE_SECURITY_REJECTION, detail, security=True)


def _safe_name(raw: str) -> str:
    name = (raw or "").replace("\\", "/").strip()
    if not name:
        raise _reject("The archive contains an empty entry name.")
    if "\x00" in name:
        raise _reject("The archive contains a NUL byte in an entry name.")
    if name.startswith("/") or name.startswith("~"):
        raise _reject(f"The archive contains an absolute path: {name[:120]}")
    if len(name) > 512:
        raise _reject("The archive contains an over-long entry name.")
    parts = name.split("/")
    if any(part in {"..", ""} for part in parts[:-1]):
        raise _reject(f"The archive contains path traversal: {name[:120]}")
    if len(parts) >= 2 and len(parts[0]) == 2 and parts[0][1] == ":":
        raise _reject(f"The archive contains a drive path: {name[:120]}")
    return name


def _is_symlink(info: zipfile.ZipInfo) -> bool:
    mode = (info.external_attr >> 16) & 0xFFFF
    return stat.S_ISLNK(mode)


def inspect_archive(path: Path, *, settings: Settings, limits: ExtractionLimits) -> list[zipfile.ZipInfo]:
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The ZIP archive is invalid.") from exc
    try:
        infos = archive.infolist()
        if len(infos) > settings.max_archive_entries:
            raise _reject(
                f"The archive has {len(infos)} entries; the limit is {settings.max_archive_entries}."
            )
        total_uncompressed = 0
        for info in infos:
            limits.check_time()
            name = _safe_name(info.filename)
            if _is_symlink(info):
                raise _reject(f"The archive contains a symbolic link: {name[:120]}")
            if info.flag_bits & 0x1:
                raise _reject("The archive contains an encrypted entry. Encrypted archives are not accepted.")
            if info.is_dir():
                continue
            total_uncompressed += max(info.file_size, 0)
            if total_uncompressed > settings.max_archive_uncompressed_bytes:
                raise _reject(
                    "The archive expands beyond the configured uncompressed size limit."
                )
            if (
                info.file_size > 1024 * 1024
                and info.compress_size > 0
                and info.file_size / info.compress_size > 200
            ):
                raise _reject(f"The archive entry {name[:120]} has a suspicious compression ratio.")
            if info.file_size > 0 and info.compress_size == 0:
                raise _reject(f"The archive entry {name[:120]} declares data with no compressed size.")
        return infos
    finally:
        archive.close()


def expand_archive(
    path: Path,
    *,
    settings: Settings,
    limits: ExtractionLimits,
    workdir: Path,
    depth: int,
) -> ArchiveExpansion:
    infos = inspect_archive(path, settings=settings, limits=limits)
    expansion = ArchiveExpansion()
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        archive = zipfile.ZipFile(path)
    except (zipfile.BadZipFile, OSError) as exc:
        raise IngestionFailure(ErrorCode.FILE_PARSE_FAILED, "The ZIP archive is invalid.") from exc
    try:
        for info in infos:
            limits.check_time()
            if info.is_dir():
                continue
            name = _safe_name(info.filename)
            suffix = Path(name).suffix.lower()
            spec = BY_EXTENSION.get(suffix)
            if spec is None or spec.support == "unsupported":
                expansion.skipped.append({"name": name[:300], "reason": "Unsupported entry type."})
                continue
            if name.lower().endswith(".zip") and depth >= settings.max_archive_depth:
                expansion.skipped.append({"name": name[:300], "reason": "Archive nesting limit reached."})
                continue
            if info.file_size > settings.max_file_bytes:
                expansion.skipped.append({"name": name[:300], "reason": "Entry exceeds the file size limit."})
                continue
            fd, temp_name = tempfile.mkstemp(dir=workdir, prefix="zip_", suffix=suffix)
            written = 0
            try:
                with os.fdopen(fd, "wb") as target, archive.open(info, "r") as source:
                    while True:
                        chunk = source.read(256 * 1024)
                        if not chunk:
                            break
                        written += len(chunk)
                        if written > info.file_size + 1024:
                            raise _reject(f"The entry {name[:120]} is larger than its header declares.")
                        if written > settings.max_file_bytes:
                            raise _reject(f"The entry {name[:120]} exceeds the file size limit.")
                        if expansion.total_bytes + written > settings.max_archive_uncompressed_bytes:
                            raise _reject("The archive expands beyond the configured size limit.")
                        target.write(chunk)
            except Exception:
                Path(temp_name).unlink(missing_ok=True)
                raise
            expansion.total_bytes += written
            expansion.files.append(
                ArchiveFile(
                    entry_name=name,
                    temp_path=Path(temp_name),
                    size_bytes=written,
                    format_id=spec.id,
                    mime_type=spec.primary_mime,
                )
            )
        if expansion.skipped:
            expansion.warnings.append(
                f"{len(expansion.skipped)} archive entr{'y' if len(expansion.skipped) == 1 else 'ies'} "
                "were not ingested because they are unsupported or exceed a limit."
            )
        return expansion
    finally:
        archive.close()


def cleanup_expansion(expansion: ArchiveExpansion) -> None:
    for item in expansion.files:
        item.temp_path.unlink(missing_ok=True)
