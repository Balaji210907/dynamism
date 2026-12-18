"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from "react";

import { ApiError, api, streamAssistantMessage } from "@/lib/api";
import type { Conversation, Message } from "@/lib/types";

import { ArrowRightIcon, ChatIcon, SendIcon, SparklesIcon } from "../icons";
import { workspaceForPath } from "../workspace-nav";

const CONVERSATION_KEY = "dynamism.ask.conversationId";

interface NavAction {
  label: string;
  href: string;
  description: string;
}

const NAV_RULES: { pattern: RegExp; action: NavAction }[] = [
  {
    pattern: /\b(local model|models?|model hub|ollama|runtime|router)\b/i,
    action: { label: "Open AI Infrastructure", href: "/models", description: "Manage local models, runtime health and the Model Router." },
  },
  {
    pattern: /\b(new transformation|create|convert|conversion|upload|start)\b/i,
    action: { label: "Open Create", href: "/transformations/new", description: "Start a content transformation or a file conversion." },
  },
  {
    pattern: /\b(review|approve|approval|export)\b/i,
    action: { label: "Open Review Queue", href: "/review", description: "Inspect, edit, approve and export generated outputs." },
  },
  {
    pattern: /\b(project|projects)\b/i,
    action: { label: "Open Projects", href: "/projects", description: "Organise tasks, documents and project knowledge." },
  },
  {
    pattern: /\b(deliverable|deliverables|catalogue|catalog)\b/i,
    action: { label: "Open Deliverables", href: "/deliverables", description: "Browse the deliverable catalogue and supported formats." },
  },
  {
    pattern: /\b(document|documents|source|library)\b/i,
    action: { label: "Open Documents", href: "/documents", description: "Find source documents and their processing state." },
  },
  {
    pattern: /\b(output|outputs|artifact|artifacts)\b/i,
    action: { label: "Open Outputs", href: "/outputs", description: "Find generated artifacts and their validation state." },
  },
  {
    pattern: /\b(template|templates)\b/i,
    action: { label: "Open Templates", href: "/templates", description: "Inspect layout templates bound to deliverables." },
  },
  {
    pattern: /\b(knowledge|rag|retrieval|index|playground)\b/i,
    action: { label: "Open Knowledge", href: "/knowledge", description: "Index sources and test grounded retrieval." },
  },
  {
    pattern: /\b(evidence|claim|claims|ces)\b/i,
    action: { label: "Open Evidence Center", href: "/evidence", description: "Inspect evidence, claims and contradictions." },
  },
  {
    pattern: /\b(agent|agents)\b/i,
    action: { label: "Open Agents", href: "/agents", description: "Inspect specialist agents and run them." },
  },
  {
    pattern: /\b(skill|skills)\b/i,
    action: { label: "Open Skills", href: "/skills", description: "Inspect reusable skills and their contracts." },
  },
  {
    pattern: /\b(workflow|orchestrat|multi-agent|pipeline)\b/i,
    action: { label: "Open Orchestrator", href: "/orchestrator", description: "Plan and run multi-agent workflows." },
  },
  {
    pattern: /\b(security|access|policy|policies|privacy)\b/i,
    action: { label: "Open Security Center", href: "/security", description: "Inspect security findings, gates and policies." },
  },
  {
    pattern: /\b(audit|log|logs|activity)\b/i,
    action: { label: "Open Audit Logs", href: "/audit", description: "Review security events and review activity." },
  },
  {
    pattern: /\b(evaluation|evaluations|quality|benchmark|metrics)\b/i,
    action: { label: "Open Evaluations", href: "/evaluations", description: "Inspect measured runtime and quality information." },
  },
  {
    pattern: /\b(analytics|usage|statistics|stats)\b/i,
    action: { label: "Open Analytics", href: "/analytics", description: "View local metrics and workspace counts." },
  },
  {
    pattern: /\b(settings?|configuration|system)\b/i,
    action: { label: "Open Settings", href: "/settings", description: "Inspect local configuration and system readiness." },
  },
];

function navigationFor(text: string): NavAction | null {
  for (const rule of NAV_RULES) {
    if (rule.pattern.test(text)) return rule.action;
  }
  return null;
}

