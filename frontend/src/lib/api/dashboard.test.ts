import { afterEach, describe, expect, test, vi } from "vitest";
import { getDashboardSummary } from "@/lib/api/dashboard";

afterEach(() => {
  vi.unstubAllGlobals();
});

function stubFetch(implementation: (...args: unknown[]) => Promise<unknown>) {
  const mock = vi.fn(implementation);
  vi.stubGlobal("fetch", mock);
  return mock;
}

function jsonResponse(body: unknown, status = 200) {
  return Promise.resolve(new Response(JSON.stringify(body), { status }));
}

describe("getDashboardSummary", () => {
  test("sends the token and asks for fresh numbers on every visit", async () => {
    const fetchMock = stubFetch(() =>
      jsonResponse({ success: true, message: "ok", local: "dashboard_summary", data: null }),
    );
    await getDashboardSummary("the-token");
    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url.endsWith("/dashboard/summary")).toBe(true);
    expect((options.headers as Record<string, string>).Authorization).toBe("Bearer the-token");
    expect(options.cache).toBe("no-store");
  });

  test("returns the envelope of the backend as it is", async () => {
    const envelope = {
      success: true,
      message: "Dashboard summary retrieved successfully!",
      local: "dashboard_summary",
      data: { scope: "platform" },
    };
    stubFetch(() => jsonResponse(envelope));
    expect(await getDashboardSummary("t")).toEqual(envelope);
  });

  test("keeps a failure of the backend with its own message", async () => {
    const envelope = {
      success: false,
      message: "Something went wrong: RuntimeError",
      local: "dashboard_summary",
      data: null,
    };
    stubFetch(() => jsonResponse(envelope));
    expect(await getDashboardSummary("t")).toEqual(envelope);
  });

  test("turns the 401 wrapper of the backend into a failure with its message", async () => {
    stubFetch(() =>
      jsonResponse(
        { detail: { success: false, message: "Unauthorised access.", local: "permission" } },
        401,
      ),
    );
    const result = await getDashboardSummary("t");
    expect(result.success).toBe(false);
    expect(result.message).toBe("Unauthorised access.");
    expect(result.data).toBeNull();
  });

  test("a body that is not JSON becomes a failure and does not throw", async () => {
    stubFetch(() => Promise.resolve(new Response("<html>Bad gateway</html>", { status: 502 })));
    const result = await getDashboardSummary("t");
    expect(result).toEqual({
      success: false,
      message: "Resposta inesperada do serviço.",
      local: "dashboard_summary",
      data: null,
    });
  });

  test("an unreachable backend becomes a failure and does not throw", async () => {
    stubFetch(() => Promise.reject(new TypeError("fetch failed")));
    const result = await getDashboardSummary("t");
    expect(result.success).toBe(false);
    expect(result.message).toBe("O serviço não está disponível. Tente mais tarde.");
  });

  test("never puts the token in an error message", async () => {
    stubFetch(() => Promise.reject(new TypeError("fetch failed for Bearer secret-token")));
    const result = await getDashboardSummary("secret-token");
    expect(JSON.stringify(result)).not.toContain("secret-token");
  });
});
