"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { useEffect, useRef, useState } from "react";

import { api } from "@/lib/api";
import type { Health } from "@/lib/types";

import { useAskDynamism } from "./assistant/ask-dynamism";
import { BellIcon, ChevronIcon, MenuIcon, PlusIcon, SparklesIcon } from "./icons";
import { SearchBox } from "./search-box";
import { WORKSPACES, workspaceForPath, type WorkspaceNavItem } from "./workspace-nav";

function isChildActive(pathname: string, href: string): boolean {
  if (href.includes("?")) return false;
  if (href === "/dashboard") return pathname === "/dashboard" || pathname === "/";
  if (href === "/tasks") return pathname === "/tasks" || pathname.startsWith("/tasks/");
  return pathname === href || pathname.startsWith(`${href}/`);
}

function isWorkspaceActive(pathname: string, workspace: WorkspaceNavItem): boolean {
  return workspaceForPath(pathname)?.id === workspace.id;
}

function Brand({ compact = false }: { compact?: boolean }) {
  return (
    <Link href="/dashboard" className="flex items-center gap-2.5" aria-label="DYNAMISM home">
      <span className="relative flex h-9 w-9 items-center justify-center rounded-[11px] bg-gradient-to-br from-[#b8deff] via-[#92c3f2] to-[#7eb5ec] text-[17px] font-extrabold text-[#1c3a58] shadow-brand">
        D
        <span className="absolute -right-0.5 -top-0.5 h-2.5 w-2.5 rounded-full border-2 border-white bg-[#2c9972]" />
      </span>
      {!compact ? (
        <span className="flex flex-col leading-tight">
          <span className="text-[16px] font-bold tracking-[-0.01em] text-primary">DYNAMISM</span>
          <span className="text-[9.5px] font-medium tracking-[0.02em] text-tertiary">AI Transformation Workspace</span>
        </span>
      ) : null}
    </Link>
  );
}

function SidebarNav({ onNavigate }: { onNavigate?: () => void }) {
  const pathname = usePathname();
  const activeWorkspace = workspaceForPath(pathname);
  const [expanded, setExpanded] = useState<string | null>(activeWorkspace?.id ?? null);

  useEffect(() => {
    setExpanded(workspaceForPath(pathname)?.id ?? null);
  }, [pathname]);

  return (
    <nav aria-label="Main navigation" className="mt-4 flex flex-1 flex-col gap-0.5 overflow-y-auto px-3 pb-4">
      {WORKSPACES.map((workspace) => {
        const active = isWorkspaceActive(pathname, workspace);
        const open = expanded === workspace.id;
        const Icon = workspace.icon;
        return (
          <div key={workspace.id}>
            <div className="flex items-center gap-1">
              <Link
                href={workspace.href}
                data-active={active}
                className="sidebar-link min-w-0 flex-1 !py-2.5"
                aria-current={active ? "page" : undefined}
                onClick={onNavigate}
                title={workspace.description}
              >
                <Icon size={17} />
                <span className="truncate">{workspace.label}</span>
                <span className="ml-auto text-[10px] font-semibold tabular-nums text-tertiary">
                  {workspace.number}
                </span>
              </Link>
              <button
                type="button"
                onClick={() => setExpanded(open ? null : workspace.id)}
                aria-label={`${open ? "Collapse" : "Expand"} ${workspace.label} navigation`}
                aria-expanded={open}
                className={`flex h-8 w-7 shrink-0 items-center justify-center rounded-lg text-tertiary transition-colors hover:bg-[#edf6ff] hover:text-primary ${
                  open ? "bg-[#edf6ff] text-[#3f7fbf]" : ""
                }`}
              >
                <ChevronIcon size={13} className={`transition-transform ${open ? "rotate-90" : ""}`} />
              </button>
            </div>
            {open ? (
              <div className="mb-1 ml-[22px] mt-0.5 flex flex-col gap-0.5 border-l border-[#e1eaf4] pl-3">
                {workspace.children.map((child) => {
                  const childActive = isChildActive(pathname, child.href);
                  return (
                    <Link
                      key={child.href}
                      href={child.href}
                      onClick={onNavigate}
                      className={`rounded-md px-2 py-1.5 text-[12.5px] transition-colors ${
                        childActive
                          ? "bg-[#edf6ff] font-medium text-[#24588f]"
                          : "text-secondary hover:bg-[#f5f9ff] hover:text-primary"
                      }`}
                    >
                      {child.label}
                    </Link>
                  );
                })}
              </div>
            ) : null}
          </div>
        );
      })}
    </nav>
  );
}

