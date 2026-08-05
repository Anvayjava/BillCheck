export const API_BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "http://localhost:8000";

export class ApiError extends Error {
  readonly status: number;

  constructor(status: number, message: string) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export async function parseOrThrow(response: Response): Promise<unknown> {
  if (!response.ok) {
    const body = await response.text();
    // FastAPI's HTTPException responses are {"detail": "..."} — surface just
    // that message rather than the raw JSON blob when present.
    let detail = body;
    try {
      const parsed = JSON.parse(body) as { detail?: unknown };
      if (typeof parsed.detail === "string") {
        detail = parsed.detail;
      }
    } catch {
      // not JSON — fall back to the raw text above
    }
    throw new ApiError(response.status, detail);
  }
  return response.json();
}
