import { DeliverableConsole } from "@/components/deliverables/deliverable-console";
import { PageHeader } from "@/components/empty-state";

export default function DeliverablesPage() {
  return (
    <div className="page-shell">
      <PageHeader
        eyebrow="LIBRARY"
        title="Deliverable catalogue"
        description="Browse production-ready deliverable definitions, choose output formats and generate real files from task sources. Generation is not approval or export."
      />
      <DeliverableConsole />
    </div>
  );
}
