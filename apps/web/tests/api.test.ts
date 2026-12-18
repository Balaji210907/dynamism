import { afterEach, describe, expect, it, vi } from "vitest";

import { ApiError, api, readSse } from "@/lib/api";

afterEach(() => {
  vi.unstubAllGlobals();
});

describe("api client", () => {
  it("maps problem details to ApiError", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue({
        ok: false,
        status: 422,
        json: async () => ({
          code: "VALIDATION_FAILED",
          detail: "One or more fields are invalid.",
          errors: [{ field: "title", reason: "required" }],
        }),
      }),
    );
    await expect(api.createProject("")).rejects.toMatchObject({
      status: 422,
      code: "VALIDATION_FAILED",
    });
    try {
      await api.createProject("");
    } catch (error) {
      expect(error).toBeInstanceOf(ApiError);
      expect((error as ApiError).fields[0].field).toBe("title");
    }
  });

  it("reports an unreachable API with a clear message", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("failed to fetch")));
    await expect(api.health()).rejects.toMatchObject({ code: "API_UNREACHABLE" });
  });

  it("parses server-sent events", async () => {
    const encoder = new TextEncoder();
    const chunks = [
      encoder.encode('event: message.start\ndata: {"message_id":"msg_1"}\n\n'),
      encoder.encode('event: message.delta\ndata: {"delta":"Hello"}\n\n'),
    ];
    const stream = new ReadableStream({
      start(controller) {
        chunks.forEach((chunk) => controller.enqueue(chunk));
        controller.close();
      },
    });
    const response = new Response(stream);
    const events: string[] = [];
    await readSse(response, (event, data) => {
      events.push(`${event}:${JSON.stringify(data)}`);
    });
    expect(events).toHaveLength(2);
    expect(events[0]).toContain("message.start");
    expect(events[1]).toContain("Hello");
  });
});
