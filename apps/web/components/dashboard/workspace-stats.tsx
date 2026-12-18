import Link from "next/link";

import { ArrowRightIcon, BarChartIcon, CheckSealIcon, FileTextIcon, FolderIcon } from "../icons";

export function WorkspaceStats({
  projects,
  tasks,
  outputs,
  loading,
}: {
  projects: number;
  tasks: number;
  outputs: number;
  loading: boolean;
}) {
  const tiles = [
    {
      label: "Projects",
      value: projects,
      icon: FolderIcon,
      bg: "bg-[var(--tile-blue)]",
      fg: "text-[#2684ff]",
    },
    {
      label: "Tasks",
      value: tasks,
      icon: CheckSealIcon,
      bg: "bg-[var(--tile-green)]",
      fg: "text-[#22c55e]",
    },
    {
      label: "Outputs",
      value: outputs,
      icon: FileTextIcon,
      bg: "bg-[var(--tile-lavender)]",
      fg: "text-[#7a5af8]",
    },
  ];

  return (
    <section className="card p-5" aria-labelledby="glance-heading">
      <div className="flex items-center justify-between gap-3">
        <div className="flex items-center gap-2">
          <BarChartIcon size={18} className="text-[#2684ff]" />
          <h2 id="glance-heading" className="text-[15.5px] font-semibold text-primary">
            Your Workspace at a Glance
          </h2>
        </div>
        <Link href="/projects" className="flex items-center gap-1 text-[12px] font-semibold text-[var(--accent)]">
          View all <ArrowRightIcon size={13} />
        </Link>
      </div>
      <div className="mt-4 grid grid-cols-3 gap-2.5">
        {tiles.map((tile) => {
          const Icon = tile.icon;
          return (
            <div key={tile.label} className={`flex min-h-[100px] min-w-0 flex-col rounded-[14px] ${tile.bg} px-3 py-3`}>
              <Icon size={19} className={tile.fg} />
              <div className="mt-auto min-w-0">
                <p className="text-[27px] font-bold leading-none tracking-[-0.02em] text-primary">
                  {loading ? "—" : tile.value}
                </p>
                <p className="mt-1.5 truncate text-[12.5px] text-secondary">{tile.label}</p>
              </div>
            </div>
          );
        })}
      </div>
    </section>
  );
}
