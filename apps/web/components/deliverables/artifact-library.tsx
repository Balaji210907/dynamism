"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ApiError, API_BASE, api } from "@/lib/api";
import type { ArtifactEntry } from "@/lib/deliverable-types";
import { formatBytes, formatDateTime } from "@/lib/format";
import type { ReviewQueueItem } from "@/lib/review-types";
import { reviewStatusLabel } from "@/lib/review-types";
import type { Project } from "@/lib/types";

import { EmptyState } from "@/components/empty-state";

type SortKey = "newest" | "oldest" | "name" | "format" | "status";
type GroupKey = "none" | "project" | "format";

export function ArtifactLibrary() {
  const [items, setItems] = useState<ArtifactEntry[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [reviews, setReviews] = useState<Record<string, ReviewQueueItem>>({});
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [preview, setPreview] = useState<{ artifact: ArtifactEntry; text: string; available: boolean } | null>(null);

  const [search, setSearch] = useState("");
  const [format, setFormat] = useState("");
  const [security, setSecurity] = useState("");
  const [reviewStatus, setReviewStatus] = useState("");
  const [projectId, setProjectId] = useState("");
  const [sort, setSort] = useState<SortKey>("newest");
  const [group, setGroup] = useState<GroupKey>("none");

  useEffect(() => {
    let mounted = true;
    Promise.all([
      api.listArtifacts({ limit: 200 }),
      api.listProjects(),
      api.reviewQueue({ limit: 200 }).catch(() => ({ items: [] as ReviewQueueItem[], count: 0 })),
    ])
      .then(([artifactResult, projectResult, reviewResult]) => {
        if (!mounted) return;
        setItems(artifactResult.items);
        setProjects(projectResult.items);
        const map: Record<string, ReviewQueueItem> = {};
        reviewResult.items.forEach((item) => {
          map[item.version_id] = item;
        });
        setReviews(map);
        setError(null);
      })
      .catch((cause) => {
        if (mounted) setError(cause instanceof ApiError ? cause.message : "Cannot load generated files.");
      })
      .finally(() => {
        if (mounted) setLoading(false);
      });
    return () => {
      mounted = false;
    };
  }, []);

  const projectNames = useMemo(() => {
    const map: Record<string, string> = {};
    projects.forEach((project) => {
      map[project.id] = project.name;
    });
    return map;
  }, [projects]);

  const formats = useMemo(() => Array.from(new Set(items.map((item) => item.format))).sort(), [items]);

  const filtered = useMemo(() => {
    const needle = search.trim().toLowerCase();
    const result = items.filter((item) => {
      if (needle && !item.filename.toLowerCase().includes(needle) && !item.deliverable_id.toLowerCase().includes(needle)) {
        return false;
      }
      if (format && item.format !== format) return false;
      if (security && (item.security_status || "PENDING") !== security) return false;
      if (projectId && item.project_id !== projectId) return false;
      if (reviewStatus) {
        const entry = item.content_version_id ? reviews[item.content_version_id] : undefined;
        if (!entry || entry.status !== reviewStatus) return false;
      }
      return true;
    });
    const sorted = [...result];
    sorted.sort((a, b) => {
      if (sort === "oldest") return a.created_at.localeCompare(b.created_at);
      if (sort === "name") return a.filename.localeCompare(b.filename);
      if (sort === "format") return a.format.localeCompare(b.format) || a.filename.localeCompare(b.filename);
      if (sort === "status") return (a.security_status || "").localeCompare(b.security_status || "");
      return b.created_at.localeCompare(a.created_at);
    });
    return sorted;
  }, [items, search, format, security, projectId, reviewStatus, reviews, sort]);

  const grouped = useMemo(() => {
    if (group === "none") return [{ key: "All outputs", items: filtered }];
    const buckets: Record<string, ArtifactEntry[]> = {};
    filtered.forEach((item) => {
      const key = group === "project" ? projectNames[item.project_id] ?? item.project_id : item.format;
      if (!buckets[key]) buckets[key] = [];
      buckets[key].push(item);
    });
    return Object.entries(buckets)
      .sort(([a], [b]) => a.localeCompare(b))
      .map(([key, value]) => ({ key, items: value }));
  }, [filtered, group, projectNames]);

  const openPreview = async (artifact: ArtifactEntry) => {
    try {
      const result = await api.previewArtifact(artifact.id);
      setPreview({ artifact, text: result.preview_text, available: result.preview_available });
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Preview failed.");
    }
  };

  const clearFilters = () => {
    setSearch("");
    setFormat("");
    setSecurity("");
    setReviewStatus("");
    setProjectId("");
  };

  const reviewStatuses = Array.from(new Set(Object.values(reviews).map((item) => item.status))).sort();

  return (
    <div className="space-y-3">
      {error ? <p role="alert" className="text-sm text-[var(--danger)]">{error}</p> : null}
      <section className="card space-y-2 p-3">
        <div className="grid gap-2 md:grid-cols-2 xl:grid-cols-6">
          <div className="xl:col-span-2">
            <label className="label" htmlFor="lib-search">
              Search
            </label>
            <input
              id="lib-search"
              className="field"
              value={search}
              maxLength={120}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Filename or deliverable id"
            />
          </div>
          <div>
            <label className="label" htmlFor="lib-project">
              Project
            </label>
            <select id="lib-project" className="field" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
              <option value="">All projects</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="lib-format">
              Format
            </label>
            <select id="lib-format" className="field" value={format} onChange={(event) => setFormat(event.target.value)}>
              <option value="">All formats</option>
              {formats.map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="lib-security">
              Security
            </label>
            <select id="lib-security" className="field" value={security} onChange={(event) => setSecurity(event.target.value)}>
              <option value="">All security states</option>
              {["PASS", "NEEDS_REVIEW", "INCOMPLETE", "FAIL", "BLOCKED", "PENDING"].map((item) => (
                <option key={item} value={item}>
                  {item}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="lib-review">
              Review status
            </label>
            <select id="lib-review" className="field" value={reviewStatus} onChange={(event) => setReviewStatus(event.target.value)}>
              <option value="">All review states</option>
              {reviewStatuses.map((item) => (
                <option key={item} value={item}>
                  {reviewStatusLabel(item)}
                </option>
              ))}
            </select>
          </div>
        </div>
        <div className="flex flex-wrap items-end gap-2">
          <div>
            <label className="label" htmlFor="lib-sort">
              Sort
            </label>
            <select id="lib-sort" className="field" value={sort} onChange={(event) => setSort(event.target.value as SortKey)}>
              <option value="newest">Newest first</option>
              <option value="oldest">Oldest first</option>
              <option value="name">Filename</option>
              <option value="format">Format</option>
              <option value="status">Security state</option>
            </select>
          </div>
          <div>
            <label className="label" htmlFor="lib-group">
              Group by
            </label>
            <select id="lib-group" className="field" value={group} onChange={(event) => setGroup(event.target.value as GroupKey)}>
              <option value="none">No grouping</option>
              <option value="project">Project</option>
              <option value="format">Format</option>
            </select>
          </div>
          <button type="button" className="btn-ghost !py-1.5 text-xs" onClick={clearFilters}>
            Clear filters
          </button>
          <span className="ml-auto text-xs text-tertiary">
            {filtered.length} of {items.length} file(s)
          </span>
        </div>
      </section>

      <section className="card p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h2 className="panel-title">Generated files</h2>
          <Link href="/review" className="btn-secondary !py-1.5 text-xs">
            Open Review &amp; Approve
          </Link>
        </div>
        <p className="text-xs text-secondary">
          A direct download here is a review copy, not an approved export. Approved deliverables are exported
          from Review &amp; Approve, which checks the approval hash and security gate again.
        </p>
        {loading ? (
          <p className="mt-3 text-sm text-secondary">Loading outputs…</p>
        ) : items.length === 0 ? (
          <div className="mt-3">
            <EmptyState
              title="No outputs yet"
              description="Generate a deliverable from the Deliverables page. New files appear here with their security and review state."
              action={
                <Link href="/deliverables" className="btn-primary">
                  Go to deliverables
                </Link>
              }
            />
          </div>
        ) : filtered.length === 0 ? (
          <p className="mt-3 text-sm text-tertiary">No files match these filters.</p>
        ) : (
          <div className="mt-3 space-y-4">
            {grouped.map((bucket) => (
              <div key={bucket.key}>
                {group !== "none" ? (
                  <h3 className="mb-1.5 text-xs font-semibold uppercase tracking-wide text-tertiary">
                    {bucket.key} · {bucket.items.length}
                  </h3>
                ) : null}
                <ul className="space-y-1.5">
                  {bucket.items.map((artifact) => {
                    const review = artifact.content_version_id ? reviews[artifact.content_version_id] : undefined;
                    const blocked = Boolean(artifact.security?.release_blocked) || ["FAIL", "BLOCKED"].includes(artifact.security_status);
                    return (
                      <li key={artifact.id} className="flex flex-wrap items-center justify-between gap-2 rounded-control border border-subtle px-3 py-2 text-xs">
                        <span className="min-w-0 flex-1">
                          <span className="block truncate font-medium text-primary">{artifact.filename}</span>
                          <span className="block text-[11px] text-tertiary">
                            {projectNames[artifact.project_id] ?? artifact.project_id} · {artifact.deliverable_id} · {artifact.format} ·{" "}
                            {formatBytes(artifact.size_bytes)} · validation {artifact.validation?.valid ? "passed" : "failed"}
                            {artifact.is_mock ? " · mock runtime" : ""} · security {artifact.security_status || "PENDING"} ·{" "}
                            {formatDateTime(artifact.created_at)}
                          </span>
                          {review ? (
                            <span className="block text-[11px] text-secondary">
                              v{review.version_number} · {reviewStatusLabel(review.status)}
                              {review.approved ? " · approved for its hash" : ""}
                            </span>
                          ) : null}
                          {blocked ? (
                            <span className="block text-[11px] text-[var(--danger)]">
                              Release blocked: {artifact.security?.blocking_reasons?.[0] || "a mandatory security check failed."}
                            </span>
                          ) : null}
                        </span>
                        <span className="flex shrink-0 flex-wrap items-center gap-1.5">
                          {artifact.content_version_id ? (
                            <Link href={`/review/${artifact.content_version_id}`} className="btn-secondary !py-1 text-[11px]">
                              Review
                            </Link>
                          ) : null}
                          <button type="button" className="btn-ghost !py-1 text-[11px]" onClick={() => void openPreview(artifact)}>
                            Preview
                          </button>
                          {blocked ? (
                            <span className="text-[11px] text-tertiary">Blocked</span>
                          ) : (
                            <a
                              className="btn-ghost !py-1 text-[11px]"
                              href={`${API_BASE}/artifacts/${artifact.id}/download`}
                              target="_blank"
                              rel="noreferrer"
                            >
                              Preview copy
                            </a>
                          )}
                        </span>
                      </li>
                    );
                  })}
                </ul>
              </div>
            ))}
          </div>
        )}
        {preview ? (
          <div className="mt-3 rounded-card border border-subtle bg-[var(--bg-canvas)] p-3">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold text-primary">Preview · {preview.artifact.filename}</p>
              <button type="button" className="btn-ghost !py-1 text-xs" onClick={() => setPreview(null)}>
                Close
              </button>
            </div>
            {preview.available ? (
              <pre className="mt-2 max-h-[280px] overflow-auto whitespace-pre-wrap text-[11.5px] text-secondary">{preview.text}</pre>
            ) : (
              <p className="mt-2 text-[11px] text-tertiary">This format has no text preview. Download the file to open it.</p>
            )}
          </div>
        ) : null}
      </section>
    </div>
  );
}
