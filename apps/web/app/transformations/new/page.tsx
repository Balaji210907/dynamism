"use client";

import { Suspense } from "react";
import { useSearchParams } from "next/navigation";

import { Converter } from "@/components/conversion/converter";
import { CreateWorkflow } from "@/components/create/create-workflow";
import { LoadingState, PageHeader } from "@/components/empty-state";

function ConvertMode() {
  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="CREATE — FILE CONVERSION"
        title="Convert a file format"
        description="Deterministic file conversion keeps the same content in a different format. No AI model is called."
        actions={
          <a href="/transformations/new" className="btn-secondary text-xs">
            Back to content transformation
          </a>
        }
      />
      <Converter />
    </div>
  );
}

function CreateContent() {
  const params = useSearchParams();
  if (params.get("mode") === "convert") return <ConvertMode />;
  return <CreateWorkflow />;
}

export default function NewTransformationPage() {
  return (
    <Suspense fallback={<div className="page-shell"><LoadingState label="Loading Create…" /></div>}>
      <CreateContent />
    </Suspense>
  );
}
