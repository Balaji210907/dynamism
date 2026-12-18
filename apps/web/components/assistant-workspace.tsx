"use client";

import Link from "next/link";
import { useEffect, useRef, useState } from "react";

import { ApiError, api, streamAssistantMessage } from "@/lib/api";
import type { AgentEntry } from "@/lib/agent-types";
import type { Conversation, Message, Project, Task } from "@/lib/types";

import { SendIcon } from "./icons";

function providerLabel(message: Message): string {
  if (message.provider === "user") return "you";
  if (message.is_mock) return "test provider · no model";
  return "local model";
}

export function AssistantWorkspace() {
  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<Message[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const [streaming, setStreaming] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [agentOpen, setAgentOpen] = useState(false);
  const [agentList, setAgentList] = useState<AgentEntry[]>([]);
  const [chatProjects, setChatProjects] = useState<Project[]>([]);
  const [chatTasks, setChatTasks] = useState<Task[]>([]);
  const [chatAgentId, setChatAgentId] = useState("");
  const [chatProjectId, setChatProjectId] = useState("");
  const [chatTaskId, setChatTaskId] = useState("");
  const [chatInstruction, setChatInstruction] = useState("");
  const [chatAuto, setChatAuto] = useState(false);
  const [agentBusy, setAgentBusy] = useState(false);
  const [workflowOpen, setWorkflowOpen] = useState(false);
  const [wfProjects, setWfProjects] = useState<Project[]>([]);
  const [wfTasks, setWfTasks] = useState<Task[]>([]);
  const [wfProjectId, setWfProjectId] = useState("");
  const [wfTaskId, setWfTaskId] = useState("");
  const [wfObjective, setWfObjective] = useState("");
  const [wfRequireApproval, setWfRequireApproval] = useState(false);
  const [wfAutoStart, setWfAutoStart] = useState(true);
  const [wfBusy, setWfBusy] = useState(false);
  const [wfLastId, setWfLastId] = useState<string | null>(null);
  const [transformOpen, setTransformOpen] = useState(false);
  const [tfProjects, setTfProjects] = useState<Project[]>([]);
  const [tfTasks, setTfTasks] = useState<Task[]>([]);
  const [tfProjectId, setTfProjectId] = useState("");
  const [tfTaskId, setTfTaskId] = useState("");
  const [tfRequest, setTfRequest] = useState("");
  const [tfBusy, setTfBusy] = useState(false);
  const [tfLastId, setTfLastId] = useState<string | null>(null);
  const scroller = useRef<HTMLDivElement>(null);

  useEffect(() => {
    let active = true;
    api
      .listConversations()
      .then((result) => {
        if (!active) return;
        setConversations(result.items);
        if (result.items.length > 0) setActiveId(result.items[0].id);
      })
      .catch(() => {
        if (active) setError("Cannot load conversations. Is the API running?");
      });
    return () => {
      active = false;
    };
  }, []);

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

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight });
  }, [messages, streaming]);

  useEffect(() => {
    if (!agentOpen) return;
    let active = true;
    Promise.all([api.listAgents(), api.listProjects()])
      .then(([agentResult, projectResult]) => {
        if (!active) return;
        setAgentList(agentResult.items);
        setChatProjects(projectResult.items);
        if (agentResult.items.length > 0) setChatAgentId((current) => current || agentResult.items[0].id);
        if (projectResult.items.length > 0) setChatProjectId((current) => current || projectResult.items[0].id);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [agentOpen]);

  useEffect(() => {
    if (!chatProjectId) {
      setChatTasks([]);
      setChatTaskId("");
      return;
    }
    let active = true;
    api
      .listTasks(chatProjectId)
      .then((result) => {
        if (!active) return;
        setChatTasks(result.items);
        setChatTaskId(result.items[0]?.id ?? "");
      })
      .catch(() => {
        if (active) setChatTaskId("");
      });
    return () => {
      active = false;
    };
  }, [chatProjectId]);

  useEffect(() => {
    if (!transformOpen) return;
    let active = true;
    api
      .listProjects()
      .then((projectResult) => {
        if (!active) return;
        setTfProjects(projectResult.items);
        if (projectResult.items.length > 0) setTfProjectId((current) => current || projectResult.items[0].id);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [transformOpen]);

  useEffect(() => {
    if (!tfProjectId) {
      setTfTasks([]);
      setTfTaskId("");
      return;
    }
    let active = true;
    api
      .listTasks(tfProjectId)
      .then((result) => {
        if (!active) return;
        setTfTasks(result.items);
        setTfTaskId(result.items[0]?.id ?? "");
      })
      .catch(() => {
        if (active) setTfTaskId("");
      });
    return () => {
      active = false;
    };
  }, [tfProjectId]);

  useEffect(() => {
    if (!workflowOpen) return;
    let active = true;
    api
      .listProjects()
      .then((projectResult) => {
        if (!active) return;
        setWfProjects(projectResult.items);
        if (projectResult.items.length > 0) setWfProjectId((current) => current || projectResult.items[0].id);
      })
      .catch(() => undefined);
    return () => {
      active = false;
    };
  }, [workflowOpen]);

  useEffect(() => {
    if (!wfProjectId) {
      setWfTasks([]);
      setWfTaskId("");
      return;
    }
    let active = true;
    api
      .listTasks(wfProjectId)
      .then((result) => {
        if (!active) return;
        setWfTasks(result.items);
        setWfTaskId(result.items[0]?.id ?? "");
      })
      .catch(() => {
        if (active) setWfTaskId("");
      });
    return () => {
      active = false;
    };
  }, [wfProjectId]);

  const runChatTransformation = async () => {
    if (!activeId || !tfProjectId || !tfTaskId || !tfRequest.trim() || tfBusy) return;
    setTfBusy(true);
    setError(null);
    try {
      const result = await api.runChatTransformation(activeId, {
        project_id: tfProjectId,
        task_id: tfTaskId,
        request: tfRequest.trim(),
      });
      setTfLastId(result.transformation?.id ?? null);
      const refreshed = await api.getConversation(activeId);
      setMessages(refreshed.messages ?? []);
      if (result.accepted) setTfRequest("");
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? `${cause.code}: ${cause.message}`
          : "The transformation request failed. Check the project, task and sources.",
      );
      const refreshed = await api.getConversation(activeId).catch(() => null);
      if (refreshed) setMessages(refreshed.messages ?? []);
    } finally {
      setTfBusy(false);
    }
  };

  const runChatWorkflow = async () => {
    if (!activeId || !wfProjectId || !wfTaskId || !wfObjective.trim() || wfBusy) return;
    setWfBusy(true);
    setError(null);
    try {
      const result = await api.runChatWorkflow(activeId, {
        project_id: wfProjectId,
        task_id: wfTaskId,
        objective: wfObjective.trim(),
        require_approval: wfRequireApproval,
        auto_start: wfAutoStart,
      });
      setWfLastId(result.workflow.id);
      const refreshed = await api.getConversation(activeId);
      setMessages(refreshed.messages ?? []);
      setWfObjective("");
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? `${cause.code}: ${cause.message}`
          : "The workflow request failed. Check the project, task and local planner.",
      );
      const refreshed = await api.getConversation(activeId).catch(() => null);
      if (refreshed) setMessages(refreshed.messages ?? []);
    } finally {
      setWfBusy(false);
    }
  };

  const runChatAgent = async () => {
    if (!activeId || !chatAgentId || !chatProjectId || !chatTaskId || !chatInstruction.trim() || agentBusy) return;
    setAgentBusy(true);
    setError(null);
    try {
      await api.runChatAgent(activeId, chatAgentId, {
        project_id: chatProjectId,
        task_id: chatTaskId,
        instruction: chatInstruction.trim(),
        auto_add_skills: chatAuto,
      });
      const refreshed = await api.getConversation(activeId);
      setMessages(refreshed.messages ?? []);
      setChatInstruction("");
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? `${cause.code}: ${cause.message}`
          : "The agent request failed. Check the project, task and local model.",
      );
      const refreshed = await api.getConversation(activeId).catch(() => null);
      if (refreshed) setMessages(refreshed.messages ?? []);
    } finally {
      setAgentBusy(false);
    }
  };

  const newConversation = async () => {
    try {
      const created = await api.createConversation("New conversation");
      setConversations((current) => [created, ...current]);
      setActiveId(created.id);
      setMessages([]);
    } catch {
      setError("Could not create a conversation.");
    }
  };

  const send = async () => {
    if (!activeId || !draft.trim() || busy) return;
    const content = draft.trim();
    setDraft("");
    setBusy(true);
    setStreaming("");
    setError(null);
    try {
      await streamAssistantMessage(activeId, content, (delta) => {
        setStreaming((current) => (current ?? "") + delta);
      });
      const refreshed = await api.getConversation(activeId);
      setMessages(refreshed.messages ?? []);
    } catch (cause) {
      if (cause instanceof ApiError) {
        setError(cause.message);
      } else {
        setError("The local model did not answer. Check that the gateway is running and a model is enabled.");
      }
      const refreshed = await api.getConversation(activeId).catch(() => null);
      if (refreshed) setMessages(refreshed.messages ?? []);
    } finally {
      setStreaming(null);
      setBusy(false);
    }
  };

  return (
    <div className="grid gap-4 lg:grid-cols-[260px_1fr]">
      <aside className="card flex flex-col p-3">
        <div className="flex items-center justify-between">
          <h2 className="panel-title">Conversations</h2>
          <button type="button" className="btn-ghost" onClick={newConversation}>
            New
          </button>
        </div>
        <div className="mt-3 flex flex-col gap-1">
          {conversations.length === 0 ? (
            <p className="text-xs text-tertiary">No conversations yet.</p>
          ) : null}
          {conversations.map((conversation) => (
            <button
              key={conversation.id}
              type="button"
              onClick={() => setActiveId(conversation.id)}
              className={`rounded-control px-2 py-2 text-left text-sm ${
                activeId === conversation.id
                  ? "bg-[var(--accent-subtle)] text-[var(--accent)]"
                  : "text-secondary hover:bg-[var(--bg-canvas)]"
              }`}
            >
              <span className="block truncate font-medium">{conversation.title}</span>
              <span className="block text-[11px] text-tertiary">
                {conversation.updated_at ? new Date(conversation.updated_at).toLocaleString() : ""}
              </span>
            </button>
          ))}
        </div>
      </aside>

      <section className="card flex min-h-[60vh] flex-col">
        <div className="flex flex-wrap items-start justify-between gap-2 border-b border-subtle px-4 py-3">
          <div>
            <h2 className="panel-title">Chat Workspace</h2>
            <p className="text-xs text-secondary">
              Answers come from the local Model Router. No prompt leaves this machine, and the
              assistant cannot start tasks, approve work or export files.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <button
              type="button"
              className="btn-secondary !py-1.5 text-xs"
              onClick={() => setTransformOpen((value) => !value)}
              disabled={!activeId}
            >
              {transformOpen ? "Hide transformation panel" : "Start transformation"}
            </button>
            <button
              type="button"
              className="btn-secondary !py-1.5 text-xs"
              onClick={() => setWorkflowOpen((value) => !value)}
              disabled={!activeId}
            >
              {workflowOpen ? "Hide workflow panel" : "Submit workflow"}
            </button>
            <button
              type="button"
              className="btn-secondary !py-1.5 text-xs"
              onClick={() => setAgentOpen((value) => !value)}
              disabled={!activeId}
            >
              {agentOpen ? "Hide specialist agent" : "Run specialist agent"}
            </button>
          </div>
        </div>
        {transformOpen ? (
          <div className="space-y-2 border-b border-subtle bg-[var(--bg-canvas)] p-3">
            <p className="text-[11px] text-secondary">
              Explicit choice only: the backend resolves the deliverable from your request, starts the same
              transformation pipeline and stores the result in this conversation. The chat model cannot start a
              transformation by itself.
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="tf-chat-project">
                  Project
                </label>
                <select
                  id="tf-chat-project"
                  className="field mt-1"
                  value={tfProjectId}
                  onChange={(event) => setTfProjectId(event.target.value)}
                >
                  {tfProjects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="tf-chat-task">
                  Task
                </label>
                <select
                  id="tf-chat-task"
                  className="field mt-1"
                  value={tfTaskId}
                  onChange={(event) => setTfTaskId(event.target.value)}
                >
                  {tfTasks.length === 0 ? <option value="">No task in this project</option> : null}
                  {tfTasks.map((task) => (
                    <option key={task.id} value={task.id}>
                      {task.title}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className="label" htmlFor="tf-chat-request">
                Deliverable request
              </label>
              <textarea
                id="tf-chat-request"
                className="field mt-1 min-h-[60px]"
                value={tfRequest}
                maxLength={4000}
                onChange={(event) => setTfRequest(event.target.value)}
                placeholder="Convert this source into an executive summary and a management presentation."
              />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <button
                type="button"
                className="btn-primary !py-1.5 text-xs"
                onClick={() => void runChatTransformation()}
                disabled={tfBusy || !tfProjectId || !tfTaskId || !tfRequest.trim()}
              >
                {tfBusy ? "Starting…" : "Start transformation"}
              </button>
              {tfLastId ? (
                <Link href="/deliverables" className="text-xs text-[var(--accent)]">
                  Open in Deliverables
                </Link>
              ) : null}
            </div>
          </div>
        ) : null}
        {workflowOpen ? (
          <div className="space-y-2 border-b border-subtle bg-[var(--bg-canvas)] p-3">
            <p className="text-[11px] text-secondary">
              Explicit choice only: the backend plans and validates a multi-agent workflow for this
              conversation. The plan may need your approval. The chat model cannot start or approve a
              workflow by itself.
            </p>
            <div className="grid gap-2 sm:grid-cols-2">
              <div>
                <label className="label" htmlFor="wf-chat-project">
                  Project
                </label>
                <select
                  id="wf-chat-project"
                  className="field mt-1"
                  value={wfProjectId}
                  onChange={(event) => setWfProjectId(event.target.value)}
                >
                  {wfProjects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="wf-chat-task">
                  Task
                </label>
                <select
                  id="wf-chat-task"
                  className="field mt-1"
                  value={wfTaskId}
                  onChange={(event) => setWfTaskId(event.target.value)}
                >
                  {wfTasks.length === 0 ? <option value="">No task in this project</option> : null}
                  {wfTasks.map((task) => (
                    <option key={task.id} value={task.id}>
                      {task.title}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className="label" htmlFor="wf-chat-objective">
                Objective
              </label>
              <textarea
                id="wf-chat-objective"
                className="field mt-1 min-h-[60px]"
                value={wfObjective}
                maxLength={8000}
                onChange={(event) => setWfObjective(event.target.value)}
                placeholder="Analyse the sources, review quality and prepare a summary."
              />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
                <input
                  type="checkbox"
                  checked={wfRequireApproval}
                  onChange={(event) => setWfRequireApproval(event.target.checked)}
                />
                Require my approval
              </label>
              <label className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
                <input
                  type="checkbox"
                  checked={wfAutoStart}
                  onChange={(event) => setWfAutoStart(event.target.checked)}
                />
                Start when no approval is needed
              </label>
              <button
                type="button"
                className="btn-primary !py-1.5 text-xs"
                onClick={() => void runChatWorkflow()}
                disabled={wfBusy || !wfProjectId || !wfTaskId || !wfObjective.trim()}
              >
                {wfBusy ? "Submitting…" : "Submit workflow"}
              </button>
              {wfLastId ? (
                <Link href="/workflows" className="text-xs text-[var(--accent)]">
                  Open in Workflows
                </Link>
              ) : null}
            </div>
          </div>
        ) : null}
        {agentOpen ? (
          <div className="space-y-2 border-b border-subtle bg-[var(--bg-canvas)] p-3">
            <p className="text-[11px] text-secondary">
              Explicit choice only: the backend runs one registered agent and stores its actual status in
              this conversation. The chat model cannot start an agent or a tool.
            </p>
            <div className="grid gap-2 sm:grid-cols-3">
              <div>
                <label className="label" htmlFor="chat-agent">
                  Agent
                </label>
                <select
                  id="chat-agent"
                  className="field mt-1"
                  value={chatAgentId}
                  onChange={(event) => setChatAgentId(event.target.value)}
                >
                  {agentList.map((agent) => (
                    <option key={agent.id} value={agent.id} disabled={!agent.can_execute}>
                      {agent.name} ({agent.state})
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="chat-project">
                  Project
                </label>
                <select
                  id="chat-project"
                  className="field mt-1"
                  value={chatProjectId}
                  onChange={(event) => setChatProjectId(event.target.value)}
                >
                  {chatProjects.map((project) => (
                    <option key={project.id} value={project.id}>
                      {project.name}
                    </option>
                  ))}
                </select>
              </div>
              <div>
                <label className="label" htmlFor="chat-task">
                  Task
                </label>
                <select
                  id="chat-task"
                  className="field mt-1"
                  value={chatTaskId}
                  onChange={(event) => setChatTaskId(event.target.value)}
                >
                  {chatTasks.length === 0 ? <option value="">No task in this project</option> : null}
                  {chatTasks.map((task) => (
                    <option key={task.id} value={task.id}>
                      {task.title}
                    </option>
                  ))}
                </select>
              </div>
            </div>
            <div>
              <label className="label" htmlFor="chat-agent-instruction">
                Instruction
              </label>
              <textarea
                id="chat-agent-instruction"
                className="field mt-1 min-h-[60px]"
                value={chatInstruction}
                maxLength={8000}
                onChange={(event) => setChatInstruction(event.target.value)}
                placeholder="What should the agent do with this task?"
              />
            </div>
            <div className="flex flex-wrap items-center gap-3">
              <label className="flex cursor-pointer items-center gap-2 text-xs text-secondary">
                <input type="checkbox" checked={chatAuto} onChange={(event) => setChatAuto(event.target.checked)} />
                Auto-add compatible suggested skills
              </label>
              <button
                type="button"
                className="btn-primary !py-1.5 text-xs"
                onClick={() => void runChatAgent()}
                disabled={agentBusy || !chatTaskId || !chatAgentId || !chatInstruction.trim()}
              >
                {agentBusy ? "Agent running…" : "Run agent"}
              </button>
            </div>
          </div>
        ) : null}
        <div ref={scroller} className="flex-1 space-y-3 overflow-y-auto p-4">
          {messages.length === 0 && streaming === null ? (
            <div className="flex h-full items-center justify-center text-sm text-tertiary">
              Start a conversation to ask about DYNAMISM.
            </div>
          ) : null}
          {messages.map((message) => (
            <div
              key={message.id}
              className={`flex ${message.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[80%] rounded-card px-3 py-2 text-sm ${
                  message.role === "user"
                    ? "bg-[var(--accent)] text-white"
                    : "bg-[var(--bg-canvas)] text-primary"
                }`}
              >
                <p className="whitespace-pre-wrap">{message.content}</p>
                <p className="mt-1 text-[10px] opacity-70">
                  {providerLabel(message)} ·{" "}
                  {message.created_at ? new Date(message.created_at).toLocaleTimeString() : ""}
                </p>
              </div>
            </div>
          ))}
          {streaming !== null ? (
            <div className="flex justify-start">
              <div className="max-w-[80%] rounded-card bg-[var(--bg-canvas)] px-3 py-2 text-sm text-primary">
                <p className="whitespace-pre-wrap">{streaming || "…"}</p>
                <p className="mt-1 text-[10px] opacity-70">local model · streaming</p>
              </div>
            </div>
          ) : null}
        </div>
        <div className="border-t border-subtle p-3">
          {error ? <p className="mb-2 text-xs text-[var(--danger)]">{error}</p> : null}
          <div className="flex gap-2">
            <textarea
              className="field mt-0 min-h-[44px] flex-1 resize-none"
              placeholder="Ask something…"
              value={draft}
              onChange={(event) => setDraft(event.target.value)}
              onKeyDown={(event) => {
                if (event.key === "Enter" && (event.metaKey || event.ctrlKey)) {
                  event.preventDefault();
                  void send();
                }
              }}
            />
            <button
              type="button"
              className="btn-primary h-[44px]"
              onClick={send}
              disabled={busy || !draft.trim() || !activeId}
            >
              <SendIcon size={16} />
              Send
            </button>
          </div>
          <p className="mt-1 text-[11px] text-tertiary">Ctrl/Cmd+Enter to send.</p>
        </div>
      </section>
    </div>
  );
}