function quickPromptsFor(pathname: string): string[] {
  if (pathname === "/transformations/new") {
    return ["Which deliverable should I choose?", "Explain the configuration options.", "How do I start a technical report?"];
  }
  if (pathname.startsWith("/tasks") || pathname.startsWith("/transformations")) {
    return ["Explain the processing stages.", "Why is my output still a draft?", "Where do I approve and export?"];
  }
  if (pathname.startsWith("/documents") || pathname.startsWith("/outputs") || pathname.startsWith("/deliverables")) {
    return ["Help me find an output.", "Which formats are supported?", "What is the difference between a deliverable and a file conversion?"];
  }
  if (pathname.startsWith("/models")) {
    return ["Explain model compatibility.", "What do runtime diagnostics mean?", "How does the Model Router choose a model?"];
  }
  if (pathname.startsWith("/review") || pathname.startsWith("/security") || pathname.startsWith("/evaluations")) {
    return ["Explain this review warning.", "What does approval mean?", "How do I export an approved version?"];
  }
  return ["What can DYNAMISM do?", "How do I create a technical report?", "Where can I manage my local models?"];
}

interface AskContextValue {
  open: boolean;
  setOpen: (value: boolean) => void;
  toggle: () => void;
  conversations: Conversation[];
  activeId: string | null;
  setActiveId: (id: string | null) => void;
  messages: Message[];
  streaming: string | null;
  busy: boolean;
  error: string | null;
  setError: (value: string | null) => void;
  send: (content: string) => Promise<void>;
  newConversation: () => Promise<void>;
  refreshConversations: () => Promise<void>;
  suggestedAction: NavAction | null;
  setSuggestedAction: (value: NavAction | null) => void;
  quickPrompts: string[];
  pathname: string;
}

const AskContext = createContext<AskContextValue | null>(null);

