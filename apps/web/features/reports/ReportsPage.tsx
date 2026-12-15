"use client";
/** Reports & publications: generate, download, publication workflow. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Download, FileText } from "lucide-react";
import { useState } from "react";
import { Button, Card, Chip, EmptyState, ErrorState, Eyebrow, Loading, Note, PageHead, StatusChip, Table, Td } from "@/components/ui";
import { API_URL, get, post } from "@/lib/api";
import { fmtDate } from "@/lib/format";

type Report = { id: string; kind: string; title: string; status: string; params: Record<string, unknown>; created_at: string };
type Publication = { id: string; title: string; status: string; run_id: string | null; report_id: string | null; is_public: boolean; created_by: string | null; approved_by: string | null };

const FORMATS = ["csv", "json", "xlsx", "geojson", "pdf"] as const;

export default function ReportsPage() {
  const qc = useQueryClient();
  const reports = useQuery<Report[]>({ queryKey: ["reports"], queryFn: () => get("/reports") });
  const kinds = useQuery<{ kind: string; title: string }[]>({ queryKey: ["report-kinds"], queryFn: () => get("/reports/kinds") });
  const pubs = useQuery<Publication[]>({ queryKey: ["publications"], queryFn: () => get("/reports/publications") });
  const [selected, setSelected] = useState("state_production");

  const generate = useMutation({
    mutationFn: (kind: string) => post<{ id: string }>("/reports/generate", { kind, params: {} }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reports"] }),
  });
  const createPub = useMutation({
    mutationFn: (reportId: string) => post<{ id: string; status: string }>("/reports/publications", {
      title: `Publication of ${kinds.data?.find((k) => k.kind === selected)?.title || selected}`,
      report_id: reportId,
    }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["publications"] }),
  });
  const pubAction = useMutation({
    mutationFn: (args: { id: string; action: string }) => post(`/reports/publications/${args.id}/action`, { action: args.action }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["publications"] }),
  });

  function download(reportId: string, fmt: string) {
    const token = window.localStorage.getItem("fico.token");
    fetch(`${API_URL}/reports/${reportId}/download/${fmt}`, { headers: token ? { Authorization: `Bearer ${token}` } : {} })
      .then(async (resp) => {
        if (!resp.ok) throw new Error(`download failed (${resp.status})`);
        const blob = await resp.blob();
        const url = URL.createObjectURL(blob);
        const a = document.createElement("a");
        a.href = url;
        a.download = `${selected}-${reportId.slice(0, 8)}.${fmt}`;
        a.click();
        URL.revokeObjectURL(url);
      })
      .catch((e) => window.alert((e as Error).message));
  }

  return (
    <div>
      <PageHead title="Reports & publications"
        sub="Real downloadable files generated from live database state — then a controlled publication workflow with independent approval." />

      <div className="grid lg:grid-cols-[1fr_1fr] gap-4 items-start">
        <Card>
          <Eyebrow>Generate a report</Eyebrow>
          <div className="grid gap-2 mt-3">
            {(kinds.data || []).map((k) => (
              <label key={k.kind} className="flex items-center gap-3 rounded-xl border border-line px-4 py-3 cursor-pointer hover:bg-mist has-[:checked]:bg-mist">
                <input type="radio" name="kind" checked={selected === k.kind} onChange={() => setSelected(k.kind)} />
                <FileText size={16} className="text-ok" aria-hidden />
                <span className="text-sm font-semibold flex-1">{k.title}</span>
              </label>
            ))}
          </div>
          <Button variant="lime" className="mt-4" onClick={() => generate.mutate(selected)}
            disabled={generate.isPending}>
            {generate.isPending ? "Generating…" : "Generate report"}
          </Button>
          {generate.error && <p className="text-danger text-sm font-semibold mt-2">{(generate.error as Error).message}</p>}
        </Card>

        <Card>
          <Eyebrow>Generated reports</Eyebrow>
          {reports.isLoading ? <Loading /> : !reports.data?.length ? (
            <p className="text-muted text-sm mt-3">No reports generated in this session yet.</p>
          ) : (
            <ul className="grid gap-2 mt-3 max-h-[360px] overflow-y-auto">
              {reports.data.map((r) => (
                <li key={r.id} className="rounded-xl border border-line px-3.5 py-3">
                  <div className="flex items-center justify-between gap-2">
                    <span className="text-[13px] font-bold">{r.title}</span>
                    <span className="text-[11px] text-muted">{fmtDate(r.created_at)}</span>
                  </div>
                  <div className="flex flex-wrap gap-1.5 mt-2">
                    {FORMATS.map((f) => (
                      <button key={f} onClick={() => download(r.id, f)}
                        className="inline-flex items-center gap-1 rounded-md bg-mist px-2 py-1 text-[11px] font-bold hover:bg-line transition-colors">
                        <Download size={11} />{f.toUpperCase()}
                      </button>
                    ))}
                    <button onClick={() => createPub.mutate(r.id)}
                      className="inline-flex items-center rounded-md bg-lime px-2 py-1 text-[11px] font-bold text-ink hover:brightness-95">
                      Submit for publication
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </Card>
      </div>

      <Card className="mt-4">
        <h2 className="font-display font-bold text-lg">Publication workflow</h2>
        <p className="text-muted text-sm mt-1">draft → review → approved → published. Approval requires an officer other than the creator.</p>
        {pubs.isLoading ? <Loading /> : !pubs.data?.length ? (
          <EmptyState title="No publications" body="Generate a report and submit it for publication to start the workflow." />
        ) : (
          <Table head={["Title", "Status", "Run", "Created by", "Actions"]}>
            {pubs.data.map((p) => (
              <tr key={p.id}>
                <Td className="font-semibold max-w-[280px] whitespace-normal">{p.title}</Td>
                <Td><StatusChip status={p.status} /></Td>
                <Td>{p.run_id ? p.run_id.slice(0, 8) : "—"}</Td>
                <Td>{p.created_by?.slice(0, 8) || "—"}</Td>
                <Td>
                  <div className="flex gap-1.5 flex-wrap">
                    {p.status === "draft" && (
                      <Button variant="outline" className="!min-h-[32px]" onClick={() => pubAction.mutate({ id: p.id, action: "submit_review" })}>Submit</Button>
                    )}
                    {p.status === "review" && (
                      <Button variant="lime" className="!min-h-[32px]" onClick={() => pubAction.mutate({ id: p.id, action: "approve" })}>Approve</Button>
                    )}
                    {p.status === "approved" && (
                      <Button className="!min-h-[32px]" onClick={() => pubAction.mutate({ id: p.id, action: "publish" })}>Publish</Button>
                    )}
                    {["draft", "review", "approved"].includes(p.status) && (
                      <Button variant="ghost" className="!min-h-[32px]" onClick={() => pubAction.mutate({ id: p.id, action: "withdraw" })}>Withdraw</Button>
                    )}
                  </div>
                </Td>
              </tr>
            ))}
          </Table>
        )}
        {pubAction.error && <p className="text-danger text-sm font-semibold mt-3">{(pubAction.error as Error).message}</p>}
        <Note>
          Published documents appear on the public site immediately; withdrawn ones disappear.
          Every transition is audit-logged and must reference a completed estimation run before approval.
        </Note>
      </Card>
    </div>
  );
}
