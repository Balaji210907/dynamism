"use client";

import { useParams } from "next/navigation";

import { SkillDetail } from "@/components/studio/studio-pages";

export default function SkillDetailPage() {
  const params = useParams<{ id: string }>();
  return <SkillDetail id={params.id} />;
}
