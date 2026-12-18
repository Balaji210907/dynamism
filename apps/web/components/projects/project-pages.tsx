"use client";

import Link from "next/link";
import { useCallback, useEffect, useMemo, useState } from "react";

import { ApiError, api } from "@/lib/api";
import type { ArtifactEntry, TransformationRequest } from "@/lib/deliverable-types";
import { formatDateTime } from "@/lib/format";
import type { IngestionSource, Project, Task } from "@/lib/types";

import { EmptyState, ErrorState, GapNotice, LoadingState, PageHeader } from "../empty-state";
import { ArrowRightIcon, FolderIcon, PlusIcon } from "../icons";
import { StatusBadge } from "../status-badge";
import { useToast } from "../toast";

function ProjectCard({
  project,
  taskCount,
  transformationCount,
}: {
  project: Project;
  taskCount: number;
  transformationCount: number;
}) {
  return (
    <Link
      href={`/projects/${project.id}`}
      className="panel group flex flex-col gap-3 !p-4 transition-colors hover:border-[#c9e3ff] hover:bg-[#fafcff]"
    >
      <div className="flex items-start justify-between gap-2">
        <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#edf6ff] text-[#3f7fbf]">
          <FolderIcon size={17} />
        </span>
        <ArrowRightIcon size={15} className="mt-1 text-tertiary transition-transform group-hover:translate-x-0.5" />
      </div>
      <div>
        <p className="text-[14px] font-semibold text-primary">{project.name}</p>
        <p className="mt-0.5 line-clamp-2 text-[12px] leading-relaxed text-secondary">
          {project.description || "No description"}
        </p>
      </div>
      <div className="mt-auto flex items-center gap-3 text-[11px] text-tertiary">
        <span>{taskCount} task{taskCount === 1 ? "" : "s"}</span>
        <span>·</span>
        <span>{transformationCount} transformation{transformationCount === 1 ? "" : "s"}</span>
        <span>·</span>
        <span>{project.created_at ? new Date(project.created_at).toLocaleDateString() : "—"}</span>
      </div>
    </Link>
  );
}

export function ProjectsList() {
  const { notify } = useToast();
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [transformations, setTransformations] = useState<TransformationRequest[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState("");
  const [description, setDescription] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [projectResult, taskResult, trResult] = await Promise.all([
        api.listProjects(),
        api.listTasks().catch(() => ({ items: [] })),
        api.listTransformations({ limit: 200 }).catch(() => ({ items: [] })),
      ]);
      setProjects(projectResult.items);
      setTasks(taskResult.items);
      setTransformations(trResult.items);
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Cannot reach the API.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void load();
  }, [load]);

  const create = async () => {
    if (!name.trim() || busy) return;
    setBusy(true);
    try {
      const project = await api.createProject(name.trim(), description.trim());
      setProjects((current) => [project, ...current]);
      setName("");
      setDescription("");
      notify("Project created.", "success");
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not create the project.");
    } finally {
      setBusy(false);
    }
  };

  const taskCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    tasks.forEach((task) => {
      counts[task.project_id] = (counts[task.project_id] ?? 0) + 1;
    });
    return counts;
  }, [tasks]);
  const trCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    transformations.forEach((item) => {
      counts[item.project_id] = (counts[item.project_id] ?? 0) + 1;
    });
    return counts;
  }, [transformations]);

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="PROJECTS"
        title="Projects"
        description="Projects group tasks, documents, transformation outputs and searchable knowledge."
        actions={<Link href="/transformations/new" className="btn-primary"><PlusIcon size={15} /> New transformation</Link>}
      />
      <section className="panel">
        <h2 className="panel-title">Create a project</h2>
        <div className="mt-3 grid gap-2 sm:grid-cols-[1fr_2fr_auto]">
          <input className="field mt-0" placeholder="Project name" value={name} onChange={(event) => setName(event.target.value)} maxLength={120} aria-label="Project name" />
          <input className="field mt-0" placeholder="Description (optional)" value={description} onChange={(event) => setDescription(event.target.value)} maxLength={2000} aria-label="Project description" />
          <button type="button" className="btn-primary" onClick={() => void create()} disabled={busy || !name.trim()}>
            <PlusIcon size={15} /> Create project
          </button>
        </div>
      </section>
      {error ? <ErrorState message={error} onRetry={() => void load()} /> : null}
      {loading ? <LoadingState label="Loading projects…" /> : null}
      {!loading && projects.length === 0 ? (
        <EmptyState title="No projects yet" description="Create a project above to organise documents, tasks and deliverables." />
      ) : null}
      {!loading && projects.length > 0 ? (
        <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-3">
          {projects.map((project) => (
            <ProjectCard
              key={project.id}
              project={project}
              taskCount={taskCounts[project.id] ?? 0}
              transformationCount={trCounts[project.id] ?? 0}
            />
          ))}
        </div>
      ) : null}
    </div>
  );
}

