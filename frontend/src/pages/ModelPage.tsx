import { RefreshCw } from "lucide-react";
import { Badge, ErrorNotice, KeyValue, LoadingBlock, PageHeader, Panel } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { api } from "../services/api";
import type { ModelStatus, SplitMetrics } from "../types/api";
import { classColor } from "../utils/classes";
import { dateTime, pct, titleCase, versionLabel } from "../utils/format";

const SPLIT_LABELS: Record<string, string> = {
  val: "Validation (your dataset)",
  test_user: "Test (your dataset)",
  test_fashionpedia: "Test (Fashionpedia)",
};

function ProviderBadge({ provider }: { provider: ModelStatus["provider"] }) {
  return provider === "local" ? <Badge tone="info">Local model (ONNX)</Badge> : <Badge tone="neutral">Roboflow hosted</Badge>;
}

function EvaluationTable({ metrics, classes }: { metrics: Record<string, SplitMetrics | null>; classes: string[] }) {
  const rows = Object.entries(metrics).filter((e): e is [string, SplitMetrics] => e[1] != null);
  if (rows.length === 0) return <p className="p-5 text-sm text-muted">No evaluation results recorded.</p>;
  const perClass = classes.length ? classes : Array.from(new Set(rows.flatMap(([, m]) => Object.keys(m.per_class))));
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead><tr className="border-b border-line text-left text-xs text-muted">
          <th className="px-5 py-2.5 font-medium">Split</th>
          <th className="px-3 py-2.5 text-right font-medium">n</th>
          <th className="px-3 py-2.5 text-right font-medium">Accuracy</th>
          <th className="px-3 py-2.5 text-right font-medium">Balanced acc.</th>
          <th className="px-3 py-2.5 text-right font-medium">Mean conf.</th>
          {perClass.map((c, i) => (
            <th key={c} className={`${i === perClass.length - 1 ? "pl-3 pr-5" : "px-3"} py-2.5 text-right font-medium whitespace-nowrap`}>{titleCase(c)}</th>
          ))}
        </tr></thead>
        <tbody className="divide-y divide-line">
          {rows.map(([split, m]) => (
            <tr key={split}>
              <td className="px-5 py-2.5 whitespace-nowrap">{SPLIT_LABELS[split] ?? split}</td>
              <td className="px-3 py-2.5 text-right num">{m.n}</td>
              <td className="px-3 py-2.5 text-right num">{pct(m.accuracy)}</td>
              <td className="px-3 py-2.5 text-right num">{pct(m.balanced_accuracy)}</td>
              <td className="px-3 py-2.5 text-right num">{pct(m.mean_top_conf)}</td>
              {perClass.map((c, i) => (
                <td key={c} className={`${i === perClass.length - 1 ? "pl-3 pr-5" : "px-3"} py-2.5 text-right text-muted num`}>{m.per_class[c] ?? "—"}</td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export default function ModelPage() {
  const { data: s, error, loading, reload } = useAsync(() => api.modelStatus(true));
  const local = s?.provider === "local";

  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Model" title={local ? "Sleeve classifier" : "Roboflow model"}
        description={<>
          {local
            ? "A classifier trained on your Roboflow dataset, running locally on the backend from an ONNX file."
            : "Live details read from your Roboflow workspace by the backend. Credentials never leave the server."}
          {s && <span className="ml-2 align-middle"><ProviderBadge provider={s.provider} /></span>}
        </>}
        actions={<button className="btn-secondary" onClick={reload} disabled={loading}><RefreshCw className={`size-4 ${loading ? "animate-spin" : ""}`} /> Refresh</button>} />

      {error ? <ErrorNotice error={error} onRetry={reload} title="Backend unreachable" /> : !s ? <LoadingBlock height="h-60" /> : (
        <>
          {s.error && <ErrorNotice error={s.error} title={local ? "Model problem" : "Roboflow connection problem"} onRetry={reload} />}
          <div className="grid gap-6 [&>*]:min-w-0 lg:grid-cols-2">
            <Panel title="Connection" actions={
              s.authenticated && s.version_exists ? <Badge tone="ok" dot>{local ? "Loaded" : "Connected"}</Badge> :
              !s.configured ? <Badge tone="warn" dot>Not configured</Badge> : <Badge tone="bad" dot>Unavailable</Badge>}>
              <KeyValue items={local ? [
                ["Provider", "Local (ONNX)"],
                ["Configured", s.configured ? "Yes" : "No"],
                ["Model file loaded", s.version_exists ? "Yes" : "No"],
                ["Last successful inference", s.last_successful_inference ? dateTime(s.last_successful_inference) : "None since server start"],
                ["Inference endpoint", <span className="font-mono text-xs">{s.inference_endpoint ?? "—"}</span>],
              ] : [
                ["Provider", "Roboflow hosted"],
                ["Configured", s.configured ? "Yes" : "No"],
                ["Roboflow reachable", s.reachable ? "Yes" : "No"],
                ["API key accepted", s.authenticated ? "Yes" : "No"],
                ["Selected version exists", s.version_exists == null ? "—" : s.version_exists ? "Yes" : "No"],
                ["Last successful inference", s.last_successful_inference ? dateTime(s.last_successful_inference) : "None since server start"],
                ["Inference endpoint", <span className="font-mono text-xs">{s.inference_endpoint ?? "—"}</span>],
              ]} />
            </Panel>

            {local && (
              <Panel title="Model">
                <KeyValue items={[
                  ["Backbone", <span className="font-mono text-xs">{s.backbone ?? "—"}</span>],
                  ["Model ID", <span className="font-mono text-xs" title={s.model_id ?? ""}>{s.model_id ?? "—"}</span>],
                  ["Trained at", dateTime(s.trained_at)],
                  ["Version label", versionLabel(s.model_version)],
                ]} />
                {s.training_data && s.training_data.length > 0 && (
                  <div className="mt-4">
                    <p className="eyebrow mb-2">Training data</p>
                    <ul className="list-disc space-y-1 pl-5 text-[13px] text-ink-2">
                      {s.training_data.map((d) => <li key={d}>{d}</li>)}
                    </ul>
                  </div>
                )}
              </Panel>
            )}

            <Panel title={local ? "Source dataset" : "Project"} description={local ? "The Roboflow project the model was trained from" : undefined}>
              <KeyValue items={[
                ["Workspace", <span className="font-mono text-xs">{s.workspace ?? "—"}</span>],
                ["Project", s.project_name ?? "—"],
                ["Project ID", <span className="font-mono text-xs">{s.project ?? "—"}</span>],
                ["Task type", titleCase(s.task_type)],
                ["Label mode", s.multilabel == null ? "—" : s.multilabel ? "Multi-label" : "Single-label"],
                ...(local ? [] : [["Model version in use", versionLabel(s.model_version)] as [string, string]]),
              ]} />
            </Panel>

            {local && s.model_metrics && (
              <Panel title="Evaluation" description="Held-out results recorded at training time · per-class shows correct / total" className="lg:col-span-2" bodyClassName="">
                <EvaluationTable metrics={s.model_metrics} classes={s.classes} />
              </Panel>
            )}

            <Panel title="Class labels" description={`${s.classes.length} classes · ${s.dataset_images ?? "—"} labelled images`}>
              {s.classes.length === 0 ? <p className="text-sm text-muted">No classes available.</p> : (
                <ul className="space-y-3">
                  {s.classes.map((c) => {
                    const n = s.class_counts[c] ?? 0;
                    const max = Math.max(...Object.values(s.class_counts), 1);
                    return (
                      <li key={c}>
                        <div className="mb-1 flex justify-between text-sm">
                          <span className="flex items-center gap-2"><span className="size-2.5 rounded-[3px]" style={{ background: classColor(c) }} />{titleCase(c)}</span>
                          <span className="text-muted num">{n} images</span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-sunken">
                          <div className="h-full rounded-full" style={{ width: `${(n / max) * 100}%`, background: classColor(c) }} />
                        </div>
                      </li>
                    );
                  })}
                </ul>
              )}
            </Panel>

            {s.versions.length > 0 && (
              <Panel title="Dataset versions" bodyClassName="">
                <table className="w-full text-sm">
                  <thead><tr className="border-b border-line text-left text-xs text-muted">
                    <th className="px-5 py-2.5 font-medium">Version</th><th className="px-3 py-2.5 font-medium">Created</th>
                    <th className="px-3 py-2.5 text-right font-medium">Images</th><th className="px-5 py-2.5 text-right font-medium">Train / Valid / Test</th>
                  </tr></thead>
                  <tbody className="divide-y divide-line">
                    {s.versions.map((v) => (
                      <tr key={v.id}>
                        <td className="px-5 py-2.5">v{v.id} {!local && v.id === s.model_version && <Badge tone="info">In use</Badge>}</td>
                        <td className="px-3 py-2.5 text-muted">{v.name}</td>
                        <td className="px-3 py-2.5 text-right num">{v.images ?? "—"}</td>
                        <td className="px-5 py-2.5 text-right text-muted num">
                          {v.splits ? `${v.splits.train ?? 0} / ${v.splits.valid ?? 0} / ${v.splits.test ?? 0}` : "—"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </Panel>
            )}
          </div>
          <p className="text-xs text-muted">
            Whichever provider is active ({local ? "local ONNX model" : "Roboflow hosted"}), this is a classification model: it gives one label per
            image and a probability for each class. It does not detect object locations, so the app draws no bounding boxes or masks.
          </p>
        </>
      )}
    </div>
  );
}
