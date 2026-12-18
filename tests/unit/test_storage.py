from __future__ import annotations

import io
from pathlib import Path

import pytest


@pytest.fixture()
def store(tmp_path: Path):
    from dynamism.services.storage.service import LocalFileStore

    return LocalFileStore(
        tmp_path / "blobs",
        tmp_path / "tmp",
        max_file_bytes=1024 * 1024,
        workspace_hard_limit_bytes=10 * 1024 * 1024,
    )


@pytest.mark.parametrize(
    "raw, expected",
    [
        ("../../etc/passwd", "passwd"),
        ("..\\..\\windows\\system32\\evil.txt", "evil.txt"),
        ("CON.txt", "_CON.txt"),
        ("my report (final).PDF", "my report _final.pdf"),
        ("", "file"),
        ("a" * 400 + ".txt", "a" * 180 + ".txt"),
    ],
)
def test_sanitize_filename(raw: str, expected: str) -> None:
    from dynamism.services.storage.service import sanitize_filename

    assert sanitize_filename(raw) == expected


def test_store_rejects_content_extension_mismatch(store) -> None:
    from dynamism.errors import DynamismError

    with pytest.raises(DynamismError) as exc:
        store.store_upload(io.BytesIO(b"%PDF-1.7 fake"), filename="notes.txt", declared_mime="text/plain")
    assert exc.value.code.value == "INVALID_FILE_SIGNATURE"


def test_store_rejects_disallowed_extension(store) -> None:
    from dynamism.errors import DynamismError

    with pytest.raises(DynamismError) as exc:
        store.store_upload(io.BytesIO(b"hello"), filename="run.exe", declared_mime="application/octet-stream")
    assert exc.value.code.value == "UNSUPPORTED_FILE_TYPE"


def test_store_hashes_and_dedupes(store) -> None:
    from dynamism.services.storage.service import LocalFileStore

    content = b"# Title\n\nPlain markdown evidence.\n"
    first = store.store_upload(io.BytesIO(content), filename="a.md", declared_mime="text/markdown")
    second = store.store_upload(io.BytesIO(content), filename="b.md", declared_mime="text/markdown")
    assert first.sha256 == second.sha256
    path = store.blob_path(first.sha256)
    assert path.exists()
    assert path.read_bytes() == content
    blobs = list((store.root / "sha256").rglob(first.sha256))
    assert len(blobs) == 1, "content addressing must dedupe identical bytes"
    assert store.open_blob(first.sha256).read() == content
    assert isinstance(store, LocalFileStore)


def test_blob_path_rejects_traversal(store) -> None:
    from dynamism.errors import DynamismError

    with pytest.raises(DynamismError):
        store.blob_path("../../dynamism.db")


def test_project_dir_rejects_bad_id(store) -> None:
    from dynamism.errors import DynamismError

    with pytest.raises(DynamismError):
        store.project_dir("../..")


def test_size_limit_enforced(store) -> None:
    from dynamism.errors import DynamismError

    big = io.BytesIO(b"x" * (2 * 1024 * 1024))
    with pytest.raises(DynamismError) as exc:
        store.store_upload(big, filename="big.txt", declared_mime="text/plain")
    assert exc.value.code.value == "FILE_TOO_LARGE"
