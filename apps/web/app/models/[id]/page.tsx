"use client";

import { useParams } from "next/navigation";

import { ModelDetail } from "@/components/infrastructure/infra-pages";

export default function ModelDetailPage() {
  const params = useParams<{ id: string }>();
  return <ModelDetail id={decodeURIComponent(params.id)} />;
}
