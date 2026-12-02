import { afterEach, describe, expect, test, vi } from "vitest";
import { getDashboardSummary } from "@/lib/api/dashboard";
import { testDictionary } from "@/lib/i18n/renderWithI18n";

// The frontend texts that the wrapper invents come from the dictionary of the page.
const PT_TEXTS = testDictionary("pt").dashboard.errors;
const EN_TEXTS = testDictionary("en").dashboard.errors;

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
      jsonResponse({
        success: true,
        message: "ok",
        local: "dashboard_summary",
        data: null,
      }),
    );
    await getDashboardSummary("the-token", PT_TEXTS);
    const [url, options] = fetchMock.mock.calls[0] as [string, RequestInit];
    expect(url.endsWith("/dashboard/summary")).toBe(true);
    expect((options.headers as Record<string, string>).Authorization).toBe(
      "Bearer the-token",
    );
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
    expect(await getDashboardSummary("t", PT_TEXTS)).toEqual(envelope);
  });

  test("keeps a failure of the backend with its own message", async () => {
    const envelope = {
      success: false,
      message: "Something went wrong: RuntimeError",
      local: "dashboard_summary",
      data: null,
    };
    stubFetch(() => jsonResponse(envelope));
    expect(await getDashboardSummary("t", PT_TEXTS)).toEqual(envelope);
  });

  test("turns the 401 wrapper of the backend into a failure with its message", async () => {
    stubFetch(() =>
      jsonResponse(
        {
          detail: {
            success: false,
            message: "Unauthorised access.",
            local: "permission",
          },
        },
        401,
      ),
    );
    const result = await getDashboardSummary("t", PT_TEXTS);
    expect(result.success).toBe(false);
    expect(result.message).toBe("Unauthorised access.");
    expect(result.data).toBeNull();
  });

  test("a body that is not JSON becomes a failure and does not throw", async () => {
    stubFetch(() =>
      Promise.resolve(
        new Response("<html>Bad gateway</html>", { status: 502 }),
      ),
    );
    const result = await getDashboardSummary("t", PT_TEXTS);
    expect(result).toEqual({
      success: false,
      message: "Resposta inesperada do serviço.",
      local: "dashboard_summary",
      data: null,
    });
  });

  test("an unreachable backend becomes a failure and does not throw", async () => {
    stubFetch(() => Promise.reject(new TypeError("fetch failed")));
    const result = await getDashboardSummary("t", PT_TEXTS);
    expect(result.success).toBe(false);
    expect(result.message).toBe(
      "O serviço não está disponível. Tente mais tarde.",
    );
  });

  test("the invented texts follow the dictionary that the caller passes: English case", async () => {
    stubFetch(() => Promise.reject(new TypeError("fetch failed")));
    const unavailable = await getDashboardSummary("t", EN_TEXTS);
    expect(unavailable.message).toBe(
      "The service is unavailable. Please try again later.",
    );
    stubFetch(() =>
      Promise.resolve(
        new Response("<html>Bad gateway</html>", { status: 502 }),
      ),
    );
    const unexpected = await getDashboardSummary("t", EN_TEXTS);
    expect(unexpected.message).toBe("Unexpected response from the service.");
  });

  test("the message of the backend stays as received, whatever the language of the page", async () => {
    stubFetch(() =>
      jsonResponse(
        {
          detail: {
            success: false,
            message: "Unauthorised access.",
            local: "permission",
          },
        },
        401,
      ),
    );
    expect((await getDashboardSummary("t", PT_TEXTS)).message).toBe(
      "Unauthorised access.",
    );
    expect((await getDashboardSummary("t", EN_TEXTS)).message).toBe(
      "Unauthorised access.",
    );
  });

  test("never puts the token in an error message", async () => {
    stubFetch(() =>
      Promise.reject(new TypeError("fetch failed for Bearer secret-token")),
    );
    const result = await getDashboardSummary("secret-token", PT_TEXTS);
    expect(JSON.stringify(result)).not.toContain("secret-token");
  });
});
