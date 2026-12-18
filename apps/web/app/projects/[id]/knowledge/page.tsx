"use client";

import { useParams } from "next/navigation";

import { ProjectKnowledge } from "@/components/projects/project-pages";

export default function ProjectKnowledgePage() {
  const params = useParams<{ id: string }>();
  return <ProjectKnowledge projectId={params.id} />;
}
