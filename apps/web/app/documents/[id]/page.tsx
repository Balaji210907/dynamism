"use client";

import { useParams } from "next/navigation";

import { DocumentDetail } from "@/components/library/library-pages";

export default function DocumentDetailPage() {
  const params = useParams<{ id: string }>();
  return <DocumentDetail id={params.id} />;
}