type ProjectTab = "overview" | "tasks" | "transformations" | "documents" | "outputs";

export function ProjectDetail({ projectId }: { projectId: string }) {
  const { notify } = useToast();
  const [project, setProject] = useState<Project | null>(null);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [transformations, setTransformations] = useState<TransformationRequest[]>([]);
  const [artifacts, setArtifacts] = useState<ArtifactEntry[]>([]);
  const [sources, setSources] = useState<(IngestionSource & { task_title?: string })[]>([]);
  const [rag, setRag] = useState<Record<string, unknown> | null>(null);
  const [tab, setTab] = useState<ProjectTab>("overview");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const projectResult = await api.getProject(projectId);
      setProject(projectResult);
      setError(null);
      const [taskResult, trResult, artifactResult, ragResult] = await Promise.all([
        api.listTasks(projectId).catch(() => ({ items: [] })),
        api.listTransformations({ project_id: projectId, limit: 100 }).catch(() => ({ items: [] })),
        api.listArtifacts({ project_id: projectId, limit: 100 }).catch(() => ({ items: [] })),
        api.ragStatus(projectId).catch(() => null),
      ]);
      setTasks(taskResult.items);
      setTransformations(trResult.items);
      setArtifacts(artifactResult.items);
      setRag(ragResult);
      const sourceGroups = await Promise.all(
        taskResult.items.slice(0, 20).map(async (task) => {
          const result = await api.listSources(task.id).catch(() => null);
          return (result?.items ?? []).map((source) => ({ ...source, task_title: task.title }));
        }),
      );
      setSources(sourceGroups.flat());
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load this project.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  const indexKnowledge = async (taskId?: string) => {
    setBusy(true);
    try {
      const result = await api.ragIndex({ project_id: projectId, task_id: taskId, embed: true });
      notify(
        `Indexed ${String(result.chunks_indexed ?? 0)} chunk(s) from ${String(result.sources_indexed ?? 0)} source(s).`,
        "success",
      );
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Indexing failed.", "danger");
    } finally {
      setBusy(false);
    }
  };

  if (loading && !project) return <div className="page-shell"><LoadingState label="Loading project…" /></div>;
  if (error || !project) {
    return (
      <div className="page-shell">
        <ErrorState message={error ?? "Project not found."} onRetry={() => void load()} />
        <Link href="/projects" className="btn-secondary w-fit">Back to projects</Link>
      </div>
    );
  }

  return (
    <div className="page-shell">
      <header className="rounded-[16px] border border-subtle bg-white px-5 py-4 shadow-panel">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-start sm:justify-between">
          <div className="min-w-0">
            <div className="flex items-center gap-2 text-[11px] text-tertiary">
              <Link href="/projects" className="hover:text-primary">Projects</Link>
              <span>/</span>
              <span className="font-mono">{project.id}</span>
            </div>
            <h1 className="mt-1 text-[20px] font-semibold text-primary">{project.name}</h1>
            <p className="mt-1 max-w-2xl text-[12.5px] text-secondary">{project.description || "No description"}</p>
          </div>
          <div className="flex shrink-0 flex-wrap gap-2">
            <Link href="/transformations/new" className="btn-primary text-xs">
              <PlusIcon size={14} /> New transformation
            </Link>
            <button type="button" className="btn-secondary text-xs" onClick={() => void indexKnowledge()} disabled={busy}>
              {busy ? "Indexing…" : "Index knowledge"}
            </button>
          </div>
        </div>
        <nav className="mt-4 flex gap-1 overflow-x-auto border-t border-subtle pt-3">
          {([
            ["overview", "Overview"],
            ["tasks", `Tasks (${tasks.length})`],
            ["transformations", `Transformations (${transformations.length})`],
            ["documents", `Documents (${sources.length})`],
            ["outputs", `Outputs (${artifacts.length})`],
          ] as [ProjectTab, string][]).map(([value, label]) => (
            <button
              key={value}
              type="button"
              onClick={() => setTab(value)}
              className={`shrink-0 rounded-lg px-3 py-1.5 text-[12.5px] font-medium ${
                tab === value ? "bg-[#edf6ff] text-[#24588f]" : "text-secondary hover:bg-[#f5f9ff]"
              }`}
            >
              {label}
            </button>
          ))}
        </nav>
      </header>

      {tab === "overview" ? (
        <div className="grid gap-5 xl:grid-cols-[minmax(0,1.4fr)_minmax(0,1fr)]">
          <section className="panel">
            <h2 className="panel-title">Project activity</h2>
            <div className="mt-3 grid grid-cols-2 gap-3 sm:grid-cols-4">
              {[
                ["Tasks", tasks.length],
                ["Transformations", transformations.length],
                ["Documents", sources.length],
                ["Outputs", artifacts.length],
              ].map(([label, value]) => (
                <div key={String(label)} className="rounded-xl border border-subtle bg-[#fafcff] p-3">
                  <p className="text-[11px] text-secondary">{label}</p>
                  <p className="mt-0.5 text-[20px] font-semibold text-primary">{value}</p>
                </div>
              ))}
            </div>
            <h3 className="mt-5 text-[13px] font-semibold text-primary">Recent transformations</h3>
            {transformations.length === 0 ? (
              <p className="mt-1.5 text-[12.5px] text-secondary">No transformations in this project yet.</p>
            ) : (
              <ul className="mt-2 space-y-1.5">
                {transformations.slice(0, 5).map((item) => (
                  <li key={item.id}>
                    <Link href={`/transformations/${item.id}/workspace`} className="flex items-center justify-between gap-2 rounded-lg px-2 py-2 hover:bg-[#f5f9ff]">
                      <span className="truncate text-[12.5px] font-medium text-primary">
                        {item.request_text || item.deliverable_ids.join(", ") || item.id}
                      </span>
                      <StatusBadge status={item.status} />
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </section>
          <aside className="flex flex-col gap-5">
            <section className="panel">
              <h2 className="panel-title">Project knowledge</h2>
              <p className="mt-2 text-[12.5px] text-secondary">
                {rag
                  ? `${String(rag.chunks ?? 0)} indexed chunk(s) across ${String(rag.sources ?? 0)} source(s).`
                  : "Knowledge status is unavailable."}
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                <Link href={`/projects/${projectId}/knowledge`} className="btn-soft !py-1.5 text-xs">Knowledge workspace</Link>
                <Link href={`/knowledge/playground?project=${projectId}`} className="btn-secondary !py-1.5 text-xs">Test retrieval</Link>
              </div>
            </section>
            <section className="panel">
              <h2 className="panel-title">Members and access</h2>
              <p className="mt-2 text-[12.5px] leading-relaxed text-secondary">
                Project scope and clearance come from the backend principal registry. Local installs have no user accounts.
              </p>
              <Link href="/security/access" className="link mt-2 inline-block text-xs font-medium">Open access management</Link>
            </section>
          </aside>
        </div>
      ) : null}

      {tab === "tasks" ? (
        <section className="panel">
          <h2 className="panel-title">Project tasks</h2>
          {tasks.length === 0 ? (
            <div className="mt-3"><EmptyState title="No tasks" description="Tasks are created when you start a transformation in this project." /></div>
          ) : (
            <ul className="mt-3 space-y-2">
              {tasks.map((task) => (
                <li key={task.id}>
                  <Link href={`/tasks/${task.id}`} className="flex items-center justify-between gap-3 rounded-xl border border-subtle bg-[#fafcff] px-3 py-2.5 hover:border-[#c9e3ff]">
                    <span className="min-w-0">
                      <span className="block truncate text-[13px] font-semibold text-primary">{task.title}</span>
                      <span className="mt-0.5 block text-[11px] text-tertiary">{task.inputs.length} input(s) · {formatDateTime(task.created_at)}</span>
                    </span>
                    <StatusBadge status={task.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      {tab === "transformations" ? (
        <section className="panel">
          <h2 className="panel-title">Project transformations</h2>
          {transformations.length === 0 ? (
            <EmptyState title="No transformations yet" description="Start one from Create to generate deliverables in this project." />
          ) : (
            <ul className="mt-3 space-y-2">
              {transformations.map((item) => (
                <li key={item.id} className="rounded-xl border border-subtle bg-[#fafcff] p-3">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="min-w-0">
                      <Link href={`/transformations/${item.id}/workspace`} className="block truncate text-[13px] font-semibold text-primary hover:underline">
                        {item.request_text || item.deliverable_ids.join(", ") || item.id}
                      </Link>
                      <p className="mt-0.5 text-[11px] text-tertiary">
                        {item.output_count} output(s) · {item.artifact_count} artifact(s) · {formatDateTime(item.created_at)}
                      </p>
                    </div>
                    <StatusBadge status={item.status} />
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      {tab === "documents" ? (
        <section className="panel">
          <h2 className="panel-title">Project documents</h2>
          {sources.length === 0 ? (
            <EmptyState title="No documents yet" description="Uploaded files, URLs and text inputs appear here." />
          ) : (
            <ul className="mt-3 space-y-2">
              {sources.map((source) => (
                <li key={source.id}>
                  <Link href={`/documents/${source.id}`} className="flex items-center justify-between gap-3 rounded-xl border border-subtle bg-[#fafcff] px-3 py-2.5 hover:border-[#c9e3ff]">
                    <span className="min-w-0">
                      <span className="block truncate text-[13px] font-semibold text-primary">{source.source_name}</span>
                      <span className="mt-0.5 block text-[11px] text-tertiary">
                        {source.source_type} · {source.detected_format ?? "unknown"} · task: {source.task_title ?? source.task_id}
                      </span>
                    </span>
                    <StatusBadge status={source.ingestion_status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}

      {tab === "outputs" ? (
        <section className="panel">
          <h2 className="panel-title">Project outputs</h2>
          {artifacts.length === 0 ? (
            <EmptyState title="No outputs yet" description="Generated artifacts appear after a transformation completes." />
          ) : (
            <ul className="mt-3 space-y-2">
              {artifacts.map((artifact) => (
                <li key={artifact.id}>
                  <Link href={`/outputs/${artifact.id}`} className="flex items-center justify-between gap-3 rounded-xl border border-subtle bg-[#fafcff] px-3 py-2.5 hover:border-[#c9e3ff]">
                    <span className="min-w-0">
                      <span className="block truncate text-[13px] font-semibold text-primary">{artifact.filename}</span>
                      <span className="mt-0.5 block text-[11px] text-tertiary">{artifact.format} · {artifact.deliverable_id} · v{artifact.version}</span>
                    </span>
                    <StatusBadge status={artifact.security_status || artifact.status} />
                  </Link>
                </li>
              ))}
            </ul>
          )}
        </section>
      ) : null}
      <GapNotice title="Project members">
        There is no user account system. To limit access to this project, configure the backend principal registry with project scope.
        See <Link href="/security/access" className="underline">Access management</Link>.
      </GapNotice>
    </div>
  );
}

export function ProjectKnowledge({ projectId }: { projectId: string }) {
  const { notify } = useToast();
  const [project, setProject] = useState<Project | null>(null);
  const [status, setStatus] = useState<Record<string, unknown> | null>(null);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [busy, setBusy] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const [projectResult, statusResult, taskResult] = await Promise.all([
        api.getProject(projectId),
        api.ragStatus(projectId),
        api.listTasks(projectId).catch(() => ({ items: [] })),
      ]);
      setProject(projectResult);
      setStatus(statusResult);
      setTasks(taskResult.items);
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not load project knowledge.");
    } finally {
      setLoading(false);
    }
  }, [projectId]);

  useEffect(() => {
    void load();
  }, [load]);

  const index = async (taskId?: string) => {
    setBusy(true);
    try {
      const result = await api.ragIndex({ project_id: projectId, task_id: taskId, embed: true });
      notify(`Indexed ${String(result.chunks_indexed ?? 0)} chunk(s).`, "success");
      await load();
    } catch (cause) {
      notify(cause instanceof ApiError ? cause.message : "Indexing failed.", "danger");
    } finally {
      setBusy(false);
    }
  };

  if (loading && !project) return <div className="page-shell"><LoadingState label="Loading knowledge…" /></div>;
  if (error || !project) return <div className="page-shell"><ErrorState message={error ?? "Project not found."} /><Link href="/projects" className="btn-secondary w-fit">Back</Link></div>;

  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="PROJECT KNOWLEDGE"
        title={project.name}
        description="Index project sources locally, then test retrieval. Chunks keep page, slide, sheet and section locators."
        actions={
          <>
            <button type="button" className="btn-primary" onClick={() => void index()} disabled={busy}>
              {busy ? "Indexing…" : "Index all sources"}
            </button>
            <Link href={`/knowledge/playground?project=${projectId}`} className="btn-secondary">Test retrieval</Link>
          </>
        }
      />
      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.3fr)_minmax(0,1fr)]">
        <section className="panel">
          <h2 className="panel-title">Tasks and indexing</h2>
          {tasks.length === 0 ? (
            <EmptyState title="No tasks to index" description="Add documents to a task first." />
          ) : (
            <ul className="mt-3 space-y-2">
              {tasks.map((task) => (
                <li key={task.id} className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-subtle bg-[#fafcff] px-3 py-2.5">
                  <Link href={`/tasks/${task.id}`} className="min-w-0 text-[13px] font-semibold text-primary hover:underline">
                    <span className="block truncate">{task.title}</span>
                    <span className="mt-0.5 block text-[11px] font-normal text-tertiary">{task.inputs.length} input(s) · {formatDateTime(task.created_at)}</span>
                  </Link>
                  <button type="button" className="btn-soft !py-1.5 text-xs" onClick={() => void index(task.id)} disabled={busy}>
                    Index task
                  </button>
                </li>
              ))}
            </ul>
          )}
        </section>
        <aside className="flex flex-col gap-5">
          <section className="panel">
            <h2 className="panel-title">Index status</h2>
            {status ? (
              <dl className="mt-3 grid grid-cols-2 gap-2.5">
                {[
                  ["Chunks", status.chunks],
                  ["Embedded", status.embedded_chunks],
                  ["Sources", status.sources],
                  ["Product documents", status.product_documents],
                ].map(([label, value]) => (
                  <div key={String(label)} className="rounded-xl border border-subtle bg-[#fafcff] p-2.5">
                    <dt className="text-[11px] text-secondary">{String(label)}</dt>
                    <dd className="mt-0.5 text-[18px] font-semibold text-primary">{String(value ?? 0)}</dd>
                  </div>
                ))}
              </dl>
            ) : (
              <p className="mt-2 text-[12.5px] text-secondary">No index status available.</p>
            )}
            <p className="mt-3 text-[11.5px] leading-relaxed text-tertiary">
              Retrieval uses local embeddings through the Model Router with a lexical fallback when embeddings are unavailable.
            </p>
          </section>
          <section className="panel">
            <h2 className="panel-title">Ask with citations</h2>
            <p className="mt-2 text-[12.5px] leading-relaxed text-secondary">
              Ask DYNAMISM about this project, or open the retrieval playground to inspect raw matches and citations.
            </p>
            <Link href={`/assistant?project=${projectId}`} className="btn-soft mt-3 !py-1.5 text-xs">Open assistant</Link>
          </section>
        </aside>
      </div>
    </div>
  );
}
