"use client";

import { useCallback, useEffect, useRef, useState } from "react";

import { api, subscribeTaskEvents } from "@/lib/api";
import type { Task } from "@/lib/types";

import { StatusBadge } from "./status-badge";

interface ProgressEvent {
  type: string;
  at: string;
  detail: string;
}

const EVENT_LABEL: Record<string, string> = {
  "task.created": "Task created",
  "task.queued": "Task queued",
  "task.started": "Ingestion started",
  "task.progress": "Progress",
  "task.planned": "Plan ready",
  "task.partial": "Partial success",
  "task.failed": "Failed",
  "task.cancelled": "Cancelled",
  "source.registered": "Source registered",
  "source.validating": "Validating source",
  "source.security_checking": "Security checking",
  "source.queued": "Source queued",
  "source.extracting": "Extracting",
  "source.normalizing": "Normalizing",
  "source.completed": "Source completed",
  "source.completed_with_warnings": "Source completed with warnings",
  "source.failed": "Source failed",
  "source.cancelled": "Source cancelled",
  "ingestion.completed": "Ingestion finished",
  "stream.end": "Stream closed",
};

export function TaskProgress({
  task,
  onTaskUpdate,
}: {
  task: Task;
  onTaskUpdate?: (task: Task) => void;
}) {
  const [progress, setProgress] = useState<number>(task.latest_job?.progress ?? 0);
  const [status, setStatus] = useState<string>(task.latest_job?.status ?? task.status);
  const [events, setEvents] = useState<ProgressEvent[]>([]);
  const sourceRef = useRef<EventSource | null>(null);
  const lastIdRef = useRef<string | null>(null);

  const close = useCallback(() => {
    sourceRef.current?.close();
    sourceRef.current = null;
  }, []);

  const refresh = useCallback(async () => {
    try {
      const fresh = await api.getTask(task.id);
      setProgress(fresh.latest_job?.progress ?? 0);
      setStatus(fresh.latest_job?.status ?? fresh.status);
      onTaskUpdate?.(fresh);
    } catch {
      // The stream will report failures; a refresh error is not fatal here.
    }
  }, [task.id, onTaskUpdate]);

  useEffect(() => {
    const source = subscribeTaskEvents(
      task.id,
      (type, data, lastId) => {
        if (lastId) lastIdRef.current = lastId;
        if (typeof data.progress === "number") setProgress(data.progress as number);
        const detail =
          (data.name as string | undefined) ??
          (data.stage as string | undefined) ??
          (data.code as string | undefined) ??
          (data.error_code as string | undefined) ??
          (data.status as string | undefined) ??
          "";
        setEvents((current) =>
          [
            ...current,
            {
              type,
              at: new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit", second: "2-digit" }),
              detail: String(detail),
            },
          ].slice(-30),
        );
        if (
          type === "task.planned" ||
          type === "task.partial" ||
          type === "task.failed" ||
          type === "task.cancelled" ||
          type === "source.completed" ||
          type === "source.completed_with_warnings" ||
          type === "source.failed" ||
          type === "ingestion.completed"
        ) {
          void refresh();
        }
        if (type === "stream.end") close();
      },
      lastIdRef.current,
    );
    source.onerror = () => {
      // Let EventSource retry; do not mask a dropped connection as success.
    };
    sourceRef.current = source;
    return () => {
      source.close();
      sourceRef.current = null;
    };
  }, [task.id, close, refresh]);

  return (
    <div className="flex flex-col gap-3">
      <div className="flex items-center justify-between gap-2">
        <StatusBadge status={status} />
        <span className="font-mono text-xs text-tertiary">{progress}%</span>
      </div>
      <div
        className="h-2 w-full overflow-hidden rounded-full bg-[var(--bg-canvas)]"
        role="progressbar"
        aria-valuemin={0}
        aria-valuemax={100}
        aria-valuenow={progress}
        aria-label="Preparation progress"
      >
        <div
          className="h-full rounded-full bg-[var(--accent)] transition-[width] duration-300"
          style={{ width: `${Math.min(progress, 100)}%` }}
        />
      </div>
      <ul className="flex max-h-44 flex-col gap-1 overflow-y-auto font-mono text-[11px] text-secondary" aria-live="polite">
        {events.length === 0 ? <li className="text-tertiary">Waiting for events…</li> : null}
        {events.map((event, index) => (
          <li key={`${event.type}-${index}`} className="flex justify-between gap-2">
            <span>{EVENT_LABEL[event.type] ?? event.type}{event.detail ? `: ${event.detail}` : ""}</span>
            <span className="text-tertiary">{event.at}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
