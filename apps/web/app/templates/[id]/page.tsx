"use client";

import { useParams } from "next/navigation";

import { TemplateDetail } from "@/components/library/library-pages";

export default function TemplateDetailPage() {
  const params = useParams<{ id: string }>();
  return <TemplateDetail id={decodeURIComponent(params.id)} />;
}
