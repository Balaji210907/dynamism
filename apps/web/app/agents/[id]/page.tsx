"use client";

import { useParams } from "next/navigation";

import { AgentDetail } from "@/components/studio/studio-pages";

export default function AgentDetailPage() {
  const params = useParams<{ id: string }>();
  return <AgentDetail id={params.id} />;
}
