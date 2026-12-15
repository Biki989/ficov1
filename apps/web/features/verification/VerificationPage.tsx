"use client";
/** Verification centre: inbox, sample weighing, resolutions. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  Button, Card, Chip, EmptyState, ErrorState, Eyebrow, Field, Loading, Note,
  PageHead, StatusChip, inputCls,
} from "@/components/ui";
import { get, post } from "@/lib/api";
import { fmtDate, fmtNum } from "@/lib/format";

type Task = {
  id: string; kind: string; entity_type: string; entity_id: string;
  entity_context: { kg: number; date: string; method: string; resource_code: string | null } | null;
  anomaly_score: number | null; reason: string; status: string;
  resolution_note: string | null; reopened_count: number; created_at: string; resolved_at: string | null;
};
type Page<T> = { items: T[]; total: number };

export default function VerificationPage() {
  const qc = useQueryClient();
  const [status, setStatus] = useState("open");
  const [active, setActive] = useState<Task | null>(null);

  const tasks = useQuery<Page<Task>>({
    queryKey: ["verification-tasks", status],
    queryFn: () => get(`/verification/tasks?page_size=50${status ? `&status=${status}` : ""}`),
  });
  const generate = useMutation({
    mutationFn: () => post<{ created: number }>("/verification/tasks/generate"),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["verification-tasks"] }),
  });
  const resolve = useMutation({
    mutationFn: (args: { id: string; decision: string; note: string; measured?: Record<string, number> }) =>
      post(`/verification/tasks/${args.id}/resolve`, {
        decision: args.decision, note: args.note,
        measured_value_json: args.measured || undefined,
      }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["verification-tasks"] }); setActive(null); },
  });

  return (
    <div>
      <PageHead title="Verification centre"
        sub="Human review of duplicates, outliers, missing measurements and GPS inconsistencies. Anomaly scores prioritise review only — they never auto-reject records."
        actions={
          <Button variant="outline" onClick={() => generate.mutate()} disabled={generate.isPending}>
            {generate.isPending ? "Scanning…" : "Run detection scan"}
          </Button>
        } />
      {generate.data && <Note>{generate.data.created} new review task(s) created from the detection heuristics.</Note>}
      {generate.error && <p className="text-danger text-sm mt-3">{(generate.error as Error).message}</p>}

      <div className="grid lg:grid-cols-[1fr_360px] gap-4 mt-4 items-start">
        <Card>
          <div className="flex gap-2 mb-4">
            {["open", "approved", "rejected", "clarified", ""].map((s) => (
              <button key={s || "all"} onClick={() => setStatus(s)}
                className={`rounded-full px-3.5 py-1.5 text-[12px] font-bold border ${
                  status === s ? "bg-ink text-white border-ink" : "bg-white text-muted border-line"}`}>
                {s || "all"}
              </button>
            ))}
          </div>
          {tasks.isLoading ? <Loading /> : tasks.error ? (
            <ErrorState message={(tasks.error as Error).message} />
          ) : !tasks.data?.items.length ? (
            <EmptyState title="Inbox empty" body="No verification tasks with this status. Run a detection scan to find records needing review." />
          ) : (
            <ul className="grid gap-2">
              {tasks.data.items.map((t) => (
                <li key={t.id}>
                  <button onClick={() => setActive(t)}
                    className={`w-full text-left rounded-xl border px-4 py-3.5 transition-colors ${
                      active?.id === t.id ? "border-ink bg-mist" : "border-line hover:bg-mist"}`}>
                    <div className="flex items-center justify-between gap-2">
                      <span className="text-[13px] font-bold capitalize">{t.kind.replace(/_/g, " ")}</span>
                      <StatusChip status={t.status} />
                    </div>
                    <p className="text-[13px] text-muted mt-1">{t.reason}</p>
                    {t.entity_context && (
                      <p className="text-[11px] text-muted mt-1">
                        {t.entity_context.resource_code} · {fmtNum(t.entity_context.kg, 1)} kg · {fmtDate(t.entity_context.date)} · {t.entity_context.method.replace(/_/g, " ")}
                      </p>
                    )}
                    {t.anomaly_score !== null && (
                      <Chip tone={t.anomaly_score > 0.6 ? "danger" : "warn"} className="mt-2">
                        anomaly score {t.anomaly_score.toFixed(2)}
                      </Chip>
                    )}
                  </button>
                </li>
              ))}
            </ul>
          )}
        </Card>

        {active && (
          <Card>
            <Eyebrow>Review</Eyebrow>
            <h2 className="font-display font-bold text-[15px] mt-1 capitalize">{active.kind.replace(/_/g, " ")}</h2>
            <p className="text-muted text-[13px] mt-2">{active.reason}</p>
            <ResolutionPanel task={active} onResolve={(args) => resolve.mutate({ id: active.id, ...args })}
              busy={resolve.isPending} error={(resolve.error as Error)?.message} />
          </Card>
        )}
      </div>
    </div>
  );
}

function ResolutionPanel({ task, onResolve, busy, error }: {
  task: Task;
  onResolve: (args: { decision: string; note: string; measured?: Record<string, number> }) => void;
  busy: boolean; error?: string;
}) {
  const [note, setNote] = useState("");
  const [weight, setWeight] = useState("");
  const isWeighable = task.kind === "missing_measurement" || task.kind === "random_verification";

  return (
    <div className="mt-4">
      {isWeighable && (
        <>
          <Field label="Measured total weight (kg)" hint="Sample-weighing evidence replaces the reported value on approval">
            <input className={inputCls} type="number" min="0" step="0.1" value={weight}
              onChange={(e) => setWeight(e.target.value)} placeholder="e.g. 118.4" />
          </Field>
          <Field label="Weighing note">
            <input className={inputCls} value={note} onChange={(e) => setNote(e.target.value)}
              placeholder="Instrument, sample size, procedure…" />
          </Field>
        </>
      )}
      {!isWeighable && (
        <Field label="Resolution note" required>
          <textarea className={inputCls} rows={3} value={note} onChange={(e) => setNote(e.target.value)}
            placeholder="Documented reason for the decision…" />
        </Field>
      )}
      {error && <p role="alert" className="text-danger text-xs font-semibold mb-2">{error}</p>}
      <div className="flex flex-wrap gap-2">
        <Button variant="lime" disabled={busy || note.length < 3}
          onClick={() => onResolve({
            decision: "approved", note,
            measured: weight ? { total_weight_kg: parseFloat(weight) } : undefined,
          })}>
          Approve
        </Button>
        <Button variant="danger" disabled={busy || note.length < 3}
          onClick={() => onResolve({ decision: "rejected", note })}>
          Reject with reason
        </Button>
        <Button variant="outline" disabled={busy || note.length < 3}
          onClick={() => onResolve({ decision: "clarified", note })}>
          Mark clarified
        </Button>
      </div>
    </div>
  );
}
