import type {
  ConnectionTestResult,
  HealthResponse,
  HistoryPage,
  ModelStatus,
  PredictionResult,
  StatsResponse,
} from "../types/api";

/** All requests go to same-origin /api (proxied to FastAPI). No secrets live here. */
const BASE = "/api";

export class ApiError extends Error {
  constructor(public status: number, public code: string, message: string) {
    super(message);
    this.name = "ApiError";
  }
}

async function parseError(res: Response): Promise<ApiError> {
  try {
    const body = await res.json();
    if (body?.error?.message) return new ApiError(res.status, body.error.code ?? "error", body.error.message);
  } catch {
    /* non-JSON body */
  }
  if (res.status === 502 || res.status === 504 || res.status === 500) {
    return new ApiError(res.status, "backend_unreachable",
      "The SLEEVE AI backend is not responding. Make sure it is running on port 5000.");
  }
  return new ApiError(res.status, "http_error", `Request failed (HTTP ${res.status}).`);
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  let res: Response;
  try {
    res = await fetch(`${BASE}${path}`, init);
  } catch {
    throw new ApiError(0, "network_error", "Cannot reach the SLEEVE AI backend. Is it running?");
  }
  if (!res.ok) throw await parseError(res);
  if (res.status === 204) return undefined as T;
  return res.json() as Promise<T>;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  modelStatus: (refresh = false) => request<ModelStatus>(`/model/status${refresh ? "?refresh=true" : ""}`),
  testModel: () => request<ConnectionTestResult>("/model/test", { method: "POST" }),
  stats: () => request<StatsResponse>("/stats"),
  history: (params: { limit?: number; offset?: number; cls?: string | null }) => {
    const q = new URLSearchParams();
    if (params.limit) q.set("limit", String(params.limit));
    if (params.offset) q.set("offset", String(params.offset));
    if (params.cls) q.set("class", params.cls);
    return request<HistoryPage>(`/history?${q}`);
  },
  prediction: (id: string) => request<PredictionResult>(`/history/${encodeURIComponent(id)}`),
  deletePrediction: (id: string) => request<void>(`/history/${encodeURIComponent(id)}`, { method: "DELETE" }),

  /** Upload with real progress events (fetch has no upload progress). */
  predict(file: File, onProgress: (fraction: number) => void, signal?: AbortSignal): Promise<PredictionResult> {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      const form = new FormData();
      form.append("file", file, file.name);
      xhr.open("POST", `${BASE}/predict`);
      xhr.responseType = "text";
      xhr.timeout = 90_000;
      xhr.upload.onprogress = (e) => { if (e.lengthComputable) onProgress(e.loaded / e.total); };
      xhr.upload.onload = () => onProgress(1);
      xhr.onload = () => {
        let body: unknown = null;
        try { body = JSON.parse(xhr.responseText); } catch { /* ignore */ }
        if (xhr.status >= 200 && xhr.status < 300 && body) return resolve(body as PredictionResult);
        const err = (body as { error?: { code?: string; message?: string } } | null)?.error;
        if (err?.message) return reject(new ApiError(xhr.status, err.code ?? "error", err.message));
        reject(new ApiError(xhr.status, "backend_unreachable",
          xhr.status >= 500 ? "The SLEEVE AI backend is not responding. Make sure it is running on port 5000."
            : `Request failed (HTTP ${xhr.status}).`));
      };
      xhr.onerror = () => reject(new ApiError(0, "network_error", "Cannot reach the SLEEVE AI backend. Is it running?"));
      xhr.ontimeout = () => reject(new ApiError(0, "timeout", "The analysis took too long. Please try again."));
      xhr.onabort = () => reject(new ApiError(0, "aborted", "Upload cancelled."));
      signal?.addEventListener("abort", () => xhr.abort());
      xhr.send(form);
    });
  },
};
