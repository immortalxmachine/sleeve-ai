import { useState } from "react";
import { Link } from "react-router-dom";
import { ChevronLeft, ChevronRight, Eye, History, ScanSearch, Trash2 } from "lucide-react";
import { ConfirmDialog } from "../components/ConfirmDialog";
import { Badge, EmptyState, ErrorNotice, LoadingBlock, PageHeader, Panel } from "../components/ui";
import { useAsync } from "../hooks/useAsync";
import { useConnection } from "../hooks/useModelStatus";
import { api } from "../services/api";
import type { PredictionResult } from "../types/api";
import { classColor } from "../utils/classes";
import { dateTime, pct, titleCase } from "../utils/format";
import { loadPrefs } from "../utils/preferences";

export default function HistoryPage() {
  const pageSize = loadPrefs().historyPageSize;
  const [page, setPage] = useState(0);
  const [cls, setCls] = useState<string | null>(null);
  const { status } = useConnection();
  const { data, error, loading, reload } = useAsync(
    () => api.history({ limit: pageSize, offset: page * pageSize, cls }), [page, cls, pageSize]);
  const [target, setTarget] = useState<PredictionResult | null>(null);
  const [deleting, setDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState<string | null>(null);

  const totalPages = data ? Math.max(1, Math.ceil(data.total / pageSize)) : 1;

  const confirmDelete = async () => {
    if (!target) return;
    setDeleting(true);
    setDeleteError(null);
    try {
      await api.deletePrediction(target.id);
      setTarget(null);
      if (data && data.items.length === 1 && page > 0) setPage(page - 1); else reload();
    } catch (e) {
      setDeleteError(e instanceof Error ? e.message : String(e));
      setTarget(null);
    } finally {
      setDeleting(false);
    }
  };

  const filters = [null, ...(status?.classes ?? [])];

  return (
    <div className="space-y-8">
      <PageHeader eyebrow="History" title="Analysis history"
        description="Every image you have analysed, with its predicted class and confidence."
        actions={<Link to="/analyze" className="btn-primary"><ScanSearch className="size-4" /> Analyze image</Link>} />

      {deleteError && <ErrorNotice error={deleteError} title="Delete failed" />}

      <Panel
        bodyClassName=""
        title={data ? <span className="num">{data.total} {data.total === 1 ? "result" : "results"}{cls ? ` · ${titleCase(cls)}` : ""}</span> : "Results"}
        actions={
          <div className="flex flex-wrap gap-1" role="group" aria-label="Filter by class">
            {filters.map((c) => (
              <button key={c ?? "all"} onClick={() => { setCls(c); setPage(0); }} aria-pressed={cls === c}
                className={`rounded-full border px-2.5 py-0.5 text-xs font-medium transition-colors ${cls === c ? "border-ink bg-ink text-paper" : "border-line text-ink-2 hover:bg-sunken"}`}>
                {c ? titleCase(c) : "All"}
              </button>
            ))}
          </div>
        }
      >
        {error ? <div className="p-5"><ErrorNotice error={error} onRetry={reload} /></div> :
          loading && !data ? <LoadingBlock /> :
          !data?.items.length ? (
            <EmptyState icon={<History className="size-5" />}
              title={cls ? `No ${titleCase(cls)} predictions` : "No history yet"}
              description={cls ? "Try another filter." : "Analyse an image and it will be recorded here."}
              action={!cls && <Link to="/analyze" className="btn-secondary">Analyze an image</Link>} />
          ) : (
            <div className="relative overflow-x-auto">
              <table className="w-full min-w-[640px] text-sm">
                <thead>
                  <tr className="border-b border-line text-left text-xs text-muted">
                    <th className="px-5 py-2.5 font-medium">Image</th>
                    <th className="px-3 py-2.5 font-medium">Date</th>
                    <th className="px-3 py-2.5 font-medium">Predicted class</th>
                    <th className="px-3 py-2.5 text-right font-medium">Confidence</th>
                    <th className="px-5 py-2.5 text-right font-medium"><span className="sr-only">Actions</span></th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-line">
                  {data.items.map((r) => (
                    <tr key={r.id} className="hover:bg-paper">
                      <td className="px-5 py-2.5">
                        <Link to={`/results/${r.id}`} className="flex items-center gap-3">
                          <img src={r.image_url} alt="" loading="lazy" className="size-10 shrink-0 rounded bg-sunken object-cover" />
                          <span className="max-w-[220px] truncate font-medium text-ink">{r.original_name}</span>
                        </Link>
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5 text-muted">{dateTime(r.created_at)}</td>
                      <td className="px-3 py-2.5">
                        <span className="flex items-center gap-2">
                          <span className="size-2 rounded-full" style={{ background: classColor(r.top_class) }} />
                          {titleCase(r.top_class)}
                          {r.low_confidence && <Badge tone="warn">Low</Badge>}
                        </span>
                      </td>
                      <td className="px-3 py-2.5 text-right num">{pct(r.confidence)}</td>
                      <td className="px-5 py-2.5">
                        <div className="flex justify-end gap-1">
                          <Link to={`/results/${r.id}`} className="btn-ghost h-8 px-2" aria-label={`View ${r.original_name}`}><Eye className="size-4" /></Link>
                          <button className="btn-ghost h-8 px-2 text-bad" aria-label={`Delete ${r.original_name}`} onClick={() => setTarget(r)}><Trash2 className="size-4" /></button>
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        {data && data.total > pageSize && (
          <div className="flex items-center justify-between border-t border-line px-5 py-3 text-sm">
            <span className="text-muted num">Page {page + 1} of {totalPages}</span>
            <div className="flex gap-2">
              <button className="btn-secondary h-8" disabled={page === 0} onClick={() => setPage(page - 1)}><ChevronLeft className="size-4" /> Previous</button>
              <button className="btn-secondary h-8" disabled={page + 1 >= totalPages} onClick={() => setPage(page + 1)}>Next <ChevronRight className="size-4" /></button>
            </div>
          </div>
        )}
      </Panel>

      <ConfirmDialog open={!!target} busy={deleting} title="Delete this result?"
        message={`“${target?.original_name}” and its stored image will be permanently removed from history.`}
        onConfirm={confirmDelete} onCancel={() => setTarget(null)} />
    </div>
  );
}
