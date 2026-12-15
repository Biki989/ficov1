"use client";
/** Production analytics: full statistical workspace with methodology transparency. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Bar, BarChart, CartesianGrid, Cell, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Button, Card, Chip, EmptyState, ErrorState, Loading, Metric, PageHead, StatusChip, Table, Td } from "@/components/ui";
import { get, post } from "@/lib/api";
import { fmtDate, fmtKg, fmtNum, fmtPct } from "@/lib/format";

type Run = { id: string; design_id: string; domain: string; status: string; created_at: string; finished_at: string | null; error: string | null };
type RunDetail = {
  id: string; status: string; estimator_id: string; estimator_config: Record<string, unknown>;
  dataset_hash: string | null; frame_version: number | null; design_version: number | null;
  code_version: string; random_seed: number | null; assumptions: string[]; warnings: string[];
  result: {
    state_total: { estimate_kg: number; standard_error_kg: number; ci_lower_kg: number; ci_upper_kg: number; rse_percent: number; respondent_n: number; sampled_n: number; respondency_by_stratum: { stratum: string; sampled: number; responded: number; respondency_rate: number }[] };
    productivity: { kg_per_ha: number; se: number; ci: number[]; estimator_id: string } | null;
    district_domains: Record<string, { estimate_kg: number; standard_error_kg: number; ci_lower_kg: number; ci_upper_kg: number; rse_percent: number }>;
    species_domains: Record<string, { estimate_kg: number; standard_error_kg: number; rse_percent: number }>;
    period: string[];
  } | null;
};

export default function AnalyticsPage() {
  const [runId, setRunId] = useState<string | null>(null);
  const [showMethod, setShowMethod] = useState(true);
  const runs = useQuery<Run[]>({ queryKey: ["runs"], queryFn: () => get("/estimation/runs") });
  const detail = useQuery<RunDetail>({
    queryKey: ["run", runId],
    queryFn: () => get(`/estimation/runs/${runId}`),
    enabled: !!runId,
  });

  const activeId = runId || (runs.data || []).find((r) => r.status === "completed")?.id || null;
  const active = activeId ? runs.data!.find((r) => r.id === activeId) : null;
  const d = detail.data;

  const districtData = d?.result ? Object.entries(d.result.district_domains).map(([name, v]) => ({
    name: name.replace(" (demo)", ""),
    estimate: Math.round(v.estimate_kg / 1000),
    low: Math.round(v.ci_lower_kg / 1000),
    high: Math.round(v.ci_upper_kg / 1000),
  })) : [];

  const rerun = useMutation({
    mutationFn: () => post<{ run_id: string; status: string }>("/estimation/runs", {
      design_id: active?.design_id, domain: "state",
    }),
    onSuccess: (r) => { setRunId(r.run_id); detail.refetch(); runs.refetch(); },
  });

  if (runs.isLoading) return <Loading />;
  if (!runs.data?.length) {
    return <EmptyState title="No estimation runs yet"
      body="Approve a sampling design in the Sampling Studio, collect some responses, then execute a run."
      action={<a href="/command/sampling" className="text-sm font-bold underline underline-offset-4">Open Sampling Studio →</a>} />;
  }

  return (
    <div>
      <PageHead title="Production analytics"
        sub="Design-based estimates with honest uncertainty. Model predictions never mix with approved statistical estimates here."
        actions={
          <Button variant="lime" onClick={() => rerun.mutate()} disabled={rerun.isPending || !active?.design_id}>
            {rerun.isPending ? "Running…" : "Re-run estimation"}
          </Button>
        } />

      <div className="flex flex-wrap gap-2 mb-5">
        {runs.data.slice(0, 10).map((r) => (
          <button key={r.id} onClick={() => setRunId(r.id)}
            className={`rounded-full border px-3.5 py-1.5 text-[12px] font-bold transition-colors ${
              activeId === r.id ? "bg-ink text-white border-ink" : "bg-white text-muted border-line hover:bg-mist"}`}>
            {r.id.slice(0, 8)} · <StatusChip status={r.status} />
          </button>
        ))}
      </div>

      {rerun.error && <ErrorState message={(rerun.error as Error).message} />}
      {active && active.error && <ErrorState message={active.error} />}

      {!d || d.status !== "completed" ? (
        <Loading label="Loading run results…" />
      ) : (
        <div className="grid gap-4">
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <Metric tone="dark" label="Estimated production"
              value={fmtKg(d.result!.state_total.estimate_kg)}
              sub={<>95% CI {fmtKg(d.result!.state_total.ci_lower_kg)} – {fmtKg(d.result!.state_total.ci_upper_kg)}</>} />
            <Metric label="Standard error" value={fmtKg(d.result!.state_total.standard_error_kg)}
              sub={`RSE ${fmtPct(d.result!.state_total.rse_percent)}`} />
            <Metric label="Productivity" value={`${fmtNum(d.result!.productivity?.kg_per_ha)} kg/ha`}
              sub={d.result!.productivity ? `± ${fmtNum(d.result!.productivity.se, 0)} (linearized ratio)` : "unavailable"} />
            <Metric label="Respondency" value={`${fmtNum(d.result!.state_total.respondent_n)} / ${fmtNum(d.result!.state_total.sampled_n)}`}
              sub="responding / sampled units" />
          </div>

          {d.warnings.length > 0 && (
            <Card className="!border-[#F0D9B8] !bg-[#FFF7E0]">
              <p className="font-bold text-warn text-sm">Statistical quality warnings ({d.warnings.length})</p>
              <ul className="text-[13px] text-warn mt-2 grid gap-1">
                {d.warnings.map((w, i) => <li key={i}>• {w}</li>)}
              </ul>
            </Card>
          )}

          <div className="grid lg:grid-cols-[1.4fr_1fr] gap-4">
            <Card>
              <h2 className="font-display font-bold">District domains (95% CI bands)</h2>
              <p className="text-muted text-xs mt-1 mb-4">Zero-substitution domain estimation, tonnes.</p>
              <div className="h-[280px]" role="img" aria-label="District estimates with confidence bands">
                <ResponsiveContainer>
                  <BarChart data={districtData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
                    <CartesianGrid vertical={false} stroke="#E8EEE9" />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52665C" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: "#52665C" }} axisLine={false} tickLine={false} width={44} />
                    <Tooltip formatter={(v: number) => `${fmtNum(v)} t`} contentStyle={{ borderRadius: 10, borderColor: "#DCE5DF", fontSize: 12 }} />
                    <Bar dataKey="estimate" fill="#102D27" radius={[6, 6, 0, 0]} maxBarSize={52}>
                      {districtData.map((_, i) => <Cell key={i} fill={["#102D27", "#3267E3", "#287C5C"][i % 3]} />)}
                    </Bar>
                  </BarChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <h2 className="font-display font-bold">Species estimates</h2>
              <Table head={["Species", "Estimate", "RSE %"]}>
                {Object.entries(d.result!.species_domains).map(([code, v]) => (
                  <tr key={code}>
                    <Td className="capitalize">{code.replace(/_/g, " ")}</Td>
                    <Td>{fmtKg(v.estimate_kg)}</Td>
                    <Td>{fmtPct(v.rse_percent)}</Td>
                  </tr>
                ))}
              </Table>
            </Card>
          </div>

          <Card>
            <div className="flex items-center justify-between">
              <h2 className="font-display font-bold">Respondency by stratum</h2>
              <Chip tone="blue">nonresponse diagnostics</Chip>
            </div>
            <Table head={["Stratum", "Responded", "Sampled", "Rate"]}>
              {d.result!.state_total.respondency_by_stratum.map((r) => (
                <tr key={r.stratum}>
                  <Td className="max-w-[300px] whitespace-normal text-[12px]">{r.stratum}</Td>
                  <Td>{fmtNum(r.responded)}</Td>
                  <Td>{fmtNum(r.sampled)}</Td>
                  <Td className={r.respondency_rate < 0.6 ? "text-danger font-bold" : ""}>
                    {fmtPct(r.respondency_rate * 100, 0)}
                  </Td>
                </tr>
              ))}
            </Table>
          </Card>

          <Card>
            <button className="w-full flex items-center justify-between" onClick={() => setShowMethod(!showMethod)}
              aria-expanded={showMethod}>
              <h2 className="font-display font-bold text-lg">How was this calculated?</h2>
              <span className="text-muted text-sm">{showMethod ? "Hide" : "Show"}</span>
            </button>
            {showMethod && (
              <div className="grid md:grid-cols-2 gap-x-8 gap-y-3 mt-4 text-[13px]">
                <div><span className="text-muted">Estimator</span><p className="font-semibold"><code>{d.estimator_id}</code></p></div>
                <div><span className="text-muted">Configuration</span><p className="font-semibold"><code>{JSON.stringify(d.estimator_config)}</code></p></div>
                <div><span className="text-muted">Reporting period</span><p className="font-semibold">{d.result!.period.join(" → ")}</p></div>
                <div><span className="text-muted">Resource frame</span><p className="font-semibold">v{d.frame_version} · design v{d.design_version}</p></div>
                <div><span className="text-muted">Dataset hash</span><p className="font-semibold break-all"><code className="text-xs">{d.dataset_hash?.slice(0, 24)}…</code></p></div>
                <div><span className="text-muted">Code version</span><p className="font-semibold">v{d.code_version} · seed {d.random_seed}</p></div>
                <div><span className="text-muted">Calculated</span><p className="font-semibold">{(runs.data || []).find((r) => r.id === d.id)?.finished_at ? fmtDate(runs.data!.find((r) => r.id === d.id)!.finished_at) : "running"}</p></div>
                <div className="md:col-span-2">
                  <span className="text-muted">Assumptions</span>
                  <ul className="mt-1.5 grid gap-1.5 text-muted">
                    {d.assumptions.map((a, i) => <li key={i}>• {a}</li>)}
                  </ul>
                </div>
                <div className="md:col-span-2 text-muted">
                  <strong className="text-ink">Limitations.</strong> Estimates cover sampled frame units only;
                  nonresponse is handled by documented reweighting under the response-at-random assumption.
                  Production figures exclude transfers between resources and unrecorded events. Model
                  predictions (FICO Intelligence) are never shown or published as official estimates.
                </div>
              </div>
            )}
          </Card>
        </div>
      )}
    </div>
  );
}
