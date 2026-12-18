"use client";

import { useParams } from "next/navigation";

import { DeliverableDetail } from "@/components/library/library-pages";

export default function DeliverableDetailPage() {
  const params = useParams<{ id: string }>();
  return <DeliverableDetail id={params.id} />;
}
