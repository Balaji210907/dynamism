"use client";

import { useParams } from "next/navigation";

import { TransformationWorkspace } from "@/components/workspace/transformation-workspace";

export default function TransformationResultPage() {
  const params = useParams<{ id: string }>();
  return <TransformationWorkspace id={params.id} initialTab="output" />;
}
