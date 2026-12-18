"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { ActivityEntry, ReviewQueueItem } from "@/lib/review-types";
import { reviewStatusLabel } from "@/lib/review-types";
import type { Project } from "@/lib/types";

import { EmptyState } from "@/components/empty-state";

const STATUS_FILTERS = [
  "AWAITING_HUMAN_REVIEW",
  "APPROVED",
  "REJECTED",
  "APPROVAL_REVOKED",
  "SECURITY_QUARANTINED",
  "EXPORT_READY",
  "DOWNLOADED",
  "REGENERATION_REQUESTED",
];

export function ReviewQueue() {
  const [items, setItems] = useState<ReviewQueueItem[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [activity, setActivity] = useState<ActivityEntry[]>([]);
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const [projectId, setProjectId] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    Promise.all([api.listProjects(), api.reviewActivity(20)])
      .then(([projectResult, activityResult]) => {
        if (!active) return;
        setProjects(projectResult.items);
        setActivity(activityResult.items);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    let active = true;
    setLoading(true);
    const timer = window.setTimeout(() => {
      api
        .reviewQueue({
          project_id: projectId || undefined,
          status: status || undefined,
          search: search.trim() || undefined,
          limit: 200,
        })
        .then((result) => {
          if (!active) return;
          setItems(result.items);
          setError(null);
        })
        .catch((cause) => {
          if (!active) return;
          setError(cause instanceof ApiError ? `${cause.code}: ${cause.message}` : "Cannot load the review queue.");
        })
        .finally(() => {
          if (active) setLoading(false);
        });
    }, 200);
    return () => {
      active = false;
      window.clearTimeout(timer);
    };
  }, [projectId, status, search]);

  const projectNames = useMemo(() => {
    const map: Record<string, string> = {};
    projects.forEach((project) => {
      map[project.id] = project.name;
    });
    return map;
  }, [projects]);

  return (
    <div className="grid min-w-0 gap-4 xl:grid-cols-[minmax(0,1fr)_320px]">
      <div className="min-w-0 space-y-3">
        <section className="card flex flex-wrap items-end gap-2 p-3">
          <div className="min-w-[180px] flex-1">
            <label className="label" htmlFor="review-search">
              Search
            </label>
            <input
              id="review-search"
              className="field"
              value={search}
              maxLength={120}
              onChange={(event) => setSearch(event.target.value)}
              placeholder="Title or deliverable id"
            />
          </div>
          <div>
            <label className="label" htmlFor="review-status-filter">
              Status
            </label>
            <select id="review-status-filter" className="field" value={status} onChange={(event) => setStatus(event.target.value)}>
              <option value="">All statuses</option>
              {STATUS_FILTERS.map((item) => (
                <option key={item} value={item}>
                  {reviewStatusLabel(item)}
                </option>
              ))}
            </select>
          </div>
          <div>
            <label className="label" htmlFor="review-project-filter">
              Project
            </label>
            <select id="review-project-filter" className="field" value={projectId} onChange={(event) => setProjectId(event.target.value)}>
              <option value="">All projects</option>
              {projects.map((project) => (
                <option key={project.id} value={project.id}>
                  {project.name}
                </option>
              ))}
            </select>
          </div>
        </section>

        {error ? <p role="alert" className="text-sm text-[var(--danger)]">{error}</p> : null}

        {loading && items.length === 0 ? (
          <p className="text-sm text-secondary">Loading review queue…</p>
        ) : items.length === 0 ? (
          <EmptyState
            title="No versions to review"
            description="Generate a deliverable from the Deliverables page. New versions appear here as Awaiting human review."
            action={
              <Link href="/deliverables" className="btn-primary">
                Go to deliverables
              </Link>
            }
          />
        ) : (
          <ul className="space-y-2">
            {items.map((item) => (
              <li key={item.version_id} className="card flex flex-wrap items-start justify-between gap-3 p-3">
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-primary">{item.title}</p>
                  <p className="mt-0.5 text-[11.5px] text-tertiary">
                    {item.deliverable_id} · v{item.version_number} · {projectNames[item.project_id] ?? item.project_id} ·{" "}
                    {formatDateTime(item.created_at)}
                  </p>
                  {item.change_summary ? <p className="mt-1 text-xs text-secondary">{item.change_summary}</p> : null}
                  <p className="mt-1 font-mono text-[10.5px] text-tertiary">hash {item.content_hash.slice(0, 16)}…</p>
                </div>
                <div className="flex shrink-0 flex-col items-end gap-2">
                  <span className="chip border border-subtle text-secondary">{reviewStatusLabel(item.status)}</span>
                  <Link href={`/review/${item.version_id}`} className="btn-primary !py-1.5 text-xs">
                    Open review
                  </Link>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>

      <aside className="space-y-3">
        <section className="card p-4">
          <h2 className="panel-title">Recent activity</h2>
          {activity.length === 0 ? (
            <p className="mt-2 text-xs text-tertiary">No review, export or security events yet.</p>
          ) : (
            <ul className="mt-2 space-y-1.5 text-xs">
              {activity.map((entry) => (
                <li key={entry.event_id} className="rounded-control border border-subtle px-2 py-1.5">
                  <p className="font-medium text-primary">{entry.type}</p>
                  <p className="text-[11px] text-tertiary">{formatDateTime(entry.created_at)}</p>
                </li>
              ))}
            </ul>
          )}
        </section>
      </aside>
    </div>
  );
}
