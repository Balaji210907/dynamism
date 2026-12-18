"use client";

import Link from "next/link";
import { useEffect, useMemo, useState } from "react";

import { api } from "@/lib/api";
import type { ArtifactEntry, TransformationRequest } from "@/lib/deliverable-types";
import type { ReviewQueueItem } from "@/lib/review-types";
import type { Health, ModelsResponse, Project, Task } from "@/lib/types";

import { useAskDynamism } from "../assistant/ask-dynamism";
import { PageHeader, EmptyState } from "../empty-state";
import {
  ArrowRightIcon,
  BoltIcon,
  CheckSealIcon,
  CpuIcon,
  FileTextIcon,
  FolderIcon,
  PlusIcon,
  ShieldIcon,
  SparklesIcon,
  UploadIcon,
} from "../icons";
import { StatusBadge } from "../status-badge";

function formatDateTime(value: string | null | undefined): string {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleString();
}

function transformationHref(item: TransformationRequest): string {
  return `/transformations/${item.id}/workspace`;
}

export function HomeDashboard() {
  const { setOpen } = useAskDynamism();
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [transformations, setTransformations] = useState<TransformationRequest[]>([]);
  const [outputs, setOutputs] = useState<ArtifactEntry[]>([]);
  const [outputCount, setOutputCount] = useState<number | null>(null);
  const [reviews, setReviews] = useState<ReviewQueueItem[]>([]);
  const [reviewCount, setReviewCount] = useState<number | null>(null);
  const [health, setHealth] = useState<Health | null>(null);
  const [models, setModels] = useState<ModelsResponse | null>(null);
  const [offline, setOffline] = useState(false);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      const results = await Promise.allSettled([
        api.listProjects(),
        api.listTasks(),
        api.listTransformations({ limit: 8 }),
        api.listArtifacts({ limit: 6 }),
        api.reviewQueue({ status: "AWAITING_HUMAN_REVIEW", limit: 5 }),
        api.health(),
        api.listModels(),
      ]);
      if (!active) return;
      const [p, t, tr, a, r, h, m] = results;
      if (p.status === "fulfilled") setProjects(p.value.items);
      if (t.status === "fulfilled") setTasks(t.value.items);
      if (tr.status === "fulfilled") setTransformations(tr.value.items);
      if (a.status === "fulfilled") {
        setOutputs(a.value.items);
        setOutputCount(a.value.count);
      }
      if (r.status === "fulfilled") {
        setReviews(r.value.items);
        setReviewCount(r.value.count);
      }
      if (h.status === "fulfilled") setHealth(h.value);
      if (m.status === "fulfilled") setModels(m.value);
      setOffline(results.slice(0, 3).every((item) => item.status === "rejected"));
      setLoading(false);
    };
    void load();
    const timer = window.setInterval(load, 20000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const readyModels = useMemo(
    () => (models?.models ?? []).filter((model) => model.enabled && ["AVAILABLE", "READY", "BUSY"].includes(model.state)),
    [models],
  );
  const activeTransformations = transformations.filter((item) => !["COMPLETED", "PARTIAL", "FAILED", "CANCELLED"].includes(item.status));
  const emptyWorkspace = !loading && projects.length === 0 && tasks.length === 0;

  return (
    <div className="page-shell">
      <div className="relative overflow-hidden rounded-[18px] border border-[#d9ecff] bg-gradient-to-br from-[#ffffff] via-[#f8fbff] to-[#edf6ff] px-5 py-6 shadow-panel sm:px-7 sm:py-7">
        <div className="soft-grid pointer-events-none absolute inset-y-0 right-0 hidden w-1/2 opacity-60 lg:block" />
        <div className="relative flex flex-col gap-5 lg:flex-row lg:items-center lg:justify-between">
          <div className="max-w-2xl">
            <p className="eyebrow">YOUR WORKSPACE</p>
            <h1 className="mt-1.5 text-[26px] font-semibold tracking-[-0.02em] text-primary sm:text-[30px]">
              Turn source material into trusted deliverables.
            </h1>
            <p className="mt-2 max-w-xl text-[13.5px] leading-relaxed text-secondary">
              Upload documents, add URLs or describe the goal. DYNAMISM prepares the sources, builds evidence
              and creates reviewable outputs with local AI only.
            </p>
            <div className="mt-4 flex flex-wrap items-center gap-2">
              <Link href="/transformations/new" className="btn-primary !px-4 !py-2.5">
                <PlusIcon size={16} />
                Create a transformation
              </Link>
              <button type="button" className="btn-secondary !px-4 !py-2.5" onClick={() => setOpen(true)}>
                <SparklesIcon size={16} />
                Ask DYNAMISM
              </button>
            </div>
          </div>
          <div className="grid shrink-0 grid-cols-2 gap-2.5 sm:grid-cols-4 lg:grid-cols-2">
            {[
              { label: "Projects", value: projects.length, icon: FolderIcon, href: "/projects" },
              { label: "Awaiting review", value: reviewCount ?? 0, icon: CheckSealIcon, href: "/review" },
              { label: "Generated outputs", value: outputCount ?? 0, icon: FileTextIcon, href: "/outputs" },
              { label: "Local models ready", value: readyModels.length, icon: CpuIcon, href: "/models" },
            ].map((stat) => {
              const Icon = stat.icon;
              return (
                <Link
                  key={stat.label}
                  href={stat.href}
                  className="min-w-[130px] rounded-xl border border-[#e1eaf4] bg-white/90 px-3.5 py-3 transition-colors hover:border-[#c9e3ff] hover:bg-white"
                >
                  <span className="flex items-center gap-1.5 text-[11px] font-medium text-secondary">
                    <Icon size={13} className="text-[#5a9ad9]" />
                    {stat.label}
                  </span>
                  <span className="mt-1 block text-[22px] font-semibold tabular-nums text-primary">{stat.value}</span>
                </Link>
              );
            })}
          </div>
        </div>
      </div>

      {offline ? (
        <div role="alert" className="rounded-card border border-[#f3c9ce] bg-[#fff7f8] px-4 py-3 text-sm text-[#a8434e]">
          The DYNAMISM API is not reachable. Start the local stack (API, worker, model gateway, web) to load real data.
        </div>
      ) : null}

      {emptyWorkspace ? (
        <section className="panel">
          <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="eyebrow">GET STARTED</p>
              <h2 className="mt-1 text-[17px] font-semibold text-primary">Your workspace is ready</h2>
              <p className="mt-1 max-w-xl text-[13px] text-secondary">
                Step 1: create a project or use the default one. Step 2: add a source document. Step 3: choose a
                deliverable such as a technical report or a presentation. Step 4: review and approve the output.
              </p>
            </div>
            <div className="flex shrink-0 flex-wrap gap-2">
              <Link href="/transformations/new" className="btn-primary">
                <PlusIcon size={15} /> Start now
              </Link>
              <Link href="/about" className="btn-secondary">How it works</Link>
            </div>
          </div>
        </section>
      ) : null}

      <div className="grid gap-5 xl:grid-cols-[minmax(0,1.55fr)_minmax(0,1fr)]">
        <div className="flex min-w-0 flex-col gap-5">
          <section className="panel">
            <div className="flex items-center justify-between gap-3">
              <div>
                <h2 className="panel-title">Recent transformations</h2>
                <p className="mt-0.5 text-xs text-secondary">Live execution and generated outputs.</p>
              </div>
              <Link href="/tasks" className="link text-xs font-medium">
                View all
              </Link>
            </div>
            <div className="mt-3.5">
              {loading ? (
                <div className="space-y-2">
                  <div className="skeleton h-12 w-full" />
                  <div className="skeleton h-12 w-full" />
                </div>
              ) : transformations.length === 0 ? (
                <EmptyState
                  title="No transformations yet"
                  description="Create a transformation to turn your documents into reports, briefings, presentations and more."
                  action={
                    <Link href="/transformations/new" className="btn-primary mt-1">
                      <PlusIcon size={15} /> Create a transformation
                    </Link>
                  }
                />
              ) : (
                <ul className="divide-y divide-subtle">
                  {transformations.slice(0, 6).map((item) => (
                    <li key={item.id}>
                      <Link
                        href={transformationHref(item)}
                        className="flex items-center justify-between gap-3 rounded-lg px-1 py-2.5 transition-colors hover:bg-[#f5f9ff]"
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-[13.5px] font-medium text-primary">
                            {item.request_text || item.deliverable_ids.join(", ") || item.id}
                          </span>
                          <span className="mt-0.5 block text-[11px] text-tertiary">
                            {item.deliverable_ids.length} deliverable{item.deliverable_ids.length === 1 ? "" : "s"} ·{" "}
                            {item.artifact_count} artifact{item.artifact_count === 1 ? "" : "s"} · {formatDateTime(item.created_at)}
                          </span>
                        </span>
                        <StatusBadge status={item.status} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>

          <div className="grid gap-5 md:grid-cols-2">
            <section className="panel">
              <div className="flex items-center justify-between">
                <h2 className="panel-title">Recent projects</h2>
                <Link href="/projects" className="link text-xs font-medium">View all</Link>
              </div>
              <div className="mt-3">
                {loading ? (
                  <div className="skeleton h-20 w-full" />
                ) : projects.length === 0 ? (
                  <p className="text-[13px] text-secondary">No projects yet. Create one in Create or Projects.</p>
                ) : (
                  <ul className="space-y-1.5">
                    {projects.slice(0, 5).map((project) => (
                      <li key={project.id}>
                        <Link
                          href={`/projects/${project.id}`}
                          className="flex items-center gap-2.5 rounded-lg px-1.5 py-2 hover:bg-[#f5f9ff]"
                        >
                          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-[#edf6ff] text-[#3f7fbf]">
                            <FolderIcon size={14} />
                          </span>
                          <span className="min-w-0 flex-1">
                            <span className="block truncate text-[13px] font-medium text-primary">{project.name}</span>
                            <span className="block truncate text-[11px] text-tertiary">
                              {project.description || "No description"}
                            </span>
                          </span>
                          <ArrowRightIcon size={14} className="text-tertiary" />
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>

            <section className="panel">
              <div className="flex items-center justify-between">
                <h2 className="panel-title">Pending reviews</h2>
                <Link href="/review" className="link text-xs font-medium">Open queue</Link>
              </div>
              <div className="mt-3">
                {loading ? (
                  <div className="skeleton h-20 w-full" />
                ) : reviews.length === 0 ? (
                  <p className="text-[13px] text-secondary">Nothing is waiting for human review.</p>
                ) : (
                  <ul className="space-y-1.5">
                    {reviews.slice(0, 5).map((item) => (
                      <li key={item.version_id}>
                        <Link
                          href={`/review/${item.version_id}`}
                          className="flex items-center justify-between gap-2 rounded-lg px-1.5 py-2 hover:bg-[#f5f9ff]"
                        >
                          <span className="min-w-0">
                            <span className="block truncate text-[13px] font-medium text-primary">{item.title}</span>
                            <span className="block truncate text-[11px] text-tertiary">
                              {item.deliverable_id} · v{item.version_number}
                            </span>
                          </span>
                          <span className="shrink-0 rounded-full bg-[#fff6e8] px-2 py-0.5 text-[10.5px] font-medium text-[#9a6b24]">
                            Review
                          </span>
                        </Link>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </div>
        </div>

        <div className="flex min-w-0 flex-col gap-5">
          <section className="panel">
            <div className="flex items-center justify-between">
              <h2 className="panel-title">System readiness</h2>
              <Link href="/settings/system" className="link text-xs font-medium">Details</Link>
            </div>
            {health ? (
              <div className="mt-3 space-y-2">
                {Object.entries(health.components).map(([name, component]) => (
                  <div key={name} className="flex items-center justify-between gap-2 text-[13px]">
                    <span className="capitalize text-secondary">{name}</span>
                    <StatusBadge status={component.status} />
                  </div>
                ))}
                <div className="mt-3 rounded-lg bg-[#f5f9ff] px-3 py-2 text-[11.5px] leading-relaxed text-secondary">
                  {health.note}
                </div>
              </div>
            ) : (
              <p className="mt-3 text-[13px] text-secondary">{loading ? "Checking system health…" : "System health is unavailable."}</p>
            )}
          </section>

          <section className="panel">
            <div className="flex items-center justify-between">
              <h2 className="panel-title">Quick actions</h2>
            </div>
            <div className="mt-3 grid gap-2">
              {[
                { label: "Upload a source document", href: "/transformations/new", icon: UploadIcon, hint: "Start a transformation" },
                { label: "Convert a file format", href: "/transformations/new?mode=convert", icon: BoltIcon, hint: "DOCX to PDF, XLSX to CSV and more" },
                { label: "Browse the deliverable catalogue", href: "/deliverables", icon: CheckSealIcon, hint: "165+ output types" },
                { label: "Test knowledge retrieval", href: "/knowledge/playground", icon: ShieldIcon, hint: "Ask ground questions in your sources" },
              ].map((action) => {
                const Icon = action.icon;
                return (
                  <Link
                    key={action.label}
                    href={action.href}
                    className="flex items-center gap-2.5 rounded-xl border border-subtle px-3 py-2.5 transition-colors hover:border-[#c9e3ff] hover:bg-[#f5f9ff]"
                  >
                    <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#edf6ff] text-[#3f7fbf]">
                      <Icon size={15} />
                    </span>
                    <span className="min-w-0 flex-1">
                      <span className="block text-[13px] font-medium text-primary">{action.label}</span>
                      <span className="block truncate text-[11px] text-tertiary">{action.hint}</span>
                    </span>
                    <ArrowRightIcon size={14} className="text-tertiary" />
                  </Link>
                );
              })}
            </div>
          </section>

          <section className="panel">
            <div className="flex items-center justify-between">
              <h2 className="panel-title">Recent outputs</h2>
              <Link href="/outputs" className="link text-xs font-medium">Open outputs</Link>
            </div>
            <div className="mt-3">
              {outputs.length === 0 ? (
                <p className="text-[13px] text-secondary">Generated files will appear here.</p>
              ) : (
                <ul className="space-y-2">
                  {outputs.slice(0, 5).map((artifact) => (
                    <li key={artifact.id}>
                      <Link
                        href={`/outputs/${artifact.id}`}
                        className="flex items-center justify-between gap-2 rounded-lg px-1.5 py-1.5 hover:bg-[#f5f9ff]"
                      >
                        <span className="min-w-0">
                          <span className="block truncate text-[12.5px] font-medium text-primary">{artifact.filename}</span>
                          <span className="block text-[10.5px] text-tertiary">
                            {artifact.format.toUpperCase()} · v{artifact.version} · {formatDateTime(artifact.created_at)}
                          </span>
                        </span>
                        <StatusBadge status={artifact.security_status || artifact.status} />
                      </Link>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </section>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-3">
        {[
          { label: "Pending tasks", value: tasks.filter((task) => ["DRAFT", "QUEUED", "RUNNING"].includes(task.status)).length, href: "/tasks" },
          { label: "Active transformations", value: activeTransformations.length, href: "/tasks?view=active" },
          { label: "Review queue", value: reviewCount ?? 0, href: "/review" },
        ].map((item) => (
          <Link key={item.label} href={item.href} className="panel flex items-center justify-between !py-3.5">
            <span className="text-[12.5px] font-medium text-secondary">{item.label}</span>
            <span className="text-[18px] font-semibold tabular-nums text-primary">{item.value}</span>
          </Link>
        ))}
      </div>
    </div>
  );
}
