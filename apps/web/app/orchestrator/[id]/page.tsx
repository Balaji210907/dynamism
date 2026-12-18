"use client";

import { useParams } from "next/navigation";

import { OrchestratorDetail } from "@/components/studio/studio-pages";

export default function OrchestratorDetailPage() {
  const params = useParams<{ id: string }>();
  return <OrchestratorDetail id={params.id} />;
}