export function AskDynamismProvider({ children }: { children: ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpenState] = useState(false);
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveIdState] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [streaming, setStreaming] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [suggestedAction, setSuggestedAction] = useState<NavAction | null>(null);
  const loaded = useRef(false);
  const activeRef = useRef<string | null>(null);

  activeRef.current = activeId;

  useEffect(() => {
    const shifted = open && pathname !== "/assistant";
    if (shifted) document.documentElement.dataset.assistantOpen = "true";
    else delete document.documentElement.dataset.assistantOpen;
    return () => {
      delete document.documentElement.dataset.assistantOpen;
    };
  }, [open, pathname]);

  const persistActive = useCallback((id: string | null) => {
    activeRef.current = id;
    setActiveIdState(id);
    try {
      if (id) window.localStorage.setItem(CONVERSATION_KEY, id);
      else window.localStorage.removeItem(CONVERSATION_KEY);
    } catch {
      // Storage can be blocked; the session still works in memory.
    }
  }, []);

  const refreshConversations = useCallback(async () => {
    try {
      const result = await api.listConversations();
      setConversations(result.items);
      let stored: string | null = null;
      try {
        stored = window.localStorage.getItem(CONVERSATION_KEY);
      } catch {
        stored = null;
      }
      const current = activeRef.current;
      if (current && result.items.some((item) => item.id === current)) {
        // keep current
      } else if (stored && result.items.some((item) => item.id === stored)) {
        persistActive(stored);
      } else if (result.items.length > 0 && !current) {
        persistActive(result.items[0].id);
      }
    } catch {
      // The assistant remains usable for prompts; sending will show the real error.
    }
  }, [persistActive]);

  useEffect(() => {
    if (loaded.current) return;
    loaded.current = true;
    void refreshConversations();
  }, [refreshConversations]);

  useEffect(() => {
    if (!activeId) {
      setMessages([]);
      return;
    }
    let active = true;
    api
      .getConversation(activeId)
      .then((conversation) => {
        if (active) setMessages(conversation.messages ?? []);
      })
      .catch(() => {
        if (active) setError("Could not open this conversation.");
      });
    return () => {
      active = false;
    };
  }, [activeId]);

  // Keep the panel and the full page in sync when another tab or component changes conversation.
  useEffect(() => {
    const onStorage = (event: StorageEvent) => {
      if (event.key === CONVERSATION_KEY) {
        const next = event.newValue;
        if (next && next !== activeRef.current) {
          activeRef.current = next;
          setActiveIdState(next);
        }
      }
    };
    window.addEventListener("storage", onStorage);
    return () => window.removeEventListener("storage", onStorage);
  }, []);

  const setActiveId = useCallback(
    (id: string | null) => {
      setError(null);
      persistActive(id);
    },
    [persistActive],
  );

  const setOpen = useCallback((value: boolean) => setOpenState(value), []);
  const toggle = useCallback(() => setOpenState((value) => !value), []);

  const newConversation = useCallback(async () => {
    try {
      const created = await api.createConversation("New conversation");
      setConversations((current) => [created, ...current]);
      persistActive(created.id);
      setMessages([]);
      setError(null);
    } catch (cause) {
      setError(cause instanceof ApiError ? cause.message : "Could not create a conversation.");
    }
  }, [persistActive]);

  const send = useCallback(
    async (raw: string) => {
      const content = raw.trim();
      if (!content || busy) return;
      setBusy(true);
      setError(null);
      setStreaming("");
      const action = navigationFor(content);
      setSuggestedAction(action);
      try {
        let conversationId = activeRef.current;
        if (!conversationId) {
          const created = await api.createConversation(content.slice(0, 60) || "New conversation");
          setConversations((current) => [created, ...current]);
          persistActive(created.id);
          conversationId = created.id;
        }
        const workspace = workspaceForPath(pathname);
        const contextLabel = workspace
          ? `[Context: ${workspace.label} workspace, page ${pathname}]`
          : `[Context: page ${pathname}]`;
        const message = `${contextLabel}\n${content}`;
        // Show the user's own text immediately while the stream runs.
        const temp: Message = {
          id: `temp-${Date.now()}`,
          seq: -1,
          role: "user",
          content,
          provider: "user",
          is_mock: false,
          created_at: new Date().toISOString(),
        };
        setMessages((current) => [...current, temp]);
        await streamAssistantMessage(conversationId, message, (delta) => {
          setStreaming((current) => (current ?? "") + delta);
        });
        const refreshed = await api.getConversation(conversationId);
        setMessages(refreshed.messages ?? []);
        const listing = await api.listConversations().catch(() => null);
        if (listing) setConversations(listing.items);
      } catch (cause) {
        if (cause instanceof ApiError) {
          setError(
            cause.status === 0
              ? "The local API is not reachable. Start the DYNAMISM stack and try again."
              : cause.message,
          );
        } else {
          setError("The local model did not answer. Check that the model gateway is running and a model is enabled.");
        }
        const conversationId = activeRef.current;
        if (conversationId) {
          const refreshed = await api.getConversation(conversationId).catch(() => null);
          if (refreshed) setMessages(refreshed.messages ?? []);
        }
      } finally {
        setStreaming(null);
        setBusy(false);
      }
    },
    [busy, pathname, persistActive],
  );

  // Close the side panel when navigating to the full assistant workspace.
  useEffect(() => {
    if (pathname === "/assistant") setOpenState(false);
  }, [pathname]);

  // Keyboard shortcut: Ctrl/Cmd + J opens Ask DYNAMISM.
  useEffect(() => {
    const onKey = (event: KeyboardEvent) => {
      if ((event.metaKey || event.ctrlKey) && event.key.toLowerCase() === "j") {
        event.preventDefault();
        setOpenState((value) => !value);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  const value = useMemo<AskContextValue>(
    () => ({
      open,
      setOpen,
      toggle,
      conversations,
      activeId,
      setActiveId,
      messages,
      streaming,
      busy,
      error,
      setError,
      send,
      newConversation,
      refreshConversations,
      suggestedAction,
      setSuggestedAction,
      quickPrompts: quickPromptsFor(pathname),
      pathname,
    }),
    [
      open,
      setOpen,
      toggle,
      conversations,
      activeId,
      setActiveId,
      messages,
      streaming,
      busy,
      error,
      send,
      newConversation,
      refreshConversations,
      suggestedAction,
      pathname,
    ],
  );

  return (
    <AskContext.Provider value={value}>
      {children}
      <AskLauncher />
      <AskSidePanel />
    </AskContext.Provider>
  );
}

export function useAskDynamism(): AskContextValue {
  const context = useContext(AskContext);
  if (!context) throw new Error("useAskDynamism must be used inside AskDynamismProvider");
  return context;
}

function AskLauncher() {
  const { open, toggle, pathname } = useAskDynamism();
  if (pathname === "/assistant" || open) return null;
  return (
    <button
      type="button"
      onClick={toggle}
      className="fixed bottom-5 right-5 z-40 flex items-center gap-2 rounded-full border border-[#c9e3ff] bg-white px-4 py-2.5 text-sm font-semibold text-[#24588f] shadow-[0_10px_30px_rgba(126,181,236,0.35)] transition-transform hover:-translate-y-0.5 hover:bg-[#f5f9ff]"
      aria-label="Ask DYNAMISM"
      title="Ask DYNAMISM (Ctrl/Cmd + J)"
    >
      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-[#e6f2ff] text-[#3f7fbf]">
        <SparklesIcon size={15} />
      </span>
      Ask DYNAMISM
    </button>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";
  const provider = message.provider === "user" ? "you" : message.is_mock ? "test provider" : "local model";
  const visibleContent = isUser ? message.content.replace(/^\[Context:[^\]]*\]\n?/, "") : message.content;
  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={`max-w-[88%] rounded-2xl px-3.5 py-2.5 text-[13px] leading-relaxed ${
          isUser ? "rounded-br-md bg-[#e6f2ff] text-[#24415f]" : "rounded-bl-md border border-subtle bg-white text-primary"
        }`}
      >
        <p className="whitespace-pre-wrap break-words">{visibleContent}</p>
        <p className={`mt-1.5 text-[10px] ${isUser ? "text-[#6b8fb5]" : "text-tertiary"}`}>
          {provider}
          {message.created_at ? ` · ${new Date(message.created_at).toLocaleTimeString()}` : ""}
        </p>
      </div>
    </div>
  );
}

export function AssistantMessages({ compact = false }: { compact?: boolean }) {
  const { messages, streaming, busy, error } = useAskDynamism();
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages, streaming]);

  return (
    <div ref={scroller} className={`flex-1 space-y-3 overflow-y-auto ${compact ? "p-3.5" : "p-5"}`}>
      {messages.length === 0 && streaming === null ? (
        <div className="flex h-full flex-col items-center justify-center gap-2 text-center">
          <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-[#edf6ff] text-[#3f7fbf]">
            <ChatIcon size={19} />
          </span>
          <p className="text-sm font-medium text-primary">Ask about DYNAMISM or your work.</p>
          <p className="max-w-xs text-xs text-secondary">
            Answers use the local Model Router. Nothing leaves this machine.
          </p>
        </div>
      ) : null}
      {messages.map((message) => (
        <MessageBubble key={message.id} message={message} />
      ))}
      {streaming !== null ? (
        <div className="flex justify-start">
          <div className="max-w-[88%] rounded-2xl rounded-bl-md border border-subtle bg-white px-3.5 py-2.5 text-[13px] leading-relaxed text-primary">
            <p className="whitespace-pre-wrap break-words">{streaming || "…"}</p>
            <p className="mt-1.5 text-[10px] text-tertiary">local model · streaming</p>
          </div>
        </div>
      ) : null}
      {busy && streaming === null ? <p className="text-[11px] text-tertiary">Thinking locally…</p> : null}
      {error ? <p className="rounded-control bg-[#fff1f2] px-3 py-2 text-xs text-[var(--danger)]">{error}</p> : null}
    </div>
  );
}

export function AssistantComposer({ compact = false }: { compact?: boolean }) {
  const { send, busy, quickPrompts } = useAskDynamism();
  const [draft, setDraft] = useState("");
  const submit = async (value?: string) => {
    const text = (value ?? draft).trim();
    if (!text || busy) return;
    if (!value) setDraft("");
    await send(text);
  };
  return (
    <div className={`border-t border-subtle bg-white ${compact ? "p-3" : "p-4"}`}>
      {quickPrompts.length > 0 ? (
        <div className="mb-2 flex flex-wrap gap-1.5">
          {quickPrompts.map((prompt) => (
            <button
              key={prompt}
              type="button"
              onClick={() => void submit(prompt)}
              disabled={busy}
              className="rounded-full border border-[#d9ecff] bg-[#f5f9ff] px-2.5 py-1 text-[11px] font-medium text-[#3a6fa5] transition-colors hover:bg-[#e6f2ff] disabled:opacity-50"
            >
              {prompt}
            </button>
          ))}
        </div>
      ) : null}
      <div className="flex items-end gap-2">
        <textarea
          className="field mt-0 min-h-[44px] flex-1 resize-none"
          placeholder="Ask DYNAMISM…"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={(event) => {
            if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
              event.preventDefault();
              void submit();
            }
          }}
          aria-label="Message DYNAMISM"
        />
        <button
          type="button"
          className="btn-primary h-[44px] shrink-0"
          onClick={() => void submit()}
          disabled={busy || !draft.trim()}
        >
          <SendIcon size={15} />
          Send
        </button>
      </div>
      <p className="mt-1.5 text-[10.5px] text-tertiary">Ctrl/Cmd + Enter to send · Ctrl/Cmd + J opens the assistant anywhere.</p>
    </div>
  );
}

export function AssistantActionCard({ action }: { action: NavAction }) {
  return (
    <div className="mx-3.5 mb-2 flex items-center justify-between gap-3 rounded-xl border border-[#d9ecff] bg-[#f5f9ff] px-3 py-2.5">
      <div className="min-w-0">
        <p className="text-xs font-semibold text-[#24588f]">{action.label}</p>
        <p className="truncate text-[11px] text-secondary">{action.description}</p>
      </div>
      <Link href={action.href} className="btn-primary shrink-0 !px-2.5 !py-1.5 text-xs">
        Open
        <ArrowRightIcon size={13} />
      </Link>
    </div>
  );
}

function AskSidePanel() {
  const { open, setOpen, suggestedAction, pathname, setError } = useAskDynamism();
  if (!open || pathname === "/assistant") return null;
  return (
    <div className="fixed inset-x-0 bottom-0 top-0 z-50 flex justify-end sm:inset-auto sm:bottom-5 sm:right-5 sm:top-auto">
      <button
        type="button"
        className="absolute inset-0 bg-[#29394d]/10 sm:hidden"
        aria-label="Close assistant"
        onClick={() => setOpen(false)}
      />
      <section
        className="fade-up relative flex h-full w-full max-w-[400px] flex-col overflow-hidden border border-subtle bg-surface shadow-popover sm:h-[600px] sm:max-h-[calc(100vh-40px)] sm:rounded-2xl"
        aria-label="Ask DYNAMISM chat panel"
      >
        <header className="flex items-center gap-2.5 border-b border-subtle bg-[#fafcff] px-4 py-3">
          <span className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#e6f2ff] text-[#3f7fbf]">
            <SparklesIcon size={16} />
          </span>
          <div className="min-w-0 flex-1">
            <p className="text-sm font-semibold text-primary">Ask DYNAMISM</p>
            <p className="truncate text-[11px] text-tertiary">Local model companion · your page: {pathname}</p>
          </div>
          <Link
            href="/assistant"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-secondary hover:bg-[#edf6ff] hover:text-primary"
            title="Expand to full assistant"
            aria-label="Expand to full assistant"
            onClick={() => setError(null)}
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
              <path d="M8 3H3v5M16 3h5v5M8 21H3v-5M16 21h5v-5" strokeLinecap="round" strokeLinejoin="round" />
            </svg>
          </Link>
          <button
            type="button"
            className="flex h-8 w-8 items-center justify-center rounded-lg text-secondary hover:bg-[#edf6ff] hover:text-primary"
            onClick={() => setOpen(false)}
            aria-label="Close assistant"
            title="Close"
          >
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" aria-hidden>
              <path d="M5 5l14 14M19 5 5 19" strokeLinecap="round" />
            </svg>
          </button>
        </header>
        <AssistantMessages compact />
        {suggestedAction ? <AssistantActionCard action={suggestedAction} /> : null}
        <AssistantComposer compact />
      </section>
    </div>
  );
}

// Re-export router for callers that only need the hook type.
export { useRouter };
