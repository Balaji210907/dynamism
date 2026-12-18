"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { Health, Project, Task } from "@/lib/types";

import { BottomRow } from "./bottom-row";
import { ComposerCard } from "./composer-card";
import { HeroBanner } from "./hero-banner";
import { LivePipeline } from "./live-pipeline";
import { WorkspaceStats } from "./workspace-stats";

export function Dashboard() {
  const [projects, setProjects] = useState<Project[]>([]);
  const [tasks, setTasks] = useState<Task[]>([]);
  const [health, setHealth] = useState<Health | null>(null);
  const [outputs, setOutputs] = useState(0);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    let active = true;
    const load = async () => {
      const results = await Promise.allSettled([
        api.listProjects(),
        api.listTasks(),
        api.health(),
        api.listArtifacts({ limit: 1 }),
      ]);
      if (!active) return;
      if (results[0].status === "fulfilled") setProjects(results[0].value.items);
      if (results[1].status === "fulfilled") setTasks(results[1].value.items);
      if (results[2].status === "fulfilled") setHealth(results[2].value);
      if (results[3].status === "fulfilled") setOutputs(results[3].value.count);
      setLoading(false);
    };
    void load();
    const timer = window.setInterval(load, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  return (
    <div className="mx-auto flex w-full max-w-[1540px] flex-col gap-3.5">
      <HeroBanner />
      <div className="grid min-w-0 items-start gap-3.5 xl:grid-cols-[minmax(0,1.9fr)_minmax(0,1fr)]">
        <ComposerCard />
        <div className="flex min-w-0 flex-col gap-3.5">
          <WorkspaceStats
            projects={projects.length}
            tasks={tasks.length}
            outputs={outputs}
            loading={loading}
          />
          <LivePipeline tasks={tasks} health={health} />
        </div>
      </div>
      <BottomRow tasks={tasks} />
    </div>
  );
}
