import { useState } from "react";
import { CheckCircle2, Loader2, PlugZap, RefreshCw, XCircle } from "lucide-react";
import { Badge, ErrorNotice, KeyValue, PageHeader, Panel } from "../components/ui";
import { connectionLevel, useConnection } from "../hooks/useModelStatus";
import { api } from "../services/api";
import type { ConnectionTestResult } from "../types/api";
import { ms } from "../utils/format";
import { usePreferences } from "../utils/preferences";

const ENV_VARS = ["ROBOFLOW_API_KEY", "ROBOFLOW_WORKSPACE", "ROBOFLOW_PROJECT", "ROBOFLOW_MODEL_VERSION", "ROBOFLOW_API_URL"];

function Toggle({ checked, onChange, label, description }: { checked: boolean; onChange: (v: boolean) => void; label: string; description: string }) {
  return (
    <label className="flex cursor-pointer items-start justify-between gap-6 py-3">
      <span>
        <span className="block text-sm font-medium text-ink">{label}</span>
        <span className="mt-0.5 block text-[13px] text-muted">{description}</span>
      </span>
      <span className="relative mt-0.5 inline-flex shrink-0">
        <input type="checkbox" className="peer sr-only" checked={checked} onChange={(e) => onChange(e.target.checked)} />
        <span className="h-5 w-9 rounded-full bg-line-strong transition-colors peer-checked:bg-ink peer-focus-visible:outline-2 peer-focus-visible:outline-accent" />
        <span className="absolute left-0.5 top-0.5 size-4 rounded-full bg-white shadow transition-transform peer-checked:translate-x-4" />
      </span>
    </label>
  );
}

export default function SettingsPage() {
  const conn = useConnection();
  const level = connectionLevel(conn);
  const { prefs, update, reset } = usePreferences();
  const [testing, setTesting] = useState(false);
  const [test, setTest] = useState<ConnectionTestResult | null>(null);
  const [testError, setTestError] = useState<string | null>(null);

  const runTest = async () => {
    setTesting(true); setTest(null); setTestError(null);
    try { setTest(await api.testModel()); } catch (e) { setTestError(e instanceof Error ? e.message : String(e)); }
    finally { setTesting(false); conn.refresh(); }
  };

  const missing = new Set(conn.health?.missing_config ?? []);

  return (
    <div className="space-y-8">
      <PageHeader eyebrow="Settings" title="Settings" description="Check connection status and adjust app preferences. Secrets are never shown here." />

      <div className="grid gap-6 [&>*]:min-w-0 lg:grid-cols-2">
        <Panel title="Backend" actions={conn.backendError ? <Badge tone="bad" dot>Offline</Badge> : conn.health ? <Badge tone="ok" dot>Online</Badge> : <Badge dot>Checking</Badge>}>
          {conn.backendError ? <ErrorNotice error={conn.backendError} onRetry={conn.refresh} title="Cannot reach backend" /> : (
            <KeyValue items={[
              ["API base", <span className="font-mono text-xs">/api → 127.0.0.1:5000</span>],
              ["Health", conn.health?.status ?? "—"],
              ["API version", conn.health?.version ?? "—"],
            ]} />
          )}
          <button className="btn-secondary mt-4" onClick={conn.refresh}><RefreshCw className="size-4" /> Re-check</button>
        </Panel>

        <Panel title="Model connection" actions={
          level === "connected" ? <Badge tone="ok" dot>Connected</Badge> : level === "checking" ? <Badge dot>Checking</Badge> : <Badge tone="warn" dot>Unavailable</Badge>}>
          <p className="text-[13px] text-muted">Sends a plain grey test image to the live model. The result is not saved to history.</p>
          <button className="btn-primary mt-4" onClick={runTest} disabled={testing || !!conn.backendError}>
            {testing ? <Loader2 className="size-4 animate-spin" /> : <PlugZap className="size-4" />} Test live inference
          </button>
          {test && (test.ok ? (
            <p className="mt-4 flex items-start gap-2 rounded-md bg-ok-soft px-3 py-2.5 text-[13px] text-ok">
              <CheckCircle2 className="mt-0.5 size-4 shrink-0" />
              <span>Inference succeeded in {ms(test.latency_ms)}.<br /><span className="font-mono text-[11px] break-all">{test.model_id}</span></span>
            </p>
          ) : (
            <p className="mt-4 flex items-start gap-2 rounded-md bg-bad-soft px-3 py-2.5 text-[13px] text-bad">
              <XCircle className="mt-0.5 size-4 shrink-0" /> {test.error}
            </p>
          ))}
          {testError && <div className="mt-4"><ErrorNotice error={testError} /></div>}
        </Panel>

        <Panel title="Environment configuration" description="Values in backend/.env. Only whether each one is set is shown.">
          <ul className="divide-y divide-line">
            <li className="flex items-center justify-between py-2.5 text-sm">
              <span className="font-mono text-xs text-ink-2">INFERENCE_PROVIDER</span>
              {conn.status?.provider ? <Badge tone="info">{conn.status.provider}</Badge> : <Badge>Unknown</Badge>}
            </li>
            {ENV_VARS.map((v) => {
              const unknown = !conn.health;
              const set = !missing.has(v);
              return (
                <li key={v} className="flex items-center justify-between py-2.5 text-sm">
                  <span className="font-mono text-xs text-ink-2">{v}</span>
                  {unknown ? <Badge>Unknown</Badge> : set ? <Badge tone="ok" dot>Set</Badge> : <Badge tone="bad" dot>Missing</Badge>}
                </li>
              );
            })}
          </ul>
          {missing.size > 0 && (
            <p className="mt-3 text-[13px] text-muted">Add the missing values to <code className="font-mono">backend/.env</code> (see <code className="font-mono">.env.example</code>) and restart the backend.</p>
          )}
        </Panel>

        <Panel title="Application preferences" description="Stored in this browser only">
          <div className="divide-y divide-line">
            <Toggle label="Open result after analysis" description="Go straight to the result page when a prediction finishes."
              checked={prefs.autoOpenResult} onChange={(v) => update({ autoOpenResult: v })} />
            <Toggle label="Show class IDs" description="Show the model's numeric class IDs next to the probability bars."
              checked={prefs.showClassIds} onChange={(v) => update({ showClassIds: v })} />
            <label className="flex items-center justify-between gap-6 py-3">
              <span>
                <span className="block text-sm font-medium text-ink">History page size</span>
                <span className="mt-0.5 block text-[13px] text-muted">Number of results per page in History.</span>
              </span>
              <select className="h-9 rounded-md border border-line-strong bg-surface px-2 text-sm" value={prefs.historyPageSize}
                onChange={(e) => update({ historyPageSize: Number(e.target.value) })}>
                {[10, 20, 50, 100].map((n) => <option key={n} value={n}>{n}</option>)}
              </select>
            </label>
          </div>
          <button className="btn-ghost mt-2" onClick={reset}>Reset to defaults</button>
        </Panel>
      </div>
    </div>
  );
}
