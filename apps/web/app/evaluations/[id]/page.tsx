"use client";

import { useParams } from "next/navigation";

import { EvaluationDetail } from "@/components/control/control-pages";

export default function EvaluationDetailPage() {
  const params = useParams<{ id: string }>();
  return <EvaluationDetail id={decodeURIComponent(params.id)} />;
}
