"use client";

import { Suspense } from "react";

import { LoadingState } from "@/components/empty-state";
import { TasksOverview } from "@/components/workspace/tasks-overview";

export default function TasksPage() {
  return (
    <Suspense fallback={<div className="page-shell"><LoadingState label="Loading workspace…" /></div>}>
      <TasksOverview />
    </Suspense>
  );
}
