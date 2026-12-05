/** Minimal JSON fetch wrapper for the Smart API (same origin in production). */

export class ApiError extends Error {
  constructor(
    readonly status: number,
    readonly code: string,
    message: string,
  ) {
    super(message);
    this.name = "ApiError";
  }
}

interface ErrorEnvelope {
  error?: { code?: string; message?: string };
}

export async function apiRequest<T>(path: string, init: RequestInit = {}): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), 15_000);

  try {
    const response = await fetch(path, {
      ...init,
      headers: { "Content-Type": "application/json", ...init.headers },
      signal: init.signal ?? controller.signal,
    });

    if (!response.ok) {
      let code = "request_failed";
      let message = `Request failed with status ${response.status}`;
      try {
        const body = (await response.json()) as ErrorEnvelope;
        code = body.error?.code ?? code;
        message = body.error?.message ?? message;
      } catch {
        // Non-JSON error bodies keep the safe defaults above.
      }
      throw new ApiError(response.status, code, message);
    }

    if (response.status === 204) {
      return undefined as T;
    }
    return (await response.json()) as T;
  } finally {
    clearTimeout(timer);
  }
}
