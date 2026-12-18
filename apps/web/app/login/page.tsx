"use client";

import Link from "next/link";
import { useEffect, useState } from "react";

import { api } from "@/lib/api";

export default function LoginPage() {
  const [status, setStatus] = useState<"checking" | "ready" | "offline">("checking");

  useEffect(() => {
    api
      .health()
      .then(() => setStatus("ready"))
      .catch(() => setStatus("offline"));
  }, []);

  return (
    <div className="flex min-h-screen items-center justify-center px-4 py-10">
      <div className="w-full max-w-md">
        <div className="mb-6 flex items-center justify-center gap-2.5">
          <span className="flex h-10 w-10 items-center justify-center rounded-xl bg-gradient-to-br from-[#b8deff] to-[#7eb5ec] text-lg font-extrabold text-[#1c3a58] shadow-brand">
            D
          </span>
          <div>
            <p className="text-[17px] font-bold text-primary">DYNAMISM</p>
            <p className="text-[10.5px] text-tertiary">AI Transformation Workspace</p>
          </div>
        </div>
        <section className="panel !p-6">
          <p className="eyebrow">LOCAL ACCESS</p>
          <h1 className="mt-1 text-[20px] font-semibold text-primary">Open your local workspace</h1>
          <p className="mt-2 text-[13px] leading-relaxed text-secondary">
            DYNAMISM runs on this machine. There are no cloud accounts. If the local token is enabled
            (<code className="rounded bg-[#edf6ff] px-1 text-[11px]">DYNAMISM_LOCAL_TOKEN</code>), the API requires it for
            every request. Access control with named roles uses the principal registry configured on the backend.
          </p>
          <div className="mt-4 flex items-center gap-2 rounded-lg border border-subtle bg-[#fafcff] px-3 py-2 text-[12.5px]">
            <span
              className={`h-2 w-2 rounded-full ${
                status === "ready" ? "bg-[#2c9972]" : status === "offline" ? "bg-[#d35c67]" : "bg-[#c18a3d]"
              }`}
            />
            {status === "ready" ? "Local API is ready" : status === "offline" ? "Local API is offline" : "Checking local API…"}
          </div>
          <Link href="/dashboard" className="btn-primary mt-5 w-full !py-2.5">
            Continue to workspace
          </Link>
          <div className="mt-3 flex justify-between text-[12px]">
            <Link href="/about" className="link">About DYNAMISM</Link>
            <Link href="/settings/system" className="link">System status</Link>
          </div>
        </section>
        <p className="mt-4 text-center text-[11px] text-tertiary">
          Local-first. Private by design. No external AI inference.
        </p>
      </div>
    </div>
  );
}
