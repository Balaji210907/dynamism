"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { AgentEntry, AgentExecution, AgentSkillSuggestion } from "@/lib/agent-types";
import type { Project, Task } from "@/lib/types";

import { useToast } from "../toast";

const STATUS_STYLE: Record<string, string> = {
  SUCCEEDED: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  PARTIAL: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  FAILED: "border-[color-mix(in_srgb,var(--danger)_40%,transparent)] text-[var(--danger)]",
  BLOCKED: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  CANCELLED: "border-subtle text-tertiary",
  RUNNING: "border-[color-mix(in_srgb,var(--accent)_50%,transparent)] text-[var(--accent)]",
  VALIDATING: "border-[color-mix(in_srgb,var(--accent)_50%,transparent)] text-[var(--accent)]",
  QUEUED: "border-[color-mix(in_srgb,var(--accent)_50%,transparent)] text-[var(--accent)]",
  READY: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  REGISTERED: "border-subtle text-secondary",
  DISABLED: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  DEPRECATED: "border-subtle text-tertiary",
};

function isActive(status: string): boolean {
  return ["VALIDATING", "QUEUED", "RUNNING"].includes(status);
}

function millis(value: number): string {
  if (!Number.isFinite(value)) return "—";
  return value >= 1000 ? `${(value / 1000).toFixed(2)} s` : `${value.toFixed(0)} ms`;
}

