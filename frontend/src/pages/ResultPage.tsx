import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { AlertTriangle, ArrowLeft, Download, ScanSearch, Trash2 } from "lucide-react";
import { ClassifiedImage, downloadAnnotated } from "../components/ClassifiedImage";
import { ConfidenceBars } from "../components/ConfidenceBars";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Badge, ErrorNotice, KeyValue, LoadingBlock, PageHeader, Panel } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";
import { classColor } from "../utils/classes";
import { dateTime, margin, ms, pct, titleCase, versionLabel } from "../utils/format";
import { loadPrefs } from "../utils/preferences";

export default function ResultPage() {
  const { id = "" } = useParams();
  const navigate = useNavigate();
  const { data: r, error, loading, reload } = useAsync(() => api.prediction(id), [id]);
  const [view, setView] = useState<"annotated" | "original">("annotated");
  const [confirm, setConfirm] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  if (loading && !r) return <LoadingBlock label="Loading result…" height="h-80" />;
  if (error || !r) {
    return (
      <div className="space-y-6">
        <PageHeader eyebrow="Result" title="Result not found" />
        <ErrorNotice error={error ?? "This prediction does not exist."} onRetry={reload} />
        <Link to="/history" className="btn-secondary"><ArrowLeft className="size-4" /> Back to history</Link>
      </div>
    );
  }

  const gap = margin(r.predictions);
  const remove = async () => {
    setDeleting(true);
    try {
      await api.deletePrediction(r.id);
      navigate("/history", { replace: true });
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : String(e));
      setDeleting(false);
      setConfirm(false);
    }
  };

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Prediction result"
        title={r.original_name}
        description={<>Analysed {dateTime(r.created_at)} · model {versionLabel(r.model_version)}</>}
        actions={<>
          <Link to="/history" className="btn-ghost"><ArrowLeft className="size-4" /> History</Link>
          <Link to="/analyze" className="btn-primary"><ScanSearch className="size-4" /> Analyze another</Link>
        </>}
      />
      {deleteError && <ErrorNotice error={deleteError} title="Delete failed" />}

      <div className="grid gap-6 [&>*]:min-w-0 lg:grid-cols-[1fr_380px]">
        <Panel
          title="Image"
          actions={
            <div className="flex items-center gap-2">
              <div className="flex rounded-md border border-line p-0.5 text-xs" role="tablist">
                {(["annotated", "original"] as const).map((v) => (
                  <button key={v} role="tab" aria-selected={view === v} onClick={() => setView(v)}
                    className={`rounded px-2.5 py-1 font-medium ${view === v ? "bg-ink text-paper" : "text-ink-2 hover:bg-sunken"}`}>
                    {titleCase(v)}
                  </button>
                ))}
              </div>
              <button className="btn-ghost h-8 px-2" title="Download annotated image" aria-label="Download annotated image"
                onClick={() => downloadAnnotated(r.image_url, r.top_class, r.confidence, `sleeve-ai-${r.top_class ?? "result"}-${r.id.slice(0, 8)}.png`)}>
                <Download className="size-4" />
              </button>
            </div>
          }
        >
          <ClassifiedImage src={r.image_url} alt={r.original_name} label={r.top_class} confidence={r.confidence} annotated={view === "annotated"} />
          <p className="mt-3 text-xs text-muted">
            Classification model: the label applies to the whole image. The model returns no bounding boxes, so none are drawn.
          </p>
        </Panel>

        <div className="space-y-6">
          <section className="card overflow-hidden">
            <div className="h-1" style={{ background: classColor(r.top_class) }} />
            <div className="p-5">
              <p className="eyebrow">Predicted sleeve type</p>
              <div className="mt-2 flex items-end justify-between gap-4">
                <p className="font-serif text-[40px] leading-none text-ink">{titleCase(r.top_class) || "No prediction"}</p>
                <p className="font-serif text-[28px] leading-none text-ink-2 num">{pct(r.confidence)}</p>
              </div>
              <div className="mt-4 flex flex-wrap gap-2">
                {r.low_confidence ? <Badge tone="warn" dot>Low confidence</Badge> : <Badge tone="ok" dot>Confident</Badge>}
                {gap != null && <Badge tone="neutral">Leads runner-up by {(gap * 100).toFixed(1)} pts</Badge>}
              </div>
              {r.low_confidence && (
                <p className="mt-4 flex gap-2 rounded-md bg-warn-soft px-3 py-2.5 text-[13px] leading-relaxed text-warn">
                  <AlertTriangle className="mt-0.5 size-4 shrink-0" />
                  The top score is below 50%, so the model is not sure. Check the image yourself, or retake the photo with the sleeve clearly visible.
                </p>
              )}
            </div>
          </section>

          <Panel title="All class probabilities" description="Returned by the model for every class">
            {r.predictions.length ? <ConfidenceBars predictions={r.predictions} top={r.top_class} showIds={loadPrefs().showClassIds} /> :
              <p className="text-sm text-muted">The model returned no predictions for this image.</p>}
          </Panel>

          <Panel title="Run details">
            <KeyValue items={[
              ["Task", "Classification"],
              ["Model version", versionLabel(r.model_version)],
              ["Model ID", <span className="font-mono text-xs" title={r.model_id ?? ""}>{r.model_id ?? "—"}</span>],
              ["Inference time", ms(r.inference_time_ms)],
              ["Total processing", ms(r.processing_time_ms)],
              ["Image size", `${r.image_width}×${r.image_height}px`],
              ["Prediction ID", <span className="font-mono text-xs">{r.id.slice(0, 12)}…</span>],
            ]} />
          </Panel>

          <button className="btn-ghost w-full text-bad" onClick={() => setConfirm(true)}><Trash2 className="size-4" /> Delete this result</button>
        </div>
      </div>

      <ConfirmDialog open={confirm} busy={deleting} title="Delete this result?"
        message="The prediction and its stored image will be permanently removed from history."
        onConfirm={remove} onCancel={() => setConfirm(false)} />
    </div>
  );
}
