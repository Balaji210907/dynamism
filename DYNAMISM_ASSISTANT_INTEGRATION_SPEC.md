# DYNAMISM — Assistant Integration Specification

| Field | Value |
|---|---|
| Date | 2026-12-17 |
| Component | `components/assistant/ask-dynamism.tsx` |
| Full page | `components/intelligence/assistant-page.tsx` |
| Backend | Existing `/api/v1/assistant/*` endpoints via the local Model Router |

## 1. Experiences

1. **Floating launcher** — bottom-right "Ask DYNAMISM" button on every non-assistant page.
2. **Side panel** — right-side chat card on desktop, full-screen sheet on narrow viewports.
   Shows current page, conversation, quick prompts, action cards and composer.
3. **Full workspace** — `/assistant` with conversation history, new conversation, action cards
   and the same messages as the side panel.

The panel has an expand button that opens `/assistant`. One conversation identity is stored in
`localStorage` under `dynamism.ask.conversationId`. A single React context
(`AskDynamismProvider`) owns conversation state for both views.

## 2. Shortcuts

- `Ctrl/Cmd + J` opens or closes the assistant from anywhere.
- `Ctrl/Cmd + Enter` sends the message in the composer.
- The header button, launcher and workspace buttons all call the same `setOpen(true)`.

## 3. Context awareness

The backend message schema accepts `role` and `content` only. The frontend therefore adds one
context line to the user message content before sending:

`[Context: <workspace name>, page <pathname>]`

The side panel and message history hide that prefix from the visible bubble. The full prompt
remains stored in the backend conversation so answers can refer to the page.

Current context includes workspace name and route. Task-specific context (for example a
transformation ID) is visible to the user on the page and included in the route; no hidden task
state is invented by the frontend.

## 4. Navigation intelligence

A small deterministic rule set inspects the user's text before/alongside the local model answer
and attaches at most one action card:

- local models / model hub / runtime → `/models` ("Open AI Infrastructure").
- technical report / report → `/transformations/new` or the Create flow.
- review / approve / export → `/review`.
- knowledge / retrieval / sources → `/knowledge/playground` or `/knowledge/sources`.
- agents / skills / orchestrator → corresponding AI Studio routes.
- security / audit / analytics / settings → corresponding Control Center routes.

Action cards show a title, short description and Open link. Navigation is a normal Next.js link;
nothing executes commands in the frontend or bypasses backend permissions.

## 5. Streaming and persistence

- Messages are sent to the existing assistant conversation endpoint and streamed into the UI.
- Assistant replies come from the local Model Router. No external AI provider is configured.
- Conversation list and history load from the backend on mount; failures show an inline error.
- While a transformation runs, opening the assistant does not stop workspace polling.

## 6. Layout interaction

When the side panel is open on viewports at least 1280 px wide, `AskDynamismProvider` sets
`data-assistant-open="true"` on the document element. CSS shifts `.app-main` right padding by
430 px so the panel does not cover primary controls. Below that width the panel overlays the
page; on mobile it takes the full screen. On `/assistant` the side panel is not rendered.

## 7. Tested live

- Opened panel on `/dashboard` and asked "Where can I manage my local models?".
- Received a real streamed local-model answer that named `/models` and the three local models.
- Action card "Open AI Infrastructure → `/models`" appeared.
- Conversation was present in `/assistant` ("Hi bro", 8 messages) after the page switch.
- Panel opened on `/transformations/:id/workspace`, page context updated, and the main content
  shifted without being covered.

## 8. Not verified

- Clicking every action card.
- Attachment upload in the assistant.
- Long conversation limits and backend conversation deletion UI.
- Permission-restricted conversations, because the local deployment uses a single local user.
