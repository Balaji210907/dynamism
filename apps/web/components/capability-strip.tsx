"use client";

import { useEffect, useState } from "react";

import { api } from "@/lib/api";
import type { Capabilities } from "@/lib/types";

import { StatusBadge } from "./status-badge";

export function CapabilityStrip() {
  const [data, setData] = useState<Capabilities | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api
      .capabilities()
      .then(setData)
      .catch(() => setError(true));
  }, []);

  return (
    <section className="card p-4" aria-labelledby="runtime-heading">
      <div className="flex items-center justify-between">
        <h2 id="runtime-heading" className="panel-title">
          Runtime status
        </h2>
        {error ? <StatusBadge status="UNAVAILABLE" label="API offline" /> : null}
      </div>
      {data ? (
        <dl className="mt-3 grid grid-cols-2 gap-2 text-xs">
          {Object.entries(data.runtime).map(([key, value]) => (
            <div key={key} className="flex items-center justify-between gap-2 rounded-control bg-[var(--bg-canvas)] px-2 py-1.5">
              <dt className="text-secondary">{key.replace(/_/g, " ")}</dt>
              <dd>
                <StatusBadge status={value} />
              </dd>
            </div>
          ))}
        </dl>
      ) : (
        <p className="mt-2 text-xs text-secondary">
          {error ? "The API is offline. Start it with scripts\\\\dev.ps1." : "Checking the API…"}
        </p>
      )}
      <p className="mt-3 text-[11px] text-tertiary">
        Availability comes from the API. A missing model or worker is reported, never assumed.
      </p>
    </section>
  );
}
