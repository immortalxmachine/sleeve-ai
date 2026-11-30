import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, History, ScanSearch } from "lucide-react";
import { Dropzone } from "../components/Dropzone";
import { Badge, EmptyState, ErrorNotice, KeyValue, LoadingBlock, PageHeader, Panel } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { connectionLevel, useConnection } from "../hooks/useModelStatus";
import { api } from "../services/api";
import { classColor } from "../utils/classes";
import { pct, relative, shortName, titleCase, versionLabel } from "../utils/format";

function Kpi({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="card px-5 py-4">
      <p className="eyebrow">{label}</p>
      <p className="mt-2 font-serif text-[30px] leading-none text-ink num">{value}</p>
      {hint && <p className="mt-2 text-xs text-muted">{hint}</p>}
    </div>
  );
}

export default function DashboardPage() {
  const navigate = useNavigate();
  const stats = useAsync(() => api.stats());
  const conn = useConnection();
  const level = connectionLevel(conn);
  const s = conn.status;

  return (
    <div className="space-y-8">
      <PageHeader
        eyebrow="Overview"
        title="Sleeve classification workspace"
        description="Upload garment photos, run them through your trained sleeve classifier, and review every prediction."
        actions={<Link to="/analyze" className="btn-primary"><ScanSearch className="size-4" /> Analyze image</Link>}
      />

      {stats.error ? <ErrorNotice error={stats.error} onRetry={stats.reload} title="Could not load statistics" /> : (
        <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
          <Kpi label="Images processed" value={stats.data ? String(stats.data.total_predictions) : "…"} hint="All-time, from history" />
          <Kpi label="Avg. top confidence" value={stats.data ? pct(stats.data.average_confidence) : "…"}
            hint={stats.data?.total_predictions ? "Mean of top-class scores" : "No predictions yet"} />
          <Kpi label="Low-confidence" value={stats.data ? String(stats.data.low_confidence_count) : "…"} hint="Top class below 50%" />
          <Kpi label="Classes" value={s ? String(s.classes.length) : "…"} hint={s?.classes.map(titleCase).join(" · ") || "From the model"} />
        </div>
      )}

      <div className="grid gap-6 [&>*]:min-w-0 lg:grid-cols-[1fr_360px]">
        <div className="space-y-6">
          <Panel title="Quick analysis" description="Drop a photo to jump straight into analysis.">
            <Dropzone compact onFile={(file) => navigate("/analyze", { state: { file } })} />
          </Panel>

          <Panel
            title="Recent activity"
            actions={<Link to="/history" className="inline-flex items-center gap-1 text-[13px] text-accent hover:underline">View all <ArrowRight className="size-3.5" /></Link>}
            bodyClassName=""
          >
            {stats.loading && !stats.data ? <LoadingBlock /> : !stats.data?.recent.length ? (
              <EmptyState icon={<History className="size-5" />} title="No analyses yet"
                description="Predictions you run will appear here with their class and confidence."
                action={<Link to="/analyze" className="btn-secondary">Run your first analysis</Link>} />
            ) : (
              <ul className="divide-y divide-line">
                {stats.data.recent.map((r) => (
                  <li key={r.id}>
                    <Link to={`/results/${r.id}`} className="flex items-center gap-4 px-5 py-3 hover:bg-paper">
                      <img src={r.image_url} alt="" className="size-11 rounded object-cover bg-sunken" loading="lazy" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate text-sm font-medium text-ink">{r.original_name}</p>
                        <p className="text-xs text-muted">{relative(r.created_at)}</p>
                      </div>
                      <span className="flex items-center gap-2 text-sm">
                        <span className="size-2 rounded-full" style={{ background: classColor(r.top_class) }} />
                        {titleCase(r.top_class)}
                      </span>
                      <span className="w-14 text-right text-sm text-muted num">{pct(r.confidence)}</span>
                    </Link>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>

        <div className="space-y-6">
          <Panel title="Model" actions={
            <Badge tone={level === "connected" ? "ok" : level === "checking" ? "neutral" : level === "offline" ? "bad" : "warn"} dot>
              {level === "connected" ? "Connected" : level === "checking" ? "Checking" : level === "offline" ? "Offline" : "Unavailable"}
            </Badge>}>
            {conn.backendError ? <ErrorNotice error={conn.backendError} onRetry={conn.refresh} title="Backend offline" /> :
              !s ? <LoadingBlock height="h-24" /> : (
                <>
                  {s.error && <div className="mb-3"><ErrorNotice error={s.error} title="Model problem" /></div>}
                  <KeyValue items={[
                    ["Project", s.project_name ?? s.project ?? "—"],
                    ["Provider", s.provider === "local" ? "Local (ONNX)" : "Roboflow hosted"],
                    ["Task", titleCase(s.task_type)],
                    s.provider === "local"
                      ? ["Backbone", shortName(s.backbone)]
                      : ["Version", versionLabel(s.model_version)],
                    ["Training images", s.dataset_images ?? "—"],
                  ]} />
                  <Link to="/model" className="mt-3 inline-flex items-center gap-1 text-[13px] text-accent hover:underline">Model details <ArrowRight className="size-3.5" /></Link>
                </>
              )}
          </Panel>

          <Panel title="Predictions by class" description="Top class of each analysed image">
            {!stats.data ? <LoadingBlock height="h-24" /> : stats.data.total_predictions === 0 ? (
              <p className="py-6 text-center text-[13px] text-muted">No predictions yet.</p>
            ) : (
              <ul className="space-y-3">
                {stats.data.by_class.map((c) => (
                  <li key={c.class_name}>
                    <div className="mb-1 flex justify-between text-sm">
                      <span className="text-ink-2">{titleCase(c.class_name)}</span>
                      <span className="text-muted num">{c.count}</span>
                    </div>
                    <div className="h-1.5 overflow-hidden rounded-full bg-sunken">
                      <div className="h-full rounded-full" style={{ width: `${(c.count / stats.data!.total_predictions) * 100}%`, background: classColor(c.class_name) }} />
                    </div>
                  </li>
                ))}
              </ul>
            )}
          </Panel>
        </div>
      </div>
    </div>
  );
}