function SidebarFooter() {
  return (
    <div className="mx-3 mb-3 rounded-xl border border-[#d9ecff] bg-[#f5f9ff] px-3 py-2.5">
      <p className="text-[11.5px] font-semibold text-[#24588f]">Local and private</p>
      <p className="mt-0.5 text-[10.5px] leading-snug text-secondary">
        AI inference stays on this machine through the local Model Router.
      </p>
    </div>
  );
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const menu = useRef<HTMLDivElement>(null);
  const workspace = workspaceForPath(pathname);
  const { toggle } = useAskDynamism();

  useEffect(() => {
    setDrawerOpen(false);
    setMenuOpen(false);
  }, [pathname]);

  useEffect(() => {
    const onClick = (event: MouseEvent) => {
      if (menu.current && !menu.current.contains(event.target as Node)) setMenuOpen(false);
    };
    window.addEventListener("mousedown", onClick);
    return () => window.removeEventListener("mousedown", onClick);
  }, []);

  const isLogin = pathname === "/login";

  if (isLogin) {
    return <div className="min-h-screen bg-[var(--bg-canvas)]">{children}</div>;
  }

  return (
    <div className="app-canvas min-h-screen">
      <aside className="fixed inset-y-0 left-0 z-40 hidden w-[248px] flex-col border-r border-subtle bg-white lg:flex">
        <div className="px-5 pb-2 pt-5">
          <Brand />
          <Link href="/transformations/new" className="btn-primary mt-4 w-full !py-2.5">
            <PlusIcon size={16} />
            New transformation
          </Link>
        </div>
        <SidebarNav />
        <SidebarFooter />
      </aside>

      {drawerOpen ? (
        <div className="fixed inset-0 z-50 lg:hidden" role="dialog" aria-modal="true" aria-label="Navigation">
          <button
            type="button"
            className="absolute inset-0 bg-[#29394d]/25"
            aria-label="Close navigation"
            onClick={() => setDrawerOpen(false)}
          />
          <div className="absolute left-0 top-0 flex h-full w-[272px] flex-col border-r border-subtle bg-white shadow-popover">
            <div className="px-5 pb-2 pt-5">
              <Brand />
              <Link href="/transformations/new" className="btn-primary mt-4 w-full !py-2.5" onClick={() => setDrawerOpen(false)}>
                <PlusIcon size={16} />
                New transformation
              </Link>
            </div>
            <SidebarNav onNavigate={() => setDrawerOpen(false)} />
            <SidebarFooter />
          </div>
        </div>
      ) : null}

      <div className="flex min-h-screen flex-col lg:pl-[248px]">
        <header className="sticky top-0 z-30 border-b border-subtle bg-white/95 backdrop-blur">
          <div className="flex h-[60px] items-center gap-3 px-4 sm:px-6">
            <button
              type="button"
              className="btn-ghost !px-2 lg:hidden"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation"
            >
              <MenuIcon size={19} />
            </button>
            <div className="hidden min-w-0 flex-col sm:flex">
              <span className="truncate text-[10.5px] font-semibold uppercase tracking-[0.1em] text-[#3f7fbf]">
                {workspace ? `${workspace.number} — ${workspace.label}` : "DYNAMISM"}
              </span>
              <span className="truncate text-[12px] text-tertiary">
                {workspace?.description ?? "Local-first AI transformation"}
              </span>
            </div>
            <div className="ml-auto flex items-center gap-1.5 sm:gap-2">
              <div className="hidden md:block">
                <SearchBox />
              </div>
              <button
                type="button"
                onClick={toggle}
                className="hidden h-9 items-center gap-1.5 rounded-full border border-[#d9ecff] bg-[#f5f9ff] px-3 text-[12.5px] font-medium text-[#2c5f94] transition-colors hover:bg-[#e6f2ff] xl:flex"
                title="Ask DYNAMISM (Ctrl/Cmd + J)"
              >
                <SparklesIcon size={14} />
                Ask DYNAMISM
              </button>
              <SystemPill />
              <Notifications />
              <div ref={menu} className="relative">
                <button
                  type="button"
                  onClick={() => setMenuOpen((value) => !value)}
                  className="flex h-9 w-9 items-center justify-center rounded-full border border-[#c9e3ff] bg-[#edf6ff] text-[12px] font-semibold text-[#24588f]"
                  aria-label="Profile and workspace menu"
                  aria-expanded={menuOpen}
                >
                  L
                </button>
                {menuOpen ? (
                  <div className="absolute right-0 top-11 w-56 overflow-hidden rounded-xl border border-subtle bg-surface py-1 shadow-popover">
                    <p className="px-3 py-2 text-[11px] text-tertiary">Local workspace · no cloud account</p>
                    <Link href="/settings" className="block px-3 py-2 text-sm text-primary hover:bg-[#edf6ff]">
                      Settings
                    </Link>
                    <Link href="/about" className="block px-3 py-2 text-sm text-primary hover:bg-[#edf6ff]">
                      About DYNAMISM
                    </Link>
                    <Link href="/help" className="block px-3 py-2 text-sm text-primary hover:bg-[#edf6ff]">
                      Help
                    </Link>
                    <div className="my-1 border-t border-subtle" />
                    <Link href="/login" className="block px-3 py-2 text-sm text-primary hover:bg-[#edf6ff]">
                      Local access
                    </Link>
                  </div>
                ) : null}
              </div>
            </div>
          </div>
          <div className="border-t border-subtle px-4 py-2 md:hidden">
            <SearchBox />
          </div>
        </header>
        <main className="app-main min-w-0 flex-1 px-4 pb-24 pt-5 sm:px-6 lg:pb-28">{children}</main>
      </div>
    </div>
  );
}

