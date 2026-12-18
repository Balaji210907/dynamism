import { ArtifactLibrary } from "@/components/deliverables/artifact-library";
import { PageHeader } from "@/components/empty-state";

export default function OutputsPage() {
  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="LIBRARY"
        title="Outputs"
        description="Generated artifacts across projects, formats and review states. Direct downloads are review copies."
      />
      <ArtifactLibrary />
    </div>
  );
}
