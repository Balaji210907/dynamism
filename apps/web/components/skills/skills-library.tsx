"use client";

import { useCallback, useEffect, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { SkillEntry } from "@/lib/agent-types";

import { useToast } from "../toast";

const STATE_STYLE: Record<string, string> = {
  ACTIVE: "border-[color-mix(in_srgb,var(--success)_40%,transparent)] text-[var(--success)]",
  DISABLED: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  QUARANTINED: "border-[color-mix(in_srgb,var(--warning)_40%,transparent)] text-[var(--warning)]",
  REGISTERED: "border-subtle text-secondary",
  DEPRECATED: "border-subtle text-tertiary",
  REJECTED: "border-[color-mix(in_srgb,var(--danger)_40%,transparent)] text-[var(--danger)]",
};

export function SkillsLibrary() {
  const { notify } = useToast();
  const [skills, setSkills] = useState<SkillEntry[]>([]);
  const [detail, setDetail] = useState<SkillEntry | null>(null);
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("");
  const [stateFilter, setStateFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [busy, setBusy] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    try {
      const result = await api.listSkills({
        q: query.trim() || undefined,
        category: category || undefined,
        state: stateFilter || undefined,
      });
      setSkills(result.items);
      setError(null);
      if (detail) {
        const refreshed = await api.getSkill(detail.id).catch(() => null);
        if (refreshed) setDetail(refreshed);
      }
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load the Skills Library.");
    } finally {
      setLoading(false);
    }
  }, [query, category, stateFilter, detail]);

  useEffect(() => {
    void load();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [query, category, stateFilter]);

  const open = async (skillId: string) => {
    try {
      setDetail(await api.getSkill(skillId));
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Could not inspect this skill.", "danger");
    }
  };

  const toggle = async (skill: SkillEntry) => {
    setBusy(skill.id);
    try {
      const result = await api.setSkillEnabled(skill.id, !skill.enabled);
      notify(`${result.skill.name} is now ${result.skill.status.toLowerCase()}.`);
      const refreshed = await api.getSkill(skill.id);
      setDetail(refreshed);
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "The skill state change was refused.", "danger");
    } finally {
      setBusy(null);
    }
  };

  const categories = Array.from(new Set(skills.map((item) => item.category))).sort();

  return (
    <div className="grid gap-4 lg:grid-cols-[1.15fr_0.85fr]">
      <div className="space-y-4">
        <section className="card p-4">
          <div className="flex flex-wrap items-end gap-3">
            <div className="min-w-[200px] flex-1">
              <label className="label" htmlFor="skill-search">
                Search skills
              </label>
              <input
                id="skill-search"
                className="field mt-1"
                value={query}
                onChange={(event) => setQuery(event.target.value)}
                placeholder="Name, id, description or alias…"
              />
            </div>
            <div>
              <label className="label" htmlFor="skill-category">
                Category
              </label>
              <select
                id="skill-category"
                className="field mt-1"
                value={category}
                onChange={(event) => setCategory(event.target.value)}
              >
                <option value="">All</option>
                {categories.map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="label" htmlFor="skill-state">
                State
              </label>
              <select
                id="skill-state"
                className="field mt-1"
                value={stateFilter}
                onChange={(event) => setStateFilter(event.target.value)}
              >
                <option value="">All</option>
                {["ACTIVE", "DISABLED", "QUARANTINED", "REGISTERED", "DEPRECATED", "REJECTED"].map((item) => (
                  <option key={item} value={item}>
                    {item}
                  </option>
                ))}
              </select>
            </div>
          </div>
          <p className="mt-2 text-xs text-secondary">
            Only ACTIVE skills can execute. External skills stay quarantined until they are reviewed and
            sandboxed. Suggestions never activate a skill on their own.
          </p>
          {error ? <p className="mt-2 text-xs text-[var(--danger)]">{error}</p> : null}
        </section>

        <section className="card p-4">
          <div className="flex items-center justify-between">
            <h2 className="panel-title">Registered skills</h2>
            <span className="text-xs text-tertiary">{skills.length} shown</span>
          </div>
          {loading ? (
            <p className="mt-3 text-sm text-tertiary">Loading skills…</p>
          ) : skills.length === 0 ? (
            <p className="mt-3 text-sm text-tertiary">No skill matches these filters.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {skills.map((skill) => (
                <li key={skill.id}>
                  <button
                    type="button"
                    onClick={() => void open(skill.id)}
                    className={`w-full rounded-card border p-3 text-left transition-colors ${
                      detail?.id === skill.id
                        ? "border-[var(--accent)] bg-[var(--accent-subtle)]"
                        : "border-subtle hover:bg-[var(--bg-canvas)]"
                    }`}
                  >
                    <div className="flex flex-wrap items-start justify-between gap-2">
                      <div>
                        <p className="text-sm font-semibold text-primary">{skill.name}</p>
                        <p className="text-[11px] text-tertiary">
                          {skill.id} · v{skill.version} · {skill.category} · {skill.implementation}
                        </p>
                      </div>
                      <span className={`chip border ${STATE_STYLE[skill.status] ?? "border-subtle text-tertiary"}`}>
                        {skill.status}
                      </span>
                    </div>
                    <p className="mt-2 text-xs text-secondary">{skill.description}</p>
                    <p className="mt-1 text-[11px] text-tertiary">
                      {skill.origin} · {skill.licence} · {skill.usage.executions} execution
                      {skill.usage.executions === 1 ? "" : "s"}
                    </p>
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
      </div>

      <section className="card p-4">
        {detail ? (
          <div className="space-y-4">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <p className="eyebrow">SKILL</p>
                <h2 className="text-lg font-semibold text-primary">{detail.name}</h2>
                <p className="text-[11px] text-tertiary">
                  {detail.id} · v{detail.version} · {detail.implementation} · {detail.category}
                </p>
              </div>
              <span className={`chip border ${STATE_STYLE[detail.status] ?? "border-subtle text-tertiary"}`}>
                {detail.status}
              </span>
            </div>
            <p className="text-sm text-secondary">{detail.purpose}</p>
            <p className="text-xs text-tertiary">{detail.state_reason}</p>
            {detail.status === "ACTIVE" || detail.status === "DISABLED" ? (
              <button
                type="button"
                className={detail.enabled ? "btn-ghost" : "btn-secondary"}
                onClick={() => void toggle(detail)}
                disabled={busy === detail.id}
              >
                {detail.enabled ? "Disable skill" : "Enable skill"}
              </button>
            ) : (
              <p className="text-xs text-[var(--warning)]">This skill cannot be enabled from the UI in its current state.</p>
            )}

            <dl className="grid grid-cols-2 gap-2 text-xs">
              <div>
                <dt className="text-tertiary">Origin</dt>
                <dd>{detail.origin}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Licence</dt>
                <dd>{detail.licence}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Maintainer</dt>
                <dd>{detail.maintainer}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Usage</dt>
                <dd>
                  {detail.usage.executions} execution{detail.usage.executions === 1 ? "" : "s"}
                  {detail.usage.versions?.length ? ` · ${detail.usage.versions.join(", ")}` : ""}
                </dd>
              </div>
              <div>
                <dt className="text-tertiary">Provenance</dt>
                <dd>{detail.provenance.approval_status} · licence review {detail.provenance.licence_review}</dd>
              </div>
              <div>
                <dt className="text-tertiary">Validation</dt>
                <dd>
                  {detail.validation.declared_tests} declared test{detail.validation.declared_tests === 1 ? "" : "s"}
                </dd>
              </div>
            </dl>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Compatibility</h3>
              <div className="mt-1 flex flex-wrap gap-1">
                {detail.compatible_agents.map((agent) => (
                  <span key={agent} className="chip border border-subtle text-secondary">
                    {agent}
                  </span>
                ))}
              </div>
              {detail.compatible_agent_details?.length ? (
                <p className="mt-1 text-[11px] text-tertiary">
                  {detail.compatible_agent_details.map((agent) => `${agent.name} (${agent.state})`).join(", ")}
                </p>
              ) : null}
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Permissions</h3>
              <dl className="mt-1 grid grid-cols-2 gap-1 text-[11px]">
                <div>
                  <dt className="text-tertiary">Data access</dt>
                  <dd>{detail.permissions.data_access ? String(detail.permissions.data_access) : "—"}</dd>
                </div>
                <div>
                  <dt className="text-tertiary">Tools</dt>
                  <dd>{detail.permissions.tool_allowlist ? String(detail.permissions.tool_allowlist) : "none"}</dd>
                </div>
                <div>
                  <dt className="text-tertiary">Write access</dt>
                  <dd>{String(detail.permissions.write_access)}</dd>
                </div>
                <div>
                  <dt className="text-tertiary">Network / filesystem</dt>
                  <dd>
                    {String(detail.permissions.external_network_access)} / {String(detail.permissions.filesystem_access)}
                  </dd>
                </div>
              </dl>
            </div>

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Dependencies</h3>
              <p className="mt-1 text-xs text-secondary">
                Capabilities: {detail.requires.capabilities.join(", ") || "none"} · Tools:{" "}
                {detail.requires.tools.join(", ") || "none"} · Skills: {detail.requires.skills.join(", ") || "none"}
              </p>
            </div>

            {detail.activation.auto_detect ? (
              <div>
                <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Auto-suggestion keywords</h3>
                <p className="mt-1 text-xs text-secondary">{detail.activation.keywords.join(", ")}</p>
              </div>
            ) : null}

            <div>
              <h3 className="text-xs font-semibold uppercase tracking-wide text-tertiary">Declared tests</h3>
              <ul className="mt-1 list-disc pl-4 text-[11px] text-secondary">
                {detail.tests.map((test) => (
                  <li key={test} className="font-mono">
                    {test}
                  </li>
                ))}
              </ul>
            </div>

            <details className="text-xs">
              <summary className="cursor-pointer text-secondary">Input contract</summary>
              <pre className="mt-2 overflow-x-auto rounded-control bg-[var(--bg-canvas)] p-2 text-[11px]">
                {JSON.stringify(detail.input_schema, null, 2)}
              </pre>
            </details>
            <details className="text-xs">
              <summary className="cursor-pointer text-secondary">Output contract</summary>
              <pre className="mt-2 overflow-x-auto rounded-control bg-[var(--bg-canvas)] p-2 text-[11px]">
                {JSON.stringify(detail.output_schema, null, 2)}
              </pre>
            </details>
          </div>
        ) : (
          <div className="flex h-full min-h-[240px] items-center justify-center text-sm text-tertiary">
            Select a skill to inspect its manifest, permissions and validation.
          </div>
        )}
      </section>
    </div>
  );
}
