"use client";

import Link from "next/link";
import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import { formatDateTime } from "@/lib/format";
import type { Project, Task } from "@/lib/types";
import type { Workflow, WorkflowCheckpoint, WorkflowResult } from "@/lib/workflow-types";
import { WORKFLOW_TERMINAL } from "@/lib/workflow-types";

import { StatusBadge } from "../status-badge";
import { useToast } from "../toast";

function millis(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return value >= 1000 ? `${(value / 1000).toFixed(2)} s` : `${value.toFixed(0)} ms`;
}

function errorText(cause: unknown, fallback: string): string {
  return cause instanceof ApiError ? `${cause.code}: ${cause.message}` : fallback;
}

export function WorkflowConsole() {
  const { notify } = useToast();
  const [workflows, setWorkflows] = useState<Workflow[]>([]);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [selected, setSelected] = useState<Workflow | null>(null);
  const [result, setResult] = useState<WorkflowResult | null>(null);
  const [checkpoints, setCheckpoints] = useState<WorkflowCheckpoint[]>([]);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [projectId, setProjectId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [objective, setObjective] = useState("");
  const [focus, setFocus] = useState("");
  const [requireApproval, setRequireApproval] = useState(false);
  const [maxParallelism, setMaxParallelism] = useState(2);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const loadList = useCallback(async () => {
    try {
      const listing = await api.listWorkflows({ limit: 50 });
      setWorkflows(listing.items);
    } catch (cause) {
      setError(errorText(cause, "Could not load workflows."));
    }
  }, []);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [projectResult] = await Promise.all([api.listProjects(), loadList()]);
        if (!active) return;
        setProjects(projectResult.items);
        if (projectResult.items.length > 0) setProjectId(projectResult.items[0].id);
        setError(null);
      } catch (cause) {
        if (active) setError(errorText(cause, "Could not load projects."));
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, [loadList]);

  useEffect(() => {
    if (!projectId) {
      setTasks([]);
      setTaskId("");
      return;
    }
    let active = true;
    api
      .listTasks(projectId)
      .then((listing) => {
        if (!active) return;
        setTasks(listing.items);
        setTaskId(listing.items[0]?.id ?? "");
      })
      .catch(() => {
        if (active) setTaskId("");
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const openWorkflow = useCallback(async (workflowId: string) => {
    try {
      const detail = await api.getWorkflow(workflowId);
      setSelected(detail);
      if (detail.result_available && WORKFLOW_TERMINAL.includes(detail.status)) {
        const [resultBody, checkpointBody] = await Promise.all([
          api.getWorkflowResult(workflowId).catch(() => null),
          api.getWorkflowCheckpoints(workflowId).catch(() => null),
        ]);
        setResult(resultBody);
        setCheckpoints(checkpointBody?.items ?? []);
      } else {
        setResult(null);
        setCheckpoints([]);
      }
    } catch (cause) {
      setError(errorText(cause, "Could not open this workflow."));
    }
  }, []);

  useEffect(() => {
    if (!selectedId) return;
    void openWorkflow(selectedId);
  }, [selectedId, openWorkflow]);

  useEffect(() => {
    const timer = window.setInterval(() => {
      void loadList();
    }, 5000);
    return () => window.clearInterval(timer);
  }, [loadList]);

  useEffect(() => {
    if (!selectedId || !selected || WORKFLOW_TERMINAL.includes(selected.status)) return;
    const timer = window.setInterval(() => {
      void openWorkflow(selectedId);
    }, 1500);
    return () => window.clearInterval(timer);
  }, [selectedId, selected, openWorkflow]);

  const submit = async () => {
    if (!projectId || !taskId || !objective.trim() || busy) return;
    setBusy(true);
    setError(null);
    try {
      const created = await api.createWorkflow({
        project_id: projectId,
        task_id: taskId,
        objective: objective.trim(),
        focus: focus.trim() || undefined,
        require_approval: requireApproval,
        max_parallelism: maxParallelism,
      });
      notify(`Workflow planned: ${created.status}.`);
      await loadList();
      setSelectedId(created.id);
      setSelected(created);
      await openWorkflow(created.id);
    } catch (cause) {
      const message = errorText(cause, "The workflow request failed.");
      setError(message);
      notify(message, "danger");
    } finally {
      setBusy(false);
    }
  };

  const runAction = async (
    action: "approve" | "reject" | "execute" | "pause" | "resume" | "cancel",
  ) => {
    if (!selected || busy) return;
    setBusy(true);
    setError(null);
    try {
      const call = {
        approve: api.approveWorkflow,
        reject: api.rejectWorkflow,
        execute: api.executeWorkflow,
        pause: api.pauseWorkflow,
        resume: api.resumeWorkflow,
        cancel: api.cancelWorkflow,
      }[action];
      const updated = await call(selected.id);
      setSelected(updated);
      notify(`Workflow ${updated.status.toLowerCase()}.`);
      await loadList();
      await openWorkflow(updated.id);
    } catch (cause) {
      const message = errorText(cause, "The action was refused.");
      setError(message);
      notify(message, "danger");
      await openWorkflow(selected.id);
    } finally {
      setBusy(false);
    }
  };

  if (loading) {
    return <p className="text-sm text-secondary">Reading workflows…</p>;
  }

  const plan = selected?.plan ?? null;
  const tasksInOrder = [...(selected?.tasks ?? [])].sort((a, b) => a.ordinal - b.ordinal);

  return (
    <div className="grid gap-4 xl:grid-cols-[0.9fr_1.1fr]">
      <div className="space-y-4">
        <section className="card p-4">
          <h2 className="panel-title">Submit a workflow</h2>
          <p className="text-xs text-secondary">
            The backend planner chooses registered agents. Plans are validated before execution and may
            need your approval. Results are internal validated analysis only; no deliverable file is made.
          </p>
          {projects.length === 0 ? (
            <p className="mt-3 text-sm text-tertiary">
              No project yet. <Link href="/tasks/new" className="text-[var(--accent)]">Create a task</Link>{" "}
              before submitting a workflow.
            </p>
          ) : (
            <div className="mt-3 space-y-3">
              <div className="grid gap-3 sm:grid-cols-2">
                <div>
                  <label className="label" htmlFor="wf-project">
                    Project
                  </label>
                  <select
                    id="wf-project"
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
                  <label className="label" htmlFor="wf-task">
                    Task
                  </label>
                  <select
                    id="wf-task"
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
              <div>
                <label className="label" htmlFor="wf-objective">
                  Objective
                </label>
                <textarea
                  id="wf-objective"
                  className="field mt-1 min-h-[84px]"
                  value={objective}
                  maxLength={8000}
                  placeholder="For example: Analyse the sources, review quality and prepare a summary."
                  onChange={(event) => setObjective(event.target.value)}
                />
              </div>
              <div>
                <label className="label" htmlFor="wf-focus">
                  Focus (optional)
                </label>
                <input
                  id="wf-focus"
                  className="field mt-1"
                  value={focus}
                  maxLength={500}
                  onChange={(event) => setFocus(event.target.value)}
                />
              </div>
              <div className="flex flex-wrap items-center gap-4">
                <label className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
                  <input
                    type="checkbox"
                    checked={requireApproval}
                    onChange={(event) => setRequireApproval(event.target.checked)}
                  />
                  Require my approval before execution
                </label>
                <label className="flex items-center gap-2 text-xs text-secondary">
                  Max parallel tasks
                  <select
                    className="field !w-auto !py-1"
                    value={maxParallelism}
                    onChange={(event) => setMaxParallelism(Number(event.target.value))}
                  >
                    {[1, 2, 3, 4, 5, 6, 7, 8].map((value) => (
                      <option key={value} value={value}>
                        {value}
                      </option>
                    ))}
                  </select>
                </label>
              </div>
              <button
                type="button"
                className="btn-primary"
                onClick={() => void submit()}
                disabled={busy || !projectId || !taskId || !objective.trim()}
              >
                {busy ? "Planning…" : "Plan workflow"}
              </button>
            </div>
          )}
        </section>

        <section className="card p-4">
          <div className="flex items-center justify-between">
            <h2 className="panel-title">Workflow history</h2>
            <button type="button" className="btn-ghost !py-1 text-xs" onClick={() => void loadList()}>
              Refresh
            </button>
          </div>
          {error ? <p className="mt-2 text-xs text-[var(--danger)]">{error}</p> : null}
          {workflows.length === 0 ? (
            <p className="mt-3 text-sm text-tertiary">No workflow yet.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {workflows.map((item) => (
                <li key={item.id}>
                  <button
                    type="button"
                    onClick={() => setSelectedId(item.id)}
                    className={`w-full rounded-card border p-2.5 text-left ${
                      selectedId === item.id
                        ? "border-[var(--accent)] bg-[var(--accent-subtle)]"
                        : "border-subtle hover:bg-[var(--bg-canvas)]"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-medium text-primary">{item.objective}</span>
                      <StatusBadge status={item.status} />
                    </div>
                    <p className="mt-1 text-[11px] text-tertiary">
                      {item.id} · plan v{item.plan_version} · {item.task_counts?.total ?? 0} task
                      {item.task_counts?.total === 1 ? "" : "s"}
                      {item.planner_is_mock ? " · mock planner" : ""} · {formatDateTime(item.created_at)}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card p-4">
        {selected ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="eyebrow">WORKFLOW</p>
                <h2 className="panel-title">{selected.objective}</h2>
                <p className="text-[11px] text-tertiary">
                  {selected.id} · project {selected.project_id} · task {selected.task_id} · plan v
                  {selected.plan_version}
                </p>
              </div>
              <StatusBadge status={selected.status} />
            </div>
            <div className="flex flex-wrap gap-1">
              <span className="chip border border-subtle text-secondary">
                {selected.planner_is_mock ? "labelled mock planner" : `planner: ${selected.planner_mode || "deterministic"}`}
              </span>
              <span className="chip border border-subtle text-secondary">
                max parallel {selected.max_parallelism}
              </span>
              <span className="chip border border-subtle text-secondary">
                approval {selected.approval_state.toLowerCase().replace(/_/g, " ")}
              </span>
              {selected.run_count > 0 ? (
                <span className="chip border border-subtle text-secondary">run {selected.run_count}</span>
              ) : null}
              {selected.planner_is_mock ? (
                <span className="chip border border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]">
                  test stub runtime — not real AI
                </span>
              ) : null}
            </div>

            {selected.error_code || selected.error_detail ? (
              <div className="rounded-control border border-[color-mix(in_srgb,var(--danger)_35%,transparent)] p-2 text-xs">
                <p className="font-semibold text-[var(--danger)]">{selected.error_code}</p>
                <p className="mt-0.5 text-secondary">{selected.error_detail}</p>
              </div>
            ) : null}

            {selected.status === "AWAITING_APPROVAL" ? (
              <div className="flex flex-wrap items-center gap-2 rounded-control border border-[color-mix(in_srgb,var(--warning)_35%,transparent)] p-2 text-xs">
                <span className="text-secondary">
                  Approval required ({selected.approval_reason || "policy"}). No task has run.
                </span>
                <button
                  type="button"
                  className="btn-primary !px-3 !py-1 text-xs"
                  onClick={() => void runAction("approve")}
                  disabled={busy}
                >
                  Approve plan
                </button>
                <button
                  type="button"
                  className="btn-secondary !px-3 !py-1 text-xs"
                  onClick={() => void runAction("reject")}
                  disabled={busy}
                >
                  Reject plan
                </button>
              </div>
            ) : null}

            <div className="flex flex-wrap gap-2">
              {selected.status === "READY" ? (
                <button
                  type="button"
                  className="btn-primary !px-3 !py-1 text-xs"
                  onClick={() => void runAction("execute")}
                  disabled={busy}
                >
                  Start execution
                </button>
              ) : null}
              {selected.status === "RUNNING" ? (
                <>
                  <button
                    type="button"
                    className="btn-secondary !px-3 !py-1 text-xs"
                    onClick={() => void runAction("pause")}
                    disabled={busy}
                  >
                    Pause after active tasks
                  </button>
                  <button
                    type="button"
                    className="btn-secondary !px-3 !py-1 text-xs"
                    onClick={() => void runAction("cancel")}
                    disabled={busy}
                  >
                    Cancel
                  </button>
                </>
              ) : null}
              {selected.status === "PAUSED" ? (
                <>
                  <button
                    type="button"
                    className="btn-primary !px-3 !py-1 text-xs"
                    onClick={() => void runAction("resume")}
                    disabled={busy}
                  >
                    Resume
                  </button>
                  <button
                    type="button"
                    className="btn-secondary !px-3 !py-1 text-xs"
                    onClick={() => void runAction("cancel")}
                    disabled={busy}
                  >
                    Cancel
                  </button>
                </>
              ) : null}
              {["CREATED", "PLANNING", "VALIDATING", "AWAITING_APPROVAL", "READY"].includes(selected.status) ? (
                <button
                  type="button"
                  className="btn-ghost !px-3 !py-1 text-xs"
                  onClick={() => void runAction("cancel")}
                  disabled={busy}
                >
                  Cancel workflow
                </button>
              ) : null}
            </div>

            {selected.recovery_warnings.length > 0 ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Recovery notes</h3>
                <div className="mt-1 flex flex-wrap gap-1">
                  {selected.recovery_warnings.map((item) => (
                    <span key={item} className="chip border border-subtle text-secondary">
                      {item}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}

            <dl className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-4">
              <div>
                <dt className="text-tertiary">Created</dt>
                <dd>{formatDateTime(selected.created_at)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Started</dt>
                <dd>{formatDateTime(selected.started_at)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Finished</dt>
                <dd>{formatDateTime(selected.finished_at)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Tasks</dt>
                <dd>
                  {(["PENDING", "READY", "QUEUED", "RUNNING", "RETRYING", "SUCCEEDED", "FAILED", "BLOCKED", "SKIPPED", "CANCELLED"] as const)
                    .filter((key) => (selected.task_counts?.[key] ?? 0) > 0)
                    .map((key) => `${selected.task_counts[key]} ${key.toLowerCase()}`)
                    .join(", ") || "none"}
                </dd>
              </div>
            </dl>

            {plan ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Validated plan</h3>
                <div className="mt-1 flex flex-wrap gap-1">
                  <span className="chip border border-subtle text-secondary">
                    validation {plan.validation.valid ? "passed" : "failed"}
                  </span>
                  {plan.graph.parallel_groups.map((group, index) => (
                    <span key={index} className="chip border border-subtle text-secondary">
                      wave {index + 1}: {group.join(", ")}
                    </span>
                  ))}
                  {plan.graph.has_parallel_group ? (
                    <span className="chip border border-subtle text-secondary">has parallel branch</span>
                  ) : null}
                </div>
                {selected.planner_warnings.length > 0 ? (
                  <p className="mt-1 text-[11px] text-[var(--warning)]">
                    Planner warnings: {selected.planner_warnings.join("; ")}
                  </p>
                ) : null}
                {plan.limitations.length > 0 ? (
                  <ul className="mt-1 list-disc pl-4 text-[11px] text-secondary">
                    {plan.limitations.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                ) : null}
              </div>
            ) : null}

            {tasksInOrder.length > 0 ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Tasks</h3>
                <ul className="mt-2 space-y-2">
                  {tasksInOrder.map((task) => (
                    <li key={task.id} className="rounded-control border border-subtle p-2.5">
                      <div className="flex flex-wrap items-center justify-between gap-2">
                        <span className="text-xs font-semibold text-primary">
                          {task.task_key} · {task.title}
                        </span>
                        <StatusBadge status={task.status} />
                      </div>
                      <p className="mt-1 text-[11px] text-tertiary">
                        {task.agent_id}@{task.agent_version} · {task.required ? "mandatory" : "optional"} · depends
                        on: {task.depends_on.length > 0 ? task.depends_on.join(", ") : "none"} · attempt{" "}
                        {task.attempt}
                        {task.duration_ms ? ` · ${millis(task.duration_ms)}` : ""}
                      </p>
                      {task.error_code ? (
                        <p className="mt-1 text-[11px] text-[var(--danger)]">
                          {task.error_code}
                          {task.error_detail ? ` — ${task.error_detail}` : ""}
                        </p>
                      ) : null}
                      {task.warnings.length > 0 ? (
                        <p className="mt-1 text-[11px] text-[var(--warning)]">
                          Warnings: {task.warnings.join(", ")}
                        </p>
                      ) : null}
                      <div className="mt-1 flex flex-wrap items-center gap-2 text-[11px] text-tertiary">
                        {task.started_at ? <span>started {formatDateTime(task.started_at)}</span> : null}
                        {task.finished_at ? <span>finished {formatDateTime(task.finished_at)}</span> : null}
                        {task.execution_id ? (
                          <span className="font-mono">execution {task.execution_id}</span>
                        ) : null}
                      </div>
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            {result ? (
              <div className="space-y-3">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">
                    Consolidated result
                  </h3>
                  <StatusBadge status={result.workflow_status} />
                </div>
                <p className="text-xs text-secondary">{result.reason}</p>
                <div className="flex flex-wrap gap-1 text-[11px]">
                  <span className="chip border border-subtle text-secondary">
                    mandatory complete {result.completeness.mandatory_succeeded + result.completeness.mandatory_with_warnings}/
                    {result.completeness.mandatory_total}
                  </span>
                  <span className="chip border border-subtle text-secondary">
                    optional failed {result.completeness.optional_failed}
                  </span>
                  <span className="chip border border-subtle text-secondary">
                    findings {result.counts?.findings ?? 0}
                  </span>
                  <span className="chip border border-subtle text-secondary">
                    unresolved conflicts {result.unresolved_conflicts}
                  </span>
                  {result.timing ? (
                    <span className="chip border border-subtle text-secondary">
                      task time {millis(result.timing.duration_ms)}
                    </span>
                  ) : null}
                </div>
                {result.note ? <p className="text-[11px] text-tertiary">{result.note}</p> : null}

                {result.blockers.length > 0 ? (
                  <div>
                    <h4 className="text-[11px] font-semibold text-[var(--danger)]">Blockers</h4>
                    <ul className="mt-1 space-y-1 text-[11px] text-secondary">
                      {result.blockers.map((item) => (
                        <li key={item.task_key}>
                          {item.task_key} ({item.required ? "mandatory" : "optional"}): {item.status}
                          {item.error_code ? ` · ${item.error_code}` : ""}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {result.conflicts.length > 0 ? (
                  <div>
                    <h4 className="text-[11px] font-semibold text-[var(--warning)]">
                      Unresolved conflicts ({result.conflicts.length}) — both sides preserved
                    </h4>
                    <ul className="mt-1 space-y-1 text-[11px]">
                      {result.conflicts.map((conflict, index) => (
                        <li key={index} className="rounded-control border border-subtle p-2">
                          <p className="font-medium text-primary">
                            {conflict.type} · {conflict.resolution}
                          </p>
                          <p className="text-secondary">{conflict.reason}</p>
                          {conflict.findings.map((finding, findingIndex) => (
                            <p key={findingIndex} className="mt-0.5 text-secondary">
                              {finding.agent_id} ({finding.task_key}): {finding.statement}
                            </p>
                          ))}
                        </li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                <div>
                  <h4 className="text-[11px] font-semibold uppercase tracking-wide text-tertiary">
                    Findings ({result.findings.length})
                  </h4>
                  {result.findings.length === 0 ? (
                    <p className="mt-1 text-xs text-tertiary">No finding was produced.</p>
                  ) : (
                    <ul className="mt-1 space-y-1 text-[11px]">
                      {result.findings.slice(0, 60).map((finding, index) => (
                        <li key={index} className="rounded-control border border-subtle p-2">
                          <p className="text-primary">{finding.statement}</p>
                          <p className="mt-0.5 text-tertiary">
                            {finding.agent_id} v{finding.agent_version} · {finding.task_key} · {finding.support} ·{" "}
                            {finding.kind}
                            {finding.evidence_ids.length > 0
                              ? ` · evidence ${finding.evidence_ids.join(", ")}`
                              : ""}
                            {finding.execution_id ? ` · ${finding.execution_id}` : ""}
                          </p>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                {result.limitations.length > 0 ? (
                  <div>
                    <h4 className="text-[11px] font-semibold uppercase tracking-wide text-tertiary">
                      Limitations
                    </h4>
                    <ul className="mt-1 list-disc pl-4 text-[11px] text-secondary">
                      {result.limitations.map((item) => (
                        <li key={item}>{item}</li>
                      ))}
                    </ul>
                  </div>
                ) : null}

                {result.warnings.length > 0 ? (
                  <div>
                    <h4 className="text-[11px] font-semibold uppercase tracking-wide text-tertiary">Warnings</h4>
                    <p className="mt-1 text-[11px] text-[var(--warning)]">{result.warnings.join("; ")}</p>
                  </div>
                ) : null}

                <p className="font-mono text-[10px] text-tertiary">
                  execution ids: {(result.provenance?.execution_ids ?? []).join(", ") || "none"}
                </p>
              </div>
            ) : null}

            {checkpoints.length > 0 ? (
              <details className="text-xs">
                <summary className="cursor-pointer text-secondary">
                  Checkpoints ({checkpoints.length})
                </summary>
                <ul className="mt-1 space-y-1 text-[11px]">
                  {checkpoints.map((checkpoint) => (
                    <li key={checkpoint.id} className="rounded-control border border-subtle p-2">
                      v{checkpoint.version} · {checkpoint.reason} · {formatDateTime(checkpoint.created_at)}
                      {checkpoint.corrupt ? " · unreadable" : ""}
                      {checkpoint.state?.status ? ` · ${checkpoint.state.status}` : ""}
                    </li>
                  ))}
                </ul>
              </details>
            ) : null}
          </div>
        ) : (
          <div className="flex h-full min-h-[280px] flex-col items-center justify-center gap-2 text-center text-sm text-tertiary">
            <p>No workflow selected.</p>
            <p className="text-xs">
              Submit a request or choose a workflow to inspect its plan, tasks, dependencies and result.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