export function AgentConsole() {
  const { notify } = useToast();
  const [agents, setAgents] = useState<AgentEntry[]>([]);
  const [selectedAgent, setSelectedAgent] = useState<AgentEntry | null>(null);
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [projectId, setProjectId] = useState("");
  const [taskId, setTaskId] = useState("");
  const [instruction, setInstruction] = useState(
    "Analyse the permitted evidence for this task. Keep every factual statement tied to an evidence id.",
  );
  const [focus, setFocus] = useState("");
  const [autoAdd, setAutoAdd] = useState(false);
  const [manualSkills, setManualSkills] = useState<string[]>([]);
  const [suggestions, setSuggestions] = useState<AgentSkillSuggestion[]>([]);
  const [executions, setExecutions] = useState<AgentExecution[]>([]);
  const [selectedExecution, setSelectedExecution] = useState<AgentExecution | null>(null);
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    (async () => {
      try {
        const [agentResult, projectResult] = await Promise.all([api.listAgents(), api.listProjects()]);
        if (!active) return;
        setAgents(agentResult.items);
        setProjects(projectResult.items);
        if (agentResult.items.length > 0) setSelectedAgent(agentResult.items[0]);
        if (projectResult.items.length > 0) setProjectId(projectResult.items[0].id);
        setError(null);
      } catch (cause) {
        if (active) setError(cause instanceof ApiError ? cause.message : "Could not load the agents.");
      } finally {
        if (active) setLoading(false);
      }
    })();
    return () => {
      active = false;
    };
  }, []);

  useEffect(() => {
    if (!projectId) {
      setTasks([]);
      setTaskId("");
      return;
    }
    let active = true;
    api
      .listTasks(projectId)
      .then((result) => {
        if (!active) return;
        setTasks(result.items);
        setTaskId(result.items[0]?.id ?? "");
      })
      .catch(() => {
        if (active) setTaskId("");
      });
    return () => {
      active = false;
    };
  }, [projectId]);

  const loadHistory = useCallback(async () => {
    if (!projectId) {
      setExecutions([]);
      return;
    }
    try {
      const result = await api.listAgentExecutions({
        project_id: projectId,
        task_id: taskId || undefined,
        limit: 20,
      });
      setExecutions(result.items);
      setHistoryError(null);
    } catch (cause) {
      setHistoryError(cause instanceof ApiError ? cause.message : "Could not load execution history.");
    }
  }, [projectId, taskId]);

  useEffect(() => {
    void loadHistory();
  }, [loadHistory]);

  const hasRunning = useMemo(() => executions.some((item) => isActive(item.status)), [executions]);

  useEffect(() => {
    if (!busy && !hasRunning) return;
    const timer = window.setInterval(() => {
      void loadHistory();
      if (selectedId) {
        void api
          .getAgentExecution(selectedId)
          .then((item) => setSelectedExecution(item))
          .catch(() => undefined);
      }
    }, 1500);
    return () => window.clearInterval(timer);
  }, [busy, hasRunning, selectedId, loadHistory]);

  const pickAgent = async (agentId: string) => {
    setError(null);
    setSuggestions([]);
    setManualSkills([]);
    try {
      const detail = await api.getAgent(agentId);
      setSelectedAgent(detail);
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not open this agent.", "danger");
    }
  };

  const requestSuggestions = async () => {
    if (!selectedAgent || !instruction.trim()) return;
    try {
      const result = await api.suggestAgentSkills(selectedAgent.id, {
        instruction: instruction.trim(),
        selected_skills: manualSkills,
      });
      setSuggestions(result.items);
      notify(
        result.items.length > 0
          ? `${result.items.length} skill suggestion(s). They are not activated.`
          : "No optional skill matches this instruction.",
      );
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not get suggestions.", "danger");
    }
  };

  const runAgent = async () => {
    if (!selectedAgent || !projectId || !taskId || !instruction.trim() || busy) return;
    setBusy(true);
    setSuggestions([]);
    setError(null);
    try {
      const result = await api.executeAgent(selectedAgent.id, {
        project_id: projectId,
        task_id: taskId,
        instruction: instruction.trim(),
        focus: focus.trim() || undefined,
        skills: manualSkills,
        auto_add_skills: autoAdd,
      });
      setSelectedExecution(result);
      setSelectedId(result.id);
      if (result.status === "SUCCEEDED") {
        notify(`Agent finished: ${result.status}${result.is_mock ? " (test stub runtime)" : ""}.`);
      } else {
        notify(`Agent finished: ${result.status}${result.error_code ? ` · ${result.error_code}` : ""}.`, "danger");
      }
      await loadHistory();
    } catch (cause) {
      const message = cause instanceof ApiError ? `${cause.code}: ${cause.message}` : "The agent request failed.";
      setError(message);
      notify(message, "danger");
      await loadHistory();
    } finally {
      setBusy(false);
    }
  };

  const cancelSelected = async () => {
    if (!selectedExecution || !isActive(selectedExecution.status)) return;
    try {
      const updated = await api.cancelAgentExecution(selectedExecution.id);
      setSelectedExecution(updated);
      notify(`Execution ${updated.status.toLowerCase()}.`);
      await loadHistory();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Cancellation was refused.", "danger");
    }
  };

  const openExecution = async (executionId: string) => {
    try {
      const detail = await api.getAgentExecution(executionId);
      setSelectedExecution(detail);
      setSelectedId(detail.id);
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not load this execution.", "danger");
    }
  };

  const toggleManualSkill = (skillId: string) => {
    setManualSkills((current) =>
      current.includes(skillId) ? current.filter((item) => item !== skillId) : [...current, skillId],
    );
  };

  if (loading) {
    return <p className="text-sm text-secondary">Reading the agent registry…</p>;
  }

  return (
    <div className="grid gap-4 xl:grid-cols-[1.1fr_0.9fr]">
      <div className="space-y-4">
        <section className="card p-4">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="panel-title">Registered agents</h2>
              <p className="text-xs text-secondary">
                Each agent is a versioned contract. Only READY agents execute, and every model call goes
                through the local Model Router.
              </p>
            </div>
            <span className="chip border border-subtle text-tertiary">{agents.length} agents</span>
          </div>
          {error ? <p className="mt-2 text-xs text-[var(--danger)]">{error}</p> : null}
          <div className="mt-3 grid gap-2 sm:grid-cols-2">
            {agents.map((agent) => (
              <button
                key={agent.id}
                type="button"
                onClick={() => void pickAgent(agent.id)}
                className={`rounded-card border p-3 text-left transition-colors ${
                  selectedAgent?.id === agent.id
                    ? "border-[var(--accent)] bg-[var(--accent-subtle)]"
                    : "border-subtle hover:bg-[var(--bg-canvas)]"
                }`}
              >
                <div className="flex items-start justify-between gap-2">
                  <p className="text-sm font-semibold text-primary">{agent.name}</p>
                  <span className={`chip border ${STATUS_STYLE[agent.state] ?? "border-subtle text-tertiary"}`}>
                    {agent.state}
                  </span>
                </div>
                <p className="mt-1 text-[11px] text-tertiary">
                  {agent.id} · v{agent.version} · {agent.family}
                </p>
                <p className="mt-1 line-clamp-2 text-xs text-secondary">{agent.purpose}</p>
              </button>
            ))}
          </div>
        </section>

        {selectedAgent ? (
          <>
            <section className="card p-4">
              <div className="flex flex-wrap items-start justify-between gap-2">
                <div>
                  <p className="eyebrow">AGENT CONTRACT</p>
                  <h2 className="panel-title">{selectedAgent.name}</h2>
                  <p className="text-[11px] text-tertiary">
                    {selectedAgent.id} · v{selectedAgent.version} · {selectedAgent.family} · {selectedAgent.maintainer}
                  </p>
                </div>
                <span className={`chip border ${STATUS_STYLE[selectedAgent.state] ?? "border-subtle text-tertiary"}`}>
                  {selectedAgent.state}
                </span>
              </div>
              <p className="mt-2 text-sm text-secondary">{selectedAgent.purpose}</p>
              <div className="mt-3 grid gap-3 text-xs sm:grid-cols-2">
                <div>
                  <h3 className="font-semibold text-primary">Use cases</h3>
                  <ul className="mt-1 list-disc pl-4 text-secondary">
                    {selectedAgent.use_cases.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
                <div>
                  <h3 className="font-semibold text-primary">Limitations</h3>
                  <ul className="mt-1 list-disc pl-4 text-secondary">
                    {selectedAgent.limitations.map((item) => (
                      <li key={item}>{item}</li>
                    ))}
                  </ul>
                </div>
              </div>
              <div className="mt-3 flex flex-wrap gap-1">
                <span className="chip border border-subtle text-secondary">
                  router capability: {selectedAgent.model_requirements.capability}
                </span>
                <span className="chip border border-subtle text-secondary">
                  context: {selectedAgent.context_permissions.allowed_classifications.join(", ")}
                </span>
                <span className="chip border border-subtle text-secondary">
                  max {selectedAgent.context_permissions.max_evidence_items} evidence items
                </span>
                <span className="chip border border-subtle text-secondary">
                  wall clock ≤ {selectedAgent.limits.max_wall_clock_s} s
                </span>
                <span className="chip border border-subtle text-secondary">
                  citations {selectedAgent.quality.require_citations ? "required" : "optional"}
                </span>
                {selectedAgent.tools.map((tool) => (
                  <span key={tool} className="chip border border-subtle text-secondary">
                    tool: {tool}
                  </span>
                ))}
              </div>
              <details className="mt-3 text-xs">
                <summary className="cursor-pointer text-secondary">Input contract</summary>
                <pre className="mt-2 overflow-x-auto rounded-control bg-[var(--bg-canvas)] p-2 text-[11px]">
                  {JSON.stringify(selectedAgent.input_schema, null, 2)}
                </pre>
              </details>
              <details className="mt-2 text-xs">
                <summary className="cursor-pointer text-secondary">Output contract</summary>
                <pre className="mt-2 overflow-x-auto rounded-control bg-[var(--bg-canvas)] p-2 text-[11px]">
                  {JSON.stringify(selectedAgent.output_schema, null, 2)}
                </pre>
              </details>
            </section>

            <section className="card p-4">
              <h2 className="panel-title">Invoke this agent</h2>
              <p className="text-xs text-secondary">
                One task, one agent. The runtime retrieves only permitted evidence. Skills marked required
                always run; optional skills run only when you choose them, auto-add is on for suggested ones,
                or you write an explicit @skill-id mention.
              </p>
              {projects.length === 0 ? (
                <p className="mt-3 text-sm text-tertiary">
                  No project yet. <Link href="/tasks/new" className="text-[var(--accent)]">Create a task</Link>{" "}
                  before running an agent.
                </p>
              ) : (
                <div className="mt-3 space-y-3">
                  <div className="grid gap-3 sm:grid-cols-2">
                    <div>
                      <label className="label" htmlFor="agent-project">
                        Project
                      </label>
                      <select
                        id="agent-project"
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
                      <label className="label" htmlFor="agent-task">
                        Task
                      </label>
                      <select
                        id="agent-task"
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
                    <label className="label" htmlFor="agent-instruction">
                      Instruction (trusted, from you)
                    </label>
                    <textarea
                      id="agent-instruction"
                      className="field mt-1 min-h-[92px]"
                      value={instruction}
                      maxLength={8000}
                      onChange={(event) => setInstruction(event.target.value)}
                    />
                    <p className="mt-1 text-[11px] text-tertiary">
                      Use an explicit mention such as @claims.retrieval to request a compatible skill.
                    </p>
                  </div>
                  <div>
                    <label className="label" htmlFor="agent-focus">
                      Focus (optional)
                    </label>
                    <input
                      id="agent-focus"
                      className="field mt-1"
                      value={focus}
                      maxLength={500}
                      onChange={(event) => setFocus(event.target.value)}
                      placeholder="For example: focus on revenue figures"
                    />
                  </div>
                  <div>
                    <p className="label">Required skills (always run)</p>
                    <div className="mt-1 flex flex-wrap gap-1">
                      {selectedAgent.skills.required.map((skillId) => (
                        <span key={skillId} className="chip border border-subtle text-secondary">
                          {skillId}
                          {selectedAgent.skill_details?.find((item) => item.id === skillId)?.state === "ACTIVE"
                            ? ""
                            : " · unavailable"}
                        </span>
                      ))}
                    </div>
                  </div>
                  {selectedAgent.skills.optional.length > 0 ? (
                    <div>
                      <p className="label">Optional skills (manual selection)</p>
                      <div className="mt-1 flex flex-wrap gap-2">
                        {selectedAgent.skills.optional.map((skillId) => (
                          <label key={skillId} className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
                            <input
                              type="checkbox"
                              checked={manualSkills.includes(skillId)}
                              onChange={() => toggleManualSkill(skillId)}
                            />
                            {skillId}
                          </label>
                        ))}
                      </div>
                    </div>
                  ) : null}
                  <div className="flex flex-wrap items-center gap-3">
                    <label className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
                      <input type="checkbox" checked={autoAdd} onChange={(event) => setAutoAdd(event.target.checked)} />
                      Auto-add compatible suggested skills
                    </label>
                    <button
                      type="button"
                      className="btn-ghost"
                      onClick={() => void requestSuggestions()}
                      disabled={!instruction.trim() || busy}
                    >
                      Suggest skills
                    </button>
                  </div>
                  {suggestions.length > 0 ? (
                    <div className="rounded-control border border-subtle p-2">
                      <p className="text-[11px] font-medium text-secondary">
                        Suggestions only — these skills are NOT activated.
                      </p>
                      <ul className="mt-1 space-y-1">
                        {suggestions.map((item) => (
                          <li key={item.skill_id} className="flex flex-wrap items-center justify-between gap-2 text-xs">
                            <span>
                              <span className="font-medium">{item.name}</span> — {item.reason}
                            </span>
                            <button
                              type="button"
                              className="btn-ghost !px-2 !py-1 text-xs"
                              onClick={() => {
                                toggleManualSkill(item.skill_id);
                                setSuggestions((current) => current.filter((row) => row.skill_id !== item.skill_id));
                              }}
                            >
                              Select skill
                            </button>
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : null}
                  <div className="flex flex-wrap items-center gap-2">
                    <button
                      type="button"
                      className="btn-primary"
                      onClick={() => void runAgent()}
                      disabled={busy || !selectedAgent.can_execute || !projectId || !taskId || !instruction.trim()}
                    >
                      {busy ? "Running agent…" : "Run agent"}
                    </button>
                    {!selectedAgent.can_execute ? (
                      <span className="text-xs text-[var(--warning)]">
                        This agent is not ready. Enable its required skills in the Skills Library first.
                      </span>
                    ) : null}
                  </div>
                  {busy ? (
                    <p className="text-xs text-secondary">
                      Request in progress. The backend status is shown when it finishes; nothing is simulated.
                    </p>
                  ) : null}
                </div>
              )}
            </section>
          </>
        ) : null}

        <section className="card p-4">
          <div className="flex items-center justify-between">
            <h2 className="panel-title">Execution history</h2>
            <button type="button" className="btn-ghost !py-1 text-xs" onClick={() => void loadHistory()}>
              Refresh
            </button>
          </div>
          <p className="text-xs text-secondary">
            Records for the selected project{taskId ? " and task" : ""}. They keep metadata and validated output,
            not prompts or source copies.
          </p>
          {historyError ? <p className="mt-2 text-xs text-[var(--danger)]">{historyError}</p> : null}
          {executions.length === 0 ? (
            <p className="mt-3 text-sm text-tertiary">No execution recorded for this selection.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {executions.map((row) => (
                <li key={row.id}>
                  <button
                    type="button"
                    onClick={() => void openExecution(row.id)}
                    className={`w-full rounded-card border p-2.5 text-left ${
                      selectedId === row.id
                        ? "border-[var(--accent)] bg-[var(--accent-subtle)]"
                        : "border-subtle hover:bg-[var(--bg-canvas)]"
                    }`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-medium text-primary">
                        {row.agent_id} <span className="text-tertiary">v{row.agent_version}</span>
                      </span>
                      <span className={`chip border ${STATUS_STYLE[row.status] ?? "border-subtle text-tertiary"}`}>
                        {row.status}
                      </span>
                    </div>
                    <p className="mt-1 text-[11px] text-tertiary">
                      {row.id} · {row.created_at ? new Date(row.created_at).toLocaleString() : ""} ·{" "}
                      {millis(row.duration_ms)}
                      {row.is_mock ? " · test stub runtime" : ""}
                      {row.error_code ? ` · ${row.error_code}` : ""}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card p-4">
        {selectedExecution ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="eyebrow">EXECUTION</p>
                <h2 className="panel-title">{selectedExecution.agent_id}</h2>
                <p className="text-[11px] text-tertiary">
                  {selectedExecution.id} · v{selectedExecution.agent_version} · {selectedExecution.family}
                </p>
              </div>
              <span className={`chip border ${STATUS_STYLE[selectedExecution.status] ?? "border-subtle text-tertiary"}`}>
                {selectedExecution.status}
              </span>
            </div>
            <div className="flex flex-wrap gap-1">
              <span className="chip border border-subtle text-secondary">project {selectedExecution.project_id}</span>
              <span className="chip border border-subtle text-secondary">task {selectedExecution.task_id}</span>
              {selectedExecution.is_mock ? (
                <span className="chip border border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]">
                  test stub runtime — not real AI
                </span>
              ) : (
                <span className="chip border border-subtle text-secondary">local model runtime</span>
              )}
              {isActive(selectedExecution.status) ? (
                <button type="button" className="btn-ghost !px-2 !py-0.5 text-xs" onClick={() => void cancelSelected()}>
                  Cancel execution
                </button>
              ) : null}
            </div>
            {selectedExecution.error_code || selectedExecution.error_detail ? (
              <div className="rounded-control border border-[color-mix(in_srgb,var(--danger)_35%,transparent)] p-2 text-xs">
                <p className="font-semibold text-[var(--danger)]">{selectedExecution.error_code}</p>
                <p className="mt-0.5 text-secondary">{selectedExecution.error_detail}</p>
              </div>
            ) : null}
            {selectedExecution.warnings.length > 0 ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Warnings</h3>
                <div className="mt-1 flex flex-wrap gap-1">
                  {selectedExecution.warnings.map((warning) => (
                    <span
                      key={warning}
                      className="chip border border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]"
                    >
                      {warning}
                    </span>
                  ))}
                </div>
              </div>
            ) : null}

            <dl className="grid grid-cols-2 gap-2 text-xs sm:grid-cols-3">
              <div>
                <dt className="text-tertiary">Total</dt>
                <dd>{millis(selectedExecution.duration_ms)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Context</dt>
                <dd>{millis(selectedExecution.context_ms)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Tools</dt>
                <dd>{millis(selectedExecution.tool_ms)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Skills</dt>
                <dd>{millis(selectedExecution.skill_ms)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Model</dt>
                <dd>{millis(selectedExecution.model_ms)}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Context size</dt>
                <dd>
                  {selectedExecution.context.evidence_count ?? 0} evidence · {selectedExecution.context.claims_count ?? 0}{" "}
                  claims
                </dd>
              </div>
            </dl>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Selected skills</h3>
              <ul className="mt-1 space-y-1 text-xs">
                {selectedExecution.skills.map((skill) => (
                  <li key={skill.id} className="flex flex-wrap items-center gap-1">
                    <span className="font-medium">{skill.id}</span>
                    <span className="text-tertiary">v{skill.version}</span>
                    <span className="chip border border-subtle text-secondary">{skill.activation}</span>
                    <span className="text-tertiary">{skill.reason}</span>
                  </li>
                ))}
              </ul>
            </div>

            {selectedExecution.suggestions.length > 0 ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">
                  Suggestions (not activated)
                </h3>
                <ul className="mt-1 space-y-1 text-xs text-secondary">
                  {selectedExecution.suggestions.map((item) => (
                    <li key={item.skill_id}>
                      {item.skill_id}: {item.reason}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Validation</h3>
              <p className="mt-1 text-xs text-secondary">
                Schema: {selectedExecution.validation.schema_valid ? "passed" : selectedExecution.validation.schema_valid === false ? "failed" : "not recorded"}
                {" · "}Citations:{" "}
                {selectedExecution.validation.citation_valid ? "passed" : selectedExecution.validation.citation_valid === false ? "failed" : "not recorded"}
              </p>
              {selectedExecution.validation.citations?.length ? (
                <ul className="mt-1 space-y-1 text-[11px] text-tertiary">
                  {selectedExecution.validation.citations.map((citation) => (
                    <li key={`${citation.evidence_id}-${citation.source_id}`} className="font-mono">
                      {citation.evidence_id} ← source {citation.source_id}
                      {citation.classification ? ` (${citation.classification})` : ""}
                    </li>
                  ))}
                </ul>
              ) : null}
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Tool activity</h3>
              {selectedExecution.tool_calls.length === 0 ? (
                <p className="mt-1 text-xs text-tertiary">No tool was called.</p>
              ) : (
                <ul className="mt-1 space-y-1 text-xs">
                  {selectedExecution.tool_calls.map((call) => (
                    <li key={call.tool_call_id} className="rounded-control border border-subtle p-2">
                      <span className="font-medium">{call.tool_id}</span> · by {call.skill_id} · {call.result_count} row
                      {call.result_count === 1 ? "" : "s"} · read-only
                    </li>
                  ))}
                </ul>
              )}
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Model Router activity</h3>
              {selectedExecution.model_calls.length === 0 ? (
                <p className="mt-1 text-xs text-tertiary">No model call was made.</p>
              ) : (
                <ul className="mt-1 space-y-1 text-xs">
                  {selectedExecution.model_calls.map((call) => (
                    <li key={`${call.request_id}-${call.attempt}`} className="rounded-control border border-subtle p-2">
                      <div className="flex flex-wrap justify-between gap-2">
                        <span className="font-medium">
                          {call.model_id ?? "no model"} · {call.capability} · attempt {call.attempt}
                        </span>
                        <span className={call.status === "ok" ? "text-[var(--success)]" : "text-[var(--warning)]"}>
                          {call.status}
                          {call.error_code ? ` (${call.error_code})` : ""}
                        </span>
                      </div>
                      <p className="mt-0.5 text-[11px] text-tertiary">
                        skill {call.skill_id} v{call.skill_version} · {call.duration_ms === undefined ? "—" : millis(call.duration_ms)} ·{" "}
                        {call.prompt_chars} prompt chars · sha256 {call.prompt_sha256.slice(0, 12)}…
                        {call.is_mock ? " · stub runtime" : ""}
                      </p>
                    </li>
                  ))}
                </ul>
              )}
            </div>

            {selectedExecution.context.security_findings?.length ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Context warnings</h3>
                <ul className="mt-1 text-xs text-[var(--warning)]">
                  {selectedExecution.context.security_findings.map((item) => (
                    <li key={`${item.code}-${item.evidence_id ?? ""}`}>
                      {item.code} · {item.evidence_id ?? ""}
                    </li>
                  ))}
                </ul>
              </div>
            ) : null}

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Structured result</h3>
              {selectedExecution.output ? (
                <pre className="mt-1 max-h-[360px] overflow-auto rounded-control bg-[var(--bg-canvas)] p-2 text-[11px]">
                  {JSON.stringify(selectedExecution.output, null, 2)}
                </pre>
              ) : (
                <p className="mt-1 text-xs text-tertiary">
                  No validated output exists. The execution did not complete its contract.
                </p>
              )}
            </div>
            {selectedExecution.output_sha256 ? (
              <p className="font-mono text-[10px] text-tertiary">output sha256 {selectedExecution.output_sha256}</p>
            ) : null}
          </div>
        ) : (
          <div className="flex h-full min-h-[280px] flex-col items-center justify-center gap-2 text-center text-sm text-tertiary">
            <p>No execution selected.</p>
            <p className="text-xs">
              Run an agent or choose a history record to inspect its real status, skills, tools, model calls and output.
            </p>
          </div>
        )}
      </section>
    </div>
  );
}
