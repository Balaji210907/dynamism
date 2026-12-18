import Link from "next/link";

import { relativeTime } from "@/lib/format";
import type { Task } from "@/lib/types";

import {
  AlertIcon,
  ArrowRightIcon,
  CheckSealIcon,
  FileTextIcon,
  PresentationIcon,
  SparklesIcon,
  StarIcon,
  ClockSmallIcon,
} from "../icons";

function TaskTile({ format }: { format: string }) {
  const isDeck = format === "pptx";
  const isSheet = format === "xlsx";
  const Icon = isDeck ? PresentationIcon : FileTextIcon;
  const tone = isDeck
    ? "bg-[#fff3e6] text-[#f79009] dark:bg-[#3a2a12]"
    : isSheet
      ? "bg-[#e8f8f1] text-[#12a875] dark:bg-[#11352b]"
      : "bg-[#eaf2ff] text-[#2684ff] dark:bg-[#142743]";
  return (
    <span className={`flex h-8 w-8 shrink-0 items-center justify-center rounded-lg ${tone}`}>
      <Icon size={16} />
    </span>
  );
}

function StatusDot({ status }: { status: string }) {
  if (status === "FAILED" || status === "CANCELLED") {
    return (
      <span className="flex h-[18px] w-[18px] shrink-0 items-center justify-center rounded-full bg-[#feeceb] text-[#d92d20] dark:bg-[#3a1a1a]">
        <AlertIcon size={12} />
      </span>
    );
  }
  if (status === "RUNNING" || status === "QUEUED") {
    return (
      <svg viewBox="0 0 24 24" className="h-[18px] w-[18px] shrink-0 animate-spin [animation-duration:1.6s]" aria-label="In progress">
        <circle cx="12" cy="12" r="9" fill="none" stroke="#cfe0ff" strokeWidth="3" />
        <path d="M12 3a9 9 0 0 1 9 9" fill="none" stroke="#2684ff" strokeWidth="3" strokeLinecap="round" />
      </svg>
    );
  }
  return <CheckSealIcon size={18} className="shrink-0 text-[#22c55e]" />;
}

export function BottomRow({ tasks }: { tasks: Task[] }) {
  const recent = tasks.slice(0, 3);
  return (
    <div className="grid min-w-0 gap-4 lg:grid-cols-2 xl:grid-cols-[0.94fr_1.04fr_1.02fr]">
      <section className="chat-card relative min-h-[190px] min-w-0 overflow-hidden rounded-card border border-[#d7e6ff] bg-[linear-gradient(135deg,#eef6ff_0%,#e0eeff_55%,#ecf5ff_100%)] p-5 dark:border-[var(--border-subtle)] dark:bg-[var(--bg-surface)] dark:bg-none">
        <div className="relative z-10 ml-[106px] min-w-0 sm:ml-[122px]">
          <h2 className="text-[17px] font-bold tracking-[-0.01em] text-primary">AI Chat Assistant</h2>
          <p className="mt-1.5 max-w-[240px] text-[12.5px] leading-relaxed text-secondary">
            Ask anything, navigate, or get help with your tasks.
          </p>
          <Link
            href="/assistant"
            className="mt-4 inline-flex h-9 items-center gap-1.5 rounded-lg bg-gradient-to-r from-[#2684ff] to-[#155eef] px-4 text-[12px] font-semibold text-white shadow-[0_8px_18px_rgba(21,94,239,0.28)]"
          >
            Open Chat <ArrowRightIcon size={14} />
          </Link>
        </div>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/assets/ai-robot.png"
          alt=""
          aria-hidden
          className="pointer-events-none absolute -bottom-2 left-1 h-[184px] w-auto object-contain"
        />
      </section>

      <section className="card flex min-h-[190px] min-w-0 flex-col p-5" aria-labelledby="recent-heading">
        <div className="flex items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <ClockSmallIcon size={17} className="text-[#2684ff]" />
            <h2 id="recent-heading" className="text-[15.5px] font-semibold text-primary">
              Recent Activity
            </h2>
          </div>
          <Link href="/tasks" className="flex items-center gap-1 text-[12px] font-semibold text-[var(--accent)]">
            View all <ArrowRightIcon size={13} />
          </Link>
        </div>
        <ul className="mt-3 flex flex-1 flex-col justify-center">
          {recent.length === 0 ? (
            <li className="rounded-lg bg-[var(--bg-canvas)] px-3 py-8 text-center text-[12px] text-secondary">
              No tasks yet. Create one to see real activity.
            </li>
          ) : null}
          {recent.map((task) => (
            <li key={task.id}>
              <Link
                href={`/tasks/${task.id}`}
                className="flex items-center gap-2.5 rounded-lg py-2.5 transition-colors hover:bg-[var(--bg-canvas)]"
              >
                <TaskTile format={task.output_format} />
                <span className="min-w-0 flex-1 truncate text-[12.5px] font-medium text-primary">
                  {task.title}
                </span>
                <span className="shrink-0 text-[11px] text-tertiary">{relativeTime(task.created_at)}</span>
                <StatusDot status={task.status} />
              </Link>
            </li>
          ))}
        </ul>
      </section>

      <section className="relative min-h-[190px] min-w-0 overflow-hidden rounded-card border border-[#d7e6ff] bg-[linear-gradient(135deg,#f2f7ff_0%,#e8f2ff_60%,#edf6ff_100%)] p-5 dark:border-[var(--border-subtle)] dark:bg-[var(--bg-surface)] dark:bg-none">
        <div className="flex items-center gap-2">
          <StarIcon size={17} className="text-[#2684ff]" />
          <h2 className="text-[15.5px] font-semibold text-primary">Key Features</h2>
        </div>
        <ul className="relative z-10 mt-3 flex flex-col gap-2.5 pr-[120px]">
          {[
            { label: "Multi-Agent Orchestration", planned: true },
            { label: "Evidence-Based Results", planned: true },
            { label: "165+ Deliverable Types", planned: true },
            { label: "Enterprise-Grade Security", planned: false },
          ].map((feature) => (
            <li key={feature.label} className="flex min-w-0 items-center gap-2 text-[12px] text-secondary">
              <CheckSealIcon size={15} className="shrink-0 text-[#22c55e]" />
              <span className="truncate">{feature.label}</span>
              {feature.planned ? (
                <span className="shrink-0 rounded bg-white/70 px-1 py-0.5 text-[8.5px] font-semibold uppercase tracking-wide text-[#7b8aa3] dark:bg-white/10 dark:text-[var(--text-tertiary)]">
                  Planned
                </span>
              ) : null}
            </li>
          ))}
        </ul>
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src="/assets/key-features.jpg"
          alt=""
          aria-hidden
          className="pointer-events-none absolute -bottom-3 -right-3 h-[166px] w-[166px] rounded-2xl object-cover [mask-image:linear-gradient(to_right,transparent_0%,#000_28%),linear-gradient(to_bottom,transparent_0%,#000_14%)] [mask-composite:intersect] dark:opacity-30"
        />
        <SparklesIcon size={14} className="absolute right-4 top-4 text-[#9cc4ff]" />
      </section>
    </div>
  );
}
