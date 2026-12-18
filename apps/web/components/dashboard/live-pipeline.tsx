import Link from "next/link";

import { relativeTime } from "@/lib/format";
import type { Health, Task } from "@/lib/types";

import { ArrowRightIcon, BoltIcon } from "../icons";

const RADIUS = 40;
const CIRCUMFERENCE = 2 * Math.PI * RADIUS;

export function LivePipeline({ tasks, health }: { tasks: Task[]; health: Health | null }) {
  const latest = tasks[0];
  const job = latest?.latest_job;
  const running = job?.status === "RUNNING";
  const queued = job?.status === "QUEUED" || latest?.status === "QUEUED";
  const percent = running ? Math.max(0, Math.min(100, job?.progress ?? 0)) : queued ? 5 : 0;
  const workerOk = health?.components.worker.status === "ok";
  const statusLabel = running ? "Running" : queued ? "Queued" : "Idle";
  const statusTone = running || queued ? "#12a875" : "var(--text-tertiary)";

  return (
    <section className="card flex min-h-[239px] min-w-0 flex-col p-5" aria-labelledby="pipeline-heading">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BoltIcon size={17} className="text-[#2684ff]" />
          <h2 id="pipeline-heading" className="text-[15.5px] font-semibold text-primary">
            Live Processing Pipeline
          </h2>
        </div>
        <span className="flex items-center gap-1.5 text-[11.5px] font-medium" style={{ color: statusTone }}>
          <span className="h-1.5 w-1.5 rounded-full" style={{ background: statusTone }} />
          {statusLabel}
        </span>
      </div>

      <div className="mt-4 flex flex-1 items-center gap-5">
        <div className="relative h-[106px] w-[106px] shrink-0">
          <svg viewBox="0 0 100 100" className="h-full w-full -rotate-90">
            <circle cx="50" cy="50" r={RADIUS} fill="none" stroke="var(--border-subtle)" strokeWidth="8" />
            <circle
              cx="50"
              cy="50"
              r={RADIUS}
              fill="none"
              stroke={percent > 0 ? "#2684ff" : "var(--border-strong)"}
              strokeWidth="8"
              strokeLinecap="round"
              strokeDasharray={CIRCUMFERENCE}
              strokeDashoffset={CIRCUMFERENCE * (1 - percent / 100)}
              className="transition-[stroke-dashoffset] duration-500"
            />
          </svg>
          <div className="absolute inset-0 flex flex-col items-center justify-center">
            <span className="text-[23px] font-bold leading-none tracking-[-0.02em] text-primary">{percent}%</span>
          </div>
        </div>
        <div className="min-w-0 flex-1">
          <p className="truncate text-[14.5px] font-bold text-primary">
            {running
              ? latest?.title
              : queued
                ? `Waiting: ${latest?.title ?? "task"}`
                : "No task is processing right now"}
          </p>
          <p className="mt-1 text-[12px] leading-snug text-secondary">
            {running || queued
              ? `${job?.type ?? "Preparation"} · ${workerOk ? "Local worker active" : "Worker offline"}`
              : "Create a task to see real execution events here."}
          </p>
          <div className="mt-3 h-1.5 w-full overflow-hidden rounded-full bg-[var(--border-subtle)]">
            <div
              className="h-full rounded-full bg-gradient-to-r from-[#2684ff] to-[#155eef] transition-[width] duration-500"
              style={{ width: `${percent}%` }}
            />
          </div>
          <div className="mt-3 flex items-center justify-between gap-2">
            <span className="truncate text-[11px] text-tertiary">
              {latest ? `Updated ${relativeTime(latest.updated_at)}` : "Idle"}
            </span>
            <Link
              href={latest ? `/tasks/${latest.id}` : "/tasks"}
              className="flex shrink-0 items-center gap-1 rounded-full border border-[var(--border-strong)] bg-surface px-3 py-1.5 text-[11px] font-semibold text-primary transition-colors hover:bg-[var(--accent-subtle)]"
            >
              View Details <ArrowRightIcon size={12} />
            </Link>
          </div>
        </div>
      </div>
    </section>
  );
}
