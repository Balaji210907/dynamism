# Ingestion Storage and Retention

## Original material

Originals are content-addressed at `blobs/sha256/<aa>/<bb>/<sha256>`. Identical bytes
are stored once, but every source keeps its own identity and filename. Uploads stream to
the staging directory, are hashed while written, inspected, then moved atomically.

The store enforces path containment, a per-file limit and a workspace hard limit. It
never uses a user filename as a path.

## Derived material

Thumbnails and other previews live under `blobs/derived/`. Extraction results live in
`ExtractedContent` and `ExtractedSegment`; large binaries are not put in SQLite.

## Temporary material

- Upload `.part` files are removed on failure and swept after one hour at startup.
- Archive expansion uses a private directory per source and is removed in `finally`.
- URL bodies are held in memory only for one bounded response and then stored.

## Deletion

`DELETE /sources/{id}`:

1. Cancels active jobs for the source.
2. Deletes the source and its descendants (archive children).
3. Deletes extracted content and segments by cascade.
4. Deletes derived artifacts.
5. Deletes the task input.
6. Deletes a blob only when no remaining source or input references its hash.
7. Writes an audit record with the affected source IDs and blob count.

Original content is not overwritten during processing. Re-extraction replaces only the
derived content, never the original.

## Retention

Phase 03 has no automatic expiry. Data stays until the user deletes the source or
project, or until the workspace limit is reached. Phase 10/11 own broader retention and
release policy. Encrypted or DRM-protected content is rejected, not retained.

## Access

Source endpoints enforce the existing project policy (`TASK_READ`, `FILE_READ`,
`TASK_START`, `TASK_CANCEL`, `TASK_WRITE`). Absolute storage paths are not returned.
Deletion requires a project write permission.
