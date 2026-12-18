"use client";

import { useParams } from "next/navigation";

import { EvidenceDetail } from "@/components/intelligence/intelligence-pages";

export default function EvidenceDetailPage() {
  const params = useParams<{ id: string }>();
  return <EvidenceDetail id={params.id} />;
}
