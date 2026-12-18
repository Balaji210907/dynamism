import { Composer } from "@/components/composer";
import { PageHeader } from "@/components/empty-state";

export default function NewTaskPage() {
  return (
    <div className="mx-auto flex max-w-[1400px] flex-col gap-6">
      <PageHeader
        eyebrow="New task"
        title="Compose a task"
        description="Three first-class inputs: a prompt, URLs and files. All inputs are validated before the task is created."
      />
      <Composer />
    </div>
  );
}
