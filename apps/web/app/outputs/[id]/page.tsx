"use client";

import { useParams } from "next/navigation";

import { OutputDetail } from "@/components/library/library-pages";

export default function OutputDetailPage() {
  const params = useParams<{ id: string }>();
  return <OutputDetail id={params.id} />;
}
