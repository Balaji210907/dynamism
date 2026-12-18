"use client";

import { useParams } from "next/navigation";

import { ReviewWorkspace } from "@/components/review/review-workspace";

export default function ReviewDetailPage() {
  const params = useParams<{ versionId: string }>();
  return <ReviewWorkspace versionId={params.versionId} />;
}
