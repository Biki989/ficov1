"use client";
/** Survey operations: kanban board, assignment, workload, nonresponse tracking. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import {
  Button, Card, Chip, ErrorState, Eyebrow, Field, Loading, PageHead,
  StatusChip, Table, Td, inputCls,
} from "@/components/ui";
import { get, post } from "@/lib/api";
import { fmtDate, fmtNum } from "@/lib/format";

type Assignment = {
  id: string; status: string; resource_code: string; resource_name: string | null;
  district_id: string; surveyor_id: string | null; scheduled_for: string | null;
  visited_on: string | null; priority: string | null; nonresponse_reason: string | null;
};
type Page<T> = { items: T[]; total: number };
type UserRow = { id: string; full_name: string; role: string; district_id: string | null };
type Workload = { surveyor_id: string; surveyor_name: string | null; counts: Record<string, number>; total: number };

const COLUMNS: { status: string; label: string }[] = [
  { status: "assigned", label: "Assigned" },
  { status: "in_progress", label: "In progress" },
  { status: "submitted", label: "Awaiting review" },
  { status: "approved", label: "Approved" },
  { status: "nonresponse", label: "Nonresponse" },
];

export default function SurveyOpsPage() {
  const qc = useQueryClient();
  const [selected, setSelected] = useState<Assignment | null>(null);
  const [statusFilter, setStatusFilter] = useState("");

  const assignments = useQuery<Page<Assignment>>({
    queryKey: ["assignments", statusFilter],
    queryFn: () => get(`/surveys/assignments?page_size=300${statusFilter ? `&status=${statusFilter}` : ""}`),
  });
  const surveyors = useQuery<UserRow[]>({
    queryKey: ["users"],
    queryFn: () => get("/admin/users?role=field_surveyor"),
  });
  const workload = useQuery<Workload[]>({ queryKey: ["workload"], queryFn: () => get("/surveys/workload") });

  const assign = useMutation({
    mutationFn: (args: { ids: string[]; surveyor_id: string | null; scheduled_for?: string }) =>
      post("/surveys/assignments/assign", {
        assignment_ids: args.ids, surveyor_id: args.surveyor_id,
        scheduled_for: args.scheduled_for || undefined,
      }),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["assignments"] }); setSelected(null); },
  });
  const transition = useMutation({
    mutationFn: (args: { id: string; to: string; reason?: string }) =>
      post(`/surveys/assignments/${args.id}/transition`,
        args.reason ? { to_status: args.to, nonresponse_reason: args.reason } : { to_status: args.to }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["assignments"] }),
  });
  const review = useMutation({
    mutationFn: (responseId: string) => post(`/surveys/responses/${responseId}/review`, { decision: "approved", note: "supervisor approved" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["assignments"] }),
  });

  const grouped = (status: string) => (assignments.data?.items || []).filter((a) => a.status === status);

  return (
    <div>
      <PageHead title="Survey operations"
        sub="Assignments, field progress and supervisor review — status transitions are validated server-side." />

      <div className="grid lg:grid-cols-[1fr_320px] gap-4 items-start">
        <Card>
          <div className="flex flex-wrap items-center justify-between gap-2 mb-4">
            <h2 className="font-display font-bold">Visit board</h2>
            <select className={`${inputCls} w-44`} value={statusFilter}
              onChange={(e) => setStatusFilter(e.target.value)} aria-label="Filter by status">
              <option value="">All statuses</option>
              {COLUMNS.map((c) => <option key={c.status} value={c.status}>{c.label}</option>)}
            </select>
          </div>
          {assignments.isLoading ? <Loading /> : assignments.error ? (
            <ErrorState message={(assignments.error as Error).message} />
          ) : (
            <div className="overflow-x-auto pb-2">
              <div className="flex gap-3 min-w-max">
                {COLUMNS.map((col) => {
                  const items = grouped(col.status);
                  return (
                    <div key={col.status} className="w-[248px] shrink-0">
                      <div className="flex items-center justify-between mb-2">
                        <p className="text-[12px] font-bold text-muted uppercase tracking-wide">{col.label}</p>
                        <Chip tone={items.length ? "blue" : "neutral"}>{items.length}</Chip>
                      </div>
                      <div className="grid gap-2 max-h-[420px] overflow-y-auto pr-1">
                        {items.length === 0 && <p className="text-xs text-muted px-1">No visits.</p>}
                        {items.slice(0, 30).map((a) => (
                          <button key={a.id} onClick={() => setSelected(a)}
                            className="text-left rounded-xl border border-line bg-surface px-3.5 py-3 hover:bg-mist transition-colors">
                            <div className="flex items-center justify-between gap-2">
                              <span className="text-[13px] font-bold">{a.resource_code}</span>
                              {a.priority === "high" && <Chip tone="danger">high</Chip>}
                            </div>
                            <p className="text-[11px] text-muted mt-1">
                              {fmtDate(a.scheduled_for)} · {a.surveyor_id ? surveyors.data?.find((u) => u.id === a.surveyor_id)?.full_name?.split(" ")[0] || "surveyor" : "unassigned"}
                            </p>
                            {a.nonresponse_reason && (
                              <p className="text-[11px] text-danger mt-1">Nonresponse: {a.nonresponse_reason}</p>
                            )}
                          </button>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          )}
        </Card>

        <div className="grid gap-4">
          {selected && (
            <Card>
              <div className="flex items-center justify-between">
                <h2 className="font-display font-bold text-[15px]">{selected.resource_code}</h2>
                <StatusChip status={selected.status} />
              </div>
              <p className="text-xs text-muted mt-1">Scheduled {fmtDate(selected.scheduled_for)} · visited {fmtDate(selected.visited_on)}</p>
              <div className="mt-4">
                <Field label="Assign surveyor">
                  <select className={inputCls} defaultValue={selected.surveyor_id || ""}
                    onChange={(e) => e.target.value && assign.mutate({ ids: [selected.id], surveyor_id: e.target.value })}
                    aria-label="Assign surveyor">
                    <option value="">— choose —</option>
                    {(surveyors.data || []).map((u) => (
                      <option key={u.id} value={u.id}>{u.full_name}</option>
                    ))}
                  </select>
                </Field>
                <div className="flex flex-wrap gap-2">
                  {selected.status === "assigned" && (
                    <Button onClick={() => transition.mutate({ id: selected.id, to: "in_progress" })}>Start visit</Button>
                  )}
                  {selected.status === "submitted" && (
                    <Button variant="lime" onClick={() => review.mutate(selected.id)}>Approve response</Button>
                  )}
                  {selected.status === "in_progress" && (
                    <Button variant="outline" onClick={() => {
                      const reason = window.prompt("Nonresponse reason (refusal / absent / inaccessible):");
                      if (reason) transition.mutate({ id: selected.id, to: "nonresponse", reason });
                    }}>Record nonresponse</Button>
                  )}
                </div>
                {transition.error && <p className="text-danger text-xs mt-2 font-semibold">{(transition.error as Error).message}</p>}
              </div>
            </Card>
          )}

          <Card>
            <Eyebrow>Surveyor workload</Eyebrow>
            <Table head={["Surveyor", "Open", "Done", "Total"]}>
              {(workload.data || []).map((w) => (
                <tr key={w.surveyor_id}>
                  <Td>{w.surveyor_name || w.surveyor_id.slice(0, 8)}</Td>
                  <Td>{fmtNum((w.counts.assigned || 0) + (w.counts.in_progress || 0))}</Td>
                  <Td>{fmtNum(w.counts.approved || 0)}</Td>
                  <Td className="font-bold">{fmtNum(w.total)}</Td>
                </tr>
              ))}
            </Table>
            {(workload.data || []).length === 0 && <p className="text-muted text-sm mt-2">No assignments yet.</p>}
          </Card>
        </div>
      </div>
    </div>
  );
}
