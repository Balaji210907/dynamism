"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { ApiError, API_BASE, api } from "@/lib/api";
import type {
  ArtifactEntry,
  DeliverableEntry,
  DeliverableListResponse,
  DeliverableMeta,
  TransformationRequest,
} from "@/lib/deliverable-types";
import { TERMINAL_TRANSFORMATION_STATUS } from "@/lib/deliverable-types";
import type { Project, Task } from "@/lib/types";

function StatePill({ state }: { state: string }) {
  const tone =
    state === "PRODUCTION_READY" || state === "GENERATED"
      ? "text-[#0f7b56] border-[#0f7b56]/30 bg-[#0f7b56]/10"
      : state === "BLOCKED" || state === "FAILED"
        ? "text-[#b42318] border-[#b42318]/30 bg-[#b42318]/10"
        : state === "DEFINED" || state === "AWAITING_APPROVAL" || state === "PARTIALLY_GENERATED" || state === "GENERATED_WITH_WARNINGS"
          ? "text-[#a15c07] border-[#a15c07]/30 bg-[#a15c07]/10"
          : "text-secondary border-line bg-[var(--bg-canvas)]";
  return (
    <span className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10.5px] font-semibold ${tone}`}>
      {state}
    </span>
  );
}

export function DeliverableConsole() {
  const [meta, setMeta] = useState<DeliverableMeta | null>(null);
  const [listing, setListing] = useState<DeliverableListResponse | null>(null);
  const [search, setSearch] = useState("");
  const [family, setFamily] = useState("");
  const [selectableOnly, setSelectableOnly] = useState(false);
  const [detail, setDetail] = useState<DeliverableEntry | null>(null);
  const [selected, setSelected] = useState<Record<string, string[]>>({});
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [projectId, setProjectId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [requestText, setRequestText] = useState("");
  const [instructions, setInstructions] = useState("");
  const [audience, setAudience] = useState("MANAGEMENT");
  const [tone, setTone] = useState("professional");
  const [language, setLanguage] = useState("en");
  const [detailLevel, setDetailLevel] = useState("standard");
  const [objective, setObjective] = useState("inform");
  const [style, setStyle] = useState("neutral");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [active, setActive] = useState<TransformationRequest | null>(null);
  const [recent, setRecent] = useState<TransformationRequest[]>([]);
  const [preview, setPreview] = useState<{ artifact: ArtifactEntry; text: string; available: boolean } | null>(null);

  useEffect(() => {
    let mounted = true;
    Promise.all([api.deliverableMeta(), api.listProjects(), api.listTransformations({ limit: 10 })])
      .then(([metaResult, projectResult, transformResult]) => {
        if (!mounted) return;
        setMeta(metaResult);
        setProjects(projectResult.items);
        if (projectResult.items.length > 0) setProjectId((current) => current || projectResult.items[0].id);
        setRecent(transformResult.items);
      })
      .catch((cause) => {
        if (mounted) {
          setError(cause instanceof ApiError ? cause.message : "Cannot load the deliverable catalogue. Is the API running?");
        }
      });
    return () => {
      mounted = false;
    };
  }, []);

  useEffect(() => {
    let mounted = true;
    const timer = window.setTimeout(() => {
      api
        .listDeliverables({ family: family || undefined, selectable: selectableOnly, search: search.trim() || undefined })
        .then((result) => {
          if (mounted) setListing(result);
        })
        .catch(() => undefined);
    }, 200);
    return () => {
      mounted = false;
      window.clearTimeout(timer);
    };
  }, [family, selectableOnly, search]);

  useEffect(() => {
    if (!projectId) {
      setTasks([]);
      setTaskId("");
      return;
    }
    let mounted = true;
    api
      .listTasks(projectId)
      .then((result) => {
        if (!mounted) return;
        setTasks(result.items);
        setTaskId(result.items[0]?.id ?? "");
      })
      .catch(() => {
        if (mounted) setTaskId("");
      });
    return () => {
      mounted = false;
    };
  }, [projectId]);

  useEffect(() => {
    if (!active || TERMINAL_TRANSFORMATION_STATUS.includes(active.status)) return;
    const timer = window.setInterval(() => {
      api
        .getTransformation(active.id)
        .then((result) => {
          setActive(result);
          if (TERMINAL_TRANSFORMATION_STATUS.includes(result.status)) {
            api.listTransformations({ limit: 10 }).then((r) => setRecent(r.items)).catch(() => undefined);
          }
        })
        .catch(() => undefined);
    }, 1200);
    return () => window.clearInterval(timer);
  }, [active]);

  const selectedIds = useMemo(() => Object.keys(selected), [selected]);

  const toggleDeliverable = (entry: DeliverableEntry) => {
    if (!entry.selectable) return;
    setSelected((current) => {
      const next = { ...current };
      if (next[entry.id]) {
        delete next[entry.id];
      } else {
        next[entry.id] = [entry.default_format];
      }
      return next;
    });
  };

  const toggleFormat = (deliverableId: string, format: string) => {
    setSelected((current) => {
      const formats = current[deliverableId] ?? [];
      const next = formats.includes(format) ? formats.filter((item) => item !== format) : [...formats, format];
      return { ...current, [deliverableId]: next };
    });
  };

  const submit = async () => {
    if (busy) return;
    if (!taskId) {
      setError("Select a project and a task with source material.");
      return;
    }
    if (selectedIds.length === 0 && !requestText.trim()) {
      setError("Select at least one deliverable or describe the deliverable you want.");
      return;
    }
    const formats: Record<string, string[]> = {};
    for (const id of selectedIds) {
      if ((selected[id] ?? []).length > 0) formats[id] = selected[id];
    }
    setBusy(true);
    setError(null);
    try {
      const created = await api.createTransformation({
        project_id: projectId,
        task_id: taskId,
        request_text: requestText.trim(),
        deliverable_ids: selectedIds.length > 0 ? selectedIds : undefined,
        deliverable_formats: Object.keys(formats).length > 0 ? formats : undefined,
        audience,
        tone,
        language,
        detail_level: detailLevel,
        objective,
        style,
        instructions: instructions.trim(),
      });
      setActive(created);
    } catch (cause) {
      setError(cause instanceof ApiError ? `${cause.code}: ${cause.message}` : "The transformation request failed.");
    } finally {
      setBusy(false);
    }
  };

  const approve = async () => {
    if (!active || busy) return;
    setBusy(true);
    setError(null);
    try {
      const updated = await api.approveTransformation(active.id);
      setActive(updated);
    } catch (cause) {
      setError(cause instanceof ApiError ? `${cause.code}: ${cause.message}` : "Approval failed.");
    } finally {
      setBusy(false);
    }
  };

  const cancel = async () => {
    if (!active || busy) return;
    setBusy(true);
    try {
      const updated = await api.cancelTransformation(active.id);
      setActive(updated);
    } catch (cause) {
      setError(cause instanceof ApiError ? `${cause.code}: ${cause.message}` : "Cancel failed.");
    } finally {
      setBusy(false);
    }
  };

  const openPreview = async (artifact: ArtifactEntry) => {
    try {
      const result = await api.previewArtifact(artifact.id);
      setPreview({ artifact, text: result.preview_text, available: result.preview_available });
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Preview failed.");
    }
  };

  const selectedEntries = selectedIds
    .map((id) => listing?.items.find((item) => item.id === id))
    .filter((item): item is DeliverableEntry => Boolean(item));

  const isAwaiting = active?.status === "AWAITING_APPROVAL";

  return (
    <div className="space-y-4">
      {error ? (
        <div className="rounded-card border border-[var(--danger)]/40 bg-[var(--danger)]/10 px-3 py-2 text-sm text-[var(--danger)]">
          {error}
        </div>
      ) : null}

      <div className="grid gap-4 xl:grid-cols-[minmax(0,1.15fr)_minmax(0,1fr)]">
        {/* Catalogue browser */}
        <section className="card p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <h2 className="panel-title">Deliverable catalogue</h2>
              <p className="text-xs text-secondary">
                {listing
                  ? `${listing.total} definitions · ${listing.counts.production_ready} production ready · ${listing.counts.defined} defined (not selectable) · ${listing.counts.blocked} blocked`
                  : "Loading catalogue…"}
              </p>
            </div>
            <label className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
              <input
                type="checkbox"
                checked={selectableOnly}
                onChange={(event) => setSelectableOnly(event.target.checked)}
              />
              Selectable only
            </label>
          </div>
          <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_180px]">
            <input
              className="field mt-0"
              placeholder="Search deliverables…"
              value={search}
              onChange={(event) => setSearch(event.target.value)}
              aria-label="Search deliverables"
            />
            <select className="field mt-0" value={family} onChange={(event) => setFamily(event.target.value)} aria-label="Family">
              <option value="">All families</option>
              {(listing?.families ?? []).map((item) => (
                <option key={item.id} value={item.id}>
                  {item.label}
                </option>
              ))}
            </select>
          </div>
          <div className="mt-3 max-h-[420px] space-y-1.5 overflow-y-auto pr-1">
            {(listing?.items ?? []).map((entry) => {
              const isSelected = Boolean(selected[entry.id]);
              return (
                <div
                  key={entry.id}
                  className={`rounded-control border px-3 py-2 ${
                    isSelected ? "border-[var(--accent)] bg-[var(--accent-subtle)]" : "border-subtle"
                  }`}
                >
                  <div className="flex items-start justify-between gap-2">
                    <button type="button" className="text-left" onClick={() => setDetail(entry)}>
                      <span className="block text-sm font-medium text-primary">{entry.name}</span>
                      <span className="block text-[11px] text-tertiary">
                        {entry.id} · {entry.family_label}
                      </span>
                    </button>
                    <div className="flex shrink-0 items-center gap-2">
                      <StatePill state={entry.capability_state} />
                      <button
                        type="button"
                        className={`rounded-control px-2 py-1 text-[11px] font-semibold ${
                          entry.selectable
                            ? isSelected
                              ? "bg-[var(--accent)] text-white"
                              : "border border-subtle text-secondary"
                            : "border border-subtle text-tertiary opacity-60"
                        }`}
                        disabled={!entry.selectable}
                        title={entry.selectable ? "Add to request" : entry.blocked_reason || "Not selectable"}
                        onClick={() => toggleDeliverable(entry)}
                      >
                        {isSelected ? "Selected" : "Select"}
                      </button>
                    </div>
                  </div>
                  {entry.selectable && isSelected ? (
                    <div className="mt-2 flex flex-wrap gap-1.5">
                      {entry.supported_formats.map((format) => {
                        const checked = (selected[entry.id] ?? []).includes(format);
                        return (
                          <label
                            key={format}
                            className={`flex cursor-pointer items-center gap-1 rounded-full border px-2 py-0.5 text-[11px] ${
                              checked ? "border-[var(--accent)] text-[var(--accent)]" : "border-subtle text-secondary"
                            }`}
                          >
                            <input
                              type="checkbox"
                              className="h-3 w-3"
                              checked={checked}
                              onChange={() => toggleFormat(entry.id, format)}
                            />
                            {format}
                          </label>
                        );
                      })}
                    </div>
                  ) : null}
                  {!entry.selectable ? (
                    <p className="mt-1 text-[11px] text-tertiary">{entry.blocked_reason || "Not selectable in this phase."}</p>
                  ) : null}
                </div>
              );
            })}
            {listing && listing.items.length === 0 ? (
              <p className="text-sm text-tertiary">No deliverable matches these filters.</p>
            ) : null}
          </div>

          {detail ? (
            <div className="mt-3 rounded-card border border-subtle bg-[var(--bg-canvas)] p-3">
              <div className="flex items-start justify-between gap-2">
                <div>
                  <h3 className="text-sm font-semibold text-primary">{detail.name}</h3>
                  <p className="text-[11px] text-tertiary">
                    {detail.id} v{detail.version} · {detail.family_label}
                  </p>
                </div>
                <button type="button" className="btn-ghost !py-1 text-xs" onClick={() => setDetail(null)}>
                  Close
                </button>
              </div>
              <p className="mt-2 text-xs text-secondary">{detail.purpose}</p>
              <p className="mt-2 text-[11px] text-secondary">
                Formats: {detail.supported_formats.join(", ")} · Template: {String(detail.workflow?.template ?? "")}
              </p>
              <p className="mt-1 text-[11px] text-secondary">
                Audiences: {detail.audiences.join(", ")}
              </p>
              <p className="mt-1 text-[11px] text-secondary">
                Sections:{" "}
                {detail.sections
                  .map((section) => `${section.title}${section.required ? " (required)" : ""}`)
                  .join(" · ")}
              </p>
              {detail.blocked_reason ? (
                <p className="mt-1 text-[11px] text-[var(--danger)]">{detail.blocked_reason}</p>
              ) : null}
            </div>
          ) : null}
        </section>

        {/* Composer */}
        <section className="card p-4">
          <h2 className="panel-title">New transformation</h2>
          <p className="text-xs text-secondary">
            Uses the Phase 08 orchestrator, Phase 07 agent runtime and Phase 06 router. Generation is not approval.
          </p>
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            <div>
              <label className="label" htmlFor="tf-project">
                Project
              </label>
              <select
                id="tf-project"
                className="field mt-1"
                value={projectId}
                onChange={(event) => setProjectId(event.target.value)}
              >
                {projects.map((project) => (
                  <option key={project.id} value={project.id}>
                    {project.name}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="tf-task">
                Task
              </label>
              <select
                id="tf-task"
                className="field mt-1"
                value={taskId}
                onChange={(event) => setTaskId(event.target.value)}
              >
                {tasks.length === 0 ? <option value="">No task in this project</option> : null}
                {tasks.map((task) => (
                  <option key={task.id} value={task.id}>
                    {task.title}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="mt-2">
            <label className="label" htmlFor="tf-request">
              Request (optional when deliverables are selected)
            </label>
            <textarea
              id="tf-request"
              className="field mt-1 min-h-[64px]"
              value={requestText}
              maxLength={4000}
              onChange={(event) => setRequestText(event.target.value)}
              placeholder="Convert this source into an executive summary and a management presentation."
            />
          </div>
          {selectedEntries.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {selectedEntries.map((entry) => (
                <span key={entry.id} className="rounded-full border border-[var(--accent)] px-2 py-0.5 text-[11px] text-[var(--accent)]">
                  {entry.name}
                </span>
              ))}
            </div>
          ) : null}
          <div className="mt-3 grid gap-2 sm:grid-cols-3">
            <div>
              <label className="label" htmlFor="tf-audience">
                Audience
              </label>
              <select id="tf-audience" className="field mt-1" value={audience} onChange={(event) => setAudience(event.target.value)}>
                {(meta?.options.audiences ?? []).map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="tf-tone">
                Tone
              </label>
              <select id="tf-tone" className="field mt-1" value={tone} onChange={(event) => setTone(event.target.value)}>
                {(meta?.options.tones ?? []).map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="tf-language">
                Language
              </label>
              <select id="tf-language" className="field mt-1" value={language} onChange={(event) => setLanguage(event.target.value)}>
                {(meta?.options.languages ?? []).map((item) => (
                  <option key={item.code} value={item.code}>
                    {item.label}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="tf-detail">
                Detail level
              </label>
              <select id="tf-detail" className="field mt-1" value={detailLevel} onChange={(event) => setDetailLevel(event.target.value)}>
                {(meta?.options.detail_levels ?? []).map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="tf-objective">
                Objective
              </label>
              <select id="tf-objective" className="field mt-1" value={objective} onChange={(event) => setObjective(event.target.value)}>
                {(meta?.options.objectives ?? []).map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="tf-style">
                Style
              </label>
              <select id="tf-style" className="field mt-1" value={style} onChange={(event) => setStyle(event.target.value)}>
                {(meta?.options.styles ?? []).map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <div className="mt-2">
            <label className="label" htmlFor="tf-instructions">
              Additional instructions
            </label>
            <textarea
              id="tf-instructions"
              className="field mt-1 min-h-[44px]"
              value={instructions}
              maxLength={4000}
              onChange={(event) => setInstructions(event.target.value)}
            />
          </div>
          <div className="mt-3 flex items-center gap-2">
            <button type="button" className="btn-primary" onClick={() => void submit()} disabled={busy || !taskId}>
              {busy ? "Submitting…" : "Start transformation"}
            </button>
            {selectedIds.length > 0 ? (
              <button type="button" className="btn-ghost text-xs" onClick={() => setSelected({})}>
                Clear selection
              </button>
            ) : null}
          </div>
        </section>
      </div>

      {/* Active transformation */}
      {active ? (
        <section className="card p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="panel-title">Transformation {active.id}</h2>
              <p className="text-xs text-secondary">
                Task {active.task_id} · workflow {active.workflow_id ?? "pending"} · {active.output_count} output(s) ·{" "}
                {active.artifact_count} file(s)
              </p>
            </div>
            <div className="flex items-center gap-2">
              <StatePill state={active.status} />
              {isAwaiting ? (
                <button type="button" className="btn-primary !py-1.5 text-xs" onClick={() => void approve()} disabled={busy}>
                  Approve and generate
                </button>
              ) : null}
              {!TERMINAL_TRANSFORMATION_STATUS.includes(active.status) && !isAwaiting ? (
                <button type="button" className="btn-secondary !py-1.5 text-xs" onClick={() => void cancel()} disabled={busy}>
                  Cancel
                </button>
              ) : null}
            </div>
          </div>
          {active.error_detail ? (
            <p className="mt-2 text-xs text-[var(--danger)]">
              {active.error_code}: {active.error_detail}
            </p>
          ) : null}
          {active.warnings.length > 0 ? (
            <p className="mt-1 text-[11px] text-[#a15c07]">Warnings: {active.warnings.join(", ")}</p>
          ) : null}
          {active.timeline.length > 0 ? (
            <div className="mt-2 flex flex-wrap gap-1.5">
              {active.timeline.map((entry, index) => (
                <span key={`${entry.status}-${index}`} className="rounded-full border border-subtle px-2 py-0.5 text-[10.5px] text-secondary">
                  {entry.status}
                </span>
              ))}
            </div>
          ) : null}

          <div className="mt-3 space-y-2">
            {(active.outputs ?? []).map((output) => (
              <div key={output.id} className="rounded-card border border-subtle p-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <p className="text-sm font-semibold text-primary">{output.deliverable_name}</p>
                    <p className="text-[11px] text-tertiary">
                      {output.deliverable_id}@{output.deliverable_version} · formats: {output.requested_formats.join(", ")}
                    </p>
                  </div>
                  <span className="flex items-center gap-2">
                    {output.content_version_id ? (
                      <Link href={`/review/${output.content_version_id}`} className="btn-secondary !py-1 text-[11px]">
                        Review &amp; approve
                      </Link>
                    ) : null}
                    <StatePill state={output.status} />
                  </span>
                </div>
                {output.error_detail ? (
                  <p className="mt-1 text-[11px] text-[var(--danger)]">
                    {output.error_code}: {output.error_detail}
                  </p>
                ) : null}
                {output.artifacts.length > 0 ? (
                  <ul className="mt-2 space-y-1">
                    {output.artifacts.map((artifact) => (
                      <li
                        key={artifact.id}
                        className="flex flex-wrap items-center justify-between gap-2 rounded-control bg-[var(--bg-canvas)] px-2 py-1.5 text-xs"
                      >
                        <span className="min-w-0">
                          <span className="font-medium text-primary">{artifact.filename}</span>
                          <span className="ml-2 text-[11px] text-tertiary">
                            {artifact.format} · {artifact.size_bytes} bytes · validation{" "}
                            {artifact.validation?.valid ? "passed" : "failed"}
                            {artifact.is_mock ? " · mock runtime" : ""} · security{" "}
                            {artifact.security_status || "PENDING"}
                          </span>
                          {artifact.security?.release_blocked ? (
                            <span className="ml-2 block text-[11px] text-[var(--danger)]">
                              Release blocked: {artifact.security?.blocking_reasons?.[0] || "a mandatory security check failed."}
                            </span>
                          ) : null}
                        </span>
                        <span className="flex items-center gap-2">
                          {artifact.security?.release_blocked ? (
                            <span className="text-[11px] text-tertiary">Not releasable</span>
                          ) : (
                            <>
                              <button type="button" className="btn-ghost !py-1 text-[11px]" onClick={() => void openPreview(artifact)}>
                                Preview
                              </button>
                              <a
                                className="btn-secondary !py-1 text-[11px]"
                                href={`${API_BASE}/artifacts/${artifact.id}/download`}
                                target="_blank"
                                rel="noreferrer"
                              >
                                Download
                              </a>
                            </>
                          )}
                        </span>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="mt-1 text-[11px] text-tertiary">No files generated for this output.</p>
                )}
              </div>
            ))}
          </div>
          {preview ? (
            <div className="mt-3 rounded-card border border-subtle bg-[var(--bg-canvas)] p-3">
              <div className="flex items-center justify-between">
                <p className="text-xs font-semibold text-primary">
                  Preview · {preview.artifact.filename}
                </p>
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
      ) : null}

      {/* Recent transformations */}
      {recent.length > 0 ? (
        <section className="card p-4">
          <h2 className="panel-title">Recent transformations</h2>
          <div className="mt-2 space-y-1.5">
            {recent.map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  api.getTransformation(item.id).then(setActive).catch(() => undefined);
                }}
                className="flex w-full items-center justify-between gap-2 rounded-control border border-subtle px-3 py-2 text-left text-xs hover:bg-[var(--bg-canvas)]"
              >
                <span className="min-w-0 truncate">
                  {item.id} · {item.deliverable_ids.join(", ") || item.request_text || "transformation"}
                </span>
                <span className="flex shrink-0 items-center gap-2">
                  <span className="text-[11px] text-tertiary">{item.created_at ? new Date(item.created_at).toLocaleString() : ""}</span>
                  <StatePill state={item.status} />
                </span>
              </button>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
