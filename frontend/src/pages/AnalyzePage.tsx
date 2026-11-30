import { useEffect, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { CheckCircle2, FileImage, Loader2, ScanSearch, Trash2 } from "lucide-react";
import { Dropzone } from "../components/Dropzone";
import { ErrorNotice, PageHeader, Panel } from "../components/ui";
import { connectionLevel, useConnection } from "../hooks/useModelStatus";
import { api, ApiError } from "../services/api";
import type { PredictionResult } from "../types/api";
import { validateFile } from "../utils/classes";
import { bytes, pct, titleCase } from "../utils/format";
import { loadPrefs } from "../utils/preferences";

type Phase = "idle" | "uploading" | "analyzing" | "done" | "error";

export default function AnalyzePage() {
  const location = useLocation();
  const navigate = useNavigate();
  const conn = useConnection();
  const [file, setFile] = useState<File | null>(null);
  const [preview, setPreview] = useState<string | null>(null);
  const [dims, setDims] = useState<{ w: number; h: number } | null>(null);
  const [phase, setPhase] = useState<Phase>("idle");
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<PredictionResult | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  const select = (f: File) => {
    const problem = validateFile(f);
    setResult(null);
    setPhase("idle");
    if (problem) { setError(problem); return; }
    setError(null);
    setFile(f);
  };

  // A file handed over from the dashboard quick-upload
  useEffect(() => {
    const handed = (location.state as { file?: File } | null)?.file;
    if (handed instanceof File) {
      select(handed);
      navigate(location.pathname, { replace: true, state: null });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  useEffect(() => {
    if (!file) { setPreview(null); setDims(null); return; }
    const url = URL.createObjectURL(file);
    setPreview(url);
    return () => URL.revokeObjectURL(url);
  }, [file]);

  useEffect(() => () => abortRef.current?.abort(), []);

  const remove = () => {
    abortRef.current?.abort();
    setFile(null); setError(null); setResult(null); setPhase("idle"); setProgress(0);
  };

  const analyze = async () => {
    if (!file) return;
    setError(null);
    setPhase("uploading");
    setProgress(0);
    const controller = new AbortController();
    abortRef.current = controller;
    try {
      const res = await api.predict(file, (f) => {
        setProgress(f);
        if (f >= 1) setPhase("analyzing");
      }, controller.signal);
      setResult(res);
      setPhase("done");
      if (loadPrefs().autoOpenResult) navigate(`/results/${res.id}`);
    } catch (e) {
      if (e instanceof ApiError && e.code === "aborted") return;
      setError(e instanceof Error ? e.message : String(e));
      setPhase("error");
    }
  };

  const busy = phase === "uploading" || phase === "analyzing";
  const level = connectionLevel(conn);

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Analyze"
        title="Classify a garment sleeve"
        description={<>The image is sent to the backend, which runs your trained sleeve classifier and returns a score for every class
          {conn.status?.classes.length ? <> ({conn.status.classes.map(titleCase).join(", ")})</> : null}.</>}
      />

      {(level === "offline" || level === "degraded") && (
        <ErrorNotice
          title={level === "offline" ? "Backend offline" : "Model unavailable"}
          error={conn.backendError ?? conn.status?.error ?? "The configured model is not available. See Settings for configuration status."}
          onRetry={conn.refresh}
        />
      )}

      <div className="grid gap-6 [&>*]:min-w-0 lg:grid-cols-[1fr_340px]">
        <Panel title="Image" description={file ? "Review the image before analysis" : "Select one photo of a garment"}>
          {!file ? (
            <Dropzone onFile={select} />
          ) : (
            <div className="space-y-4">
              <div className="relative overflow-hidden rounded-md border border-line bg-sunken">
                {preview && (
                  <img src={preview} alt="Selected garment" className="mx-auto block max-h-[460px] w-full object-contain"
                    onLoad={(e) => setDims({ w: e.currentTarget.naturalWidth, h: e.currentTarget.naturalHeight })} />
                )}
                {busy && (
                  <div className="absolute inset-0 flex items-center justify-center bg-paper/60 backdrop-blur-[1px]">
                    <span className="flex items-center gap-2 rounded-md bg-surface px-3 py-2 text-sm font-medium shadow">
                      <Loader2 className="size-4 animate-spin" />
                      {phase === "uploading" ? "Uploading…" : "Running inference…"}
                    </span>
                  </div>
                )}
              </div>
              <div className="flex flex-wrap items-center justify-between gap-3">
                <div className="flex min-w-0 items-center gap-3">
                  <FileImage className="size-4 shrink-0 text-muted" />
                  <div className="min-w-0">
                    <p className="truncate text-sm font-medium text-ink">{file.name}</p>
                    <p className="text-xs text-muted num">{bytes(file.size)}{dims ? ` · ${dims.w}×${dims.h}px` : ""}</p>
                  </div>
                </div>
                <button className="btn-ghost text-bad" onClick={remove} disabled={phase === "analyzing"}>
                  <Trash2 className="size-4" /> Remove
                </button>
              </div>
            </div>
          )}
          {error && <div className="mt-4"><ErrorNotice error={error} title={phase === "error" ? "Analysis failed" : "File rejected"}
            onRetry={phase === "error" ? analyze : undefined} /></div>}
        </Panel>

        <div className="space-y-6">
          <Panel title="Run analysis">
            <div className="space-y-4">
              <div>
                <div className="mb-1.5 flex justify-between text-xs text-muted">
                  <span>{phase === "idle" ? (file ? "Ready" : "Waiting for image") : phase === "uploading" ? "Uploading" :
                    phase === "analyzing" ? "Inference in progress" : phase === "done" ? "Complete" : "Failed"}</span>
                  {phase === "uploading" && <span className="num">{Math.round(progress * 100)}%</span>}
                </div>
                <div className="relative h-1.5 overflow-hidden rounded-full bg-sunken" role="progressbar"
                  aria-valuenow={Math.round(progress * 100)} aria-valuemin={0} aria-valuemax={100}>
                  {phase === "analyzing" ? (
                    <div className="animate-indeterminate absolute inset-y-0 w-2/5 rounded-full bg-accent" />
                  ) : (
                    <div className={`h-full rounded-full transition-[width] ${phase === "error" ? "bg-bad" : phase === "done" ? "bg-ok" : "bg-accent"}`}
                      style={{ width: `${phase === "done" ? 100 : phase === "uploading" ? progress * 100 : 0}%` }} />
                  )}
                </div>
              </div>
              <button className="btn-primary w-full" disabled={!file || busy || level === "offline"} onClick={analyze}>
                {busy ? <><Loader2 className="size-4 animate-spin" /> Analyzing…</> : <><ScanSearch className="size-4" /> Analyze image</>}
              </button>
              {busy && <button className="btn-ghost w-full" onClick={remove}>Cancel</button>}
            </div>
          </Panel>

          {phase === "done" && result && (
            <Panel title={<span className="flex items-center gap-2"><CheckCircle2 className="size-4 text-ok" /> Analysis complete</span>}>
              <p className="text-sm text-ink-2">Predicted <strong className="text-ink">{titleCase(result.top_class)}</strong> at <span className="num">{pct(result.confidence)}</span>.</p>
              <div className="mt-4 flex gap-2">
                <Link to={`/results/${result.id}`} className="btn-primary flex-1">View result</Link>
                <button className="btn-secondary" onClick={remove}>New image</button>
              </div>
            </Panel>
          )}

          <Panel title="Tips for reliable results">
            <ul className="list-disc space-y-1.5 pl-4 text-[13px] leading-relaxed text-muted">
              <li>Photograph one garment, with the sleeve clearly visible.</li>
              <li>Use even lighting and a plain background.</li>
              <li>The model was trained on 47 images, so treat low-confidence results with care.</li>
            </ul>
          </Panel>
        </div>
      </div>
    </div>
  );
}
