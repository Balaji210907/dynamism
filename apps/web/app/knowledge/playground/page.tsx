"use client";

import { Suspense } from "react";

import { LoadingState } from "@/components/empty-state";
import { RetrievalPlayground } from "@/components/intelligence/intelligence-pages";

export default function KnowledgePlaygroundPage() {
  return (
    <Suspense fallback={<div className="page-shell"><LoadingState label="Loading playground…" /></div>}>
      <RetrievalPlayground />
    </Suspense>
  );
}