function SystemPill() {
  const [health, setHealth] = useState<Health | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const result = await api.health();
        if (active) {
          setHealth(result);
          setError(false);
        }
      } catch {
        if (active) {
          setHealth(null);
          setError(true);
        }
      }
    };
    void load();
    const timer = window.setInterval(load, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const ready = !error && health?.status === "ok";
  const label = error ? "API offline" : health ? (ready ? "System ready" : "Needs attention") : "Checking";
  const tone = error ? "#d35c67" : ready ? "#2c9972" : "#c18a3d";

  return (
    <Link
      href="/settings/system"
      className="flex h-9 items-center gap-2 rounded-full border border-subtle bg-white px-2.5 text-[12px] font-medium text-secondary transition-colors hover:bg-[#f5f9ff]"
      title={
        error
          ? "The API is not reachable. Start the local DYNAMISM stack."
          : `System status: ${health?.status ?? "unknown"}. Open system configuration for details.`
      }
    >
      <span aria-hidden className="h-2 w-2 rounded-full" style={{ background: tone }} />
      <span className="hidden lg:inline">{label}</span>
    </Link>
  );
}

function Notifications() {
  const [pending, setPending] = useState(0);
  const [issues, setIssues] = useState(0);

  useEffect(() => {
    let active = true;
    const load = async () => {
      try {
        const [health, queue] = await Promise.all([
          api.health(),
          api.reviewQueue({ status: "AWAITING_HUMAN_REVIEW", limit: 50 }).catch(() => null),
        ]);
        if (!active) return;
        setIssues(Object.values(health.components).filter((component) => component.status !== "ok").length);
        setPending(queue ? queue.count : 0);
      } catch {
        if (active) setIssues(1);
      }
    };
    void load();
    const timer = window.setInterval(load, 30000);
    return () => {
      active = false;
      window.clearInterval(timer);
    };
  }, []);

  const badge = pending > 0 ? pending : issues;
  const label =
    pending > 0
      ? `${pending} version${pending === 1 ? "" : "s"} awaiting review`
      : issues > 0
        ? `${issues} runtime issue${issues === 1 ? "" : "s"}`
        : "Nothing requires attention";
  return (
    <Link
      href={pending > 0 ? "/review" : "/settings/system"}
      className="relative flex h-9 w-9 items-center justify-center rounded-full border border-subtle bg-white text-secondary transition-colors hover:bg-[#f5f9ff] hover:text-primary"
      aria-label={`Notifications: ${label}`}
      title={label}
    >
      <BellIcon size={17} />
      {badge > 0 ? (
        <span className="absolute -right-0.5 -top-0.5 flex h-[16px] min-w-[16px] items-center justify-center rounded-full bg-[#d35c67] px-1 text-[9px] font-bold text-white ring-2 ring-white">
          {badge}
        </span>
      ) : null}
    </Link>
  );
}
