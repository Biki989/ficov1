"use client";
/** FICO Command overview dashboard — every metric computed from the database. */
import { useQuery } from "@tanstack/react-query";
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import Link from "next/link";
import { Bar, Card, Chip, EmptyState, ErrorState, Eyebrow, Loading, Metric, PageHead, StatusChip, Table, Td } from "@/components/ui";
import { get } from "@/lib/api";
import { fmtDate, fmtKg, fmtNum, fmtPct } from "@/lib/format";

type Dashboard = {
  has_estimate: boolean;
  message?: string;
  run?: { id: string; finished_at: string; estimator_id: string; warnings: string[]; random_seed: number | null; code_version: string };
  state_total?: { estimate_kg: number; standard_error_kg: number; ci_lower_kg: number; ci_upper_kg: number; rse_percent: number; productivity_kg_per_ha: number | null; sample_n: number; population_n: number; period: string };
  districts?: { domain: string; estimate_kg: number; se_kg: number; ci_lower_kg: number; ci_upper_kg: number; rse_percent: number }[];
  species?: { code: string; estimate_kg: number; se_kg: number; rse_percent: number }[];
  operations?: { registered_resources: number; total_assignments: number; approved_visits: number; pending_verification: number; open_verification_tasks: number };
};

export default function CommandDashboard() {
  const { data, isLoading, error, refetch } = useQuery<Dashboard>({
    queryKey: ["command-dashboard"],
    queryFn: () => get<Dashboard>("/estimation/dashboard"),
    refetchInterval: 60_000,
  });
  const runs = useQuery<{ id: string; domain: string; status: string; created_at: string }[]>({
    queryKey: ["recent-runs"],
    queryFn: () => get("/estimation/runs"),
  });

  if (isLoading) return <Loading />;
  if (error) return <ErrorState message={(error as Error).message} retry={refetch} />;

  const ops = data?.operations;
  const districtData = (data?.districts || []).map((d) => ({
    name: d.domain.replace(" (demo)", ""),
    low: Math.round(d.ci_lower_kg / 1000),
    estimate: Math.round(d.estimate_kg / 1000),
    high: Math.round(d.ci_upper_kg / 1000),
  }));

  return (
    <div>
      <PageHead title="Overview"
        sub="State of the survey programme — computed live from the demonstration database."
        actions={<Chip tone="lime">demo data</Chip>} />

      {!data?.has_estimate ? (
        <EmptyState title="No completed estimation run yet"
          body={data?.message || "Approve a sampling design and execute an estimation run to populate this dashboard."}
          action={<Link href="/command/sampling" className="text-sm font-bold underline underline-offset-4">Open Sampling Studio →</Link>} />
      ) : (
        <>
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <Metric tone="dark" label={`Estimated production · ${data.state_total!.period}`}
              value={fmtKg(data.state_total!.estimate_kg)}
              sub={<>95% CI {fmtKg(data.state_total!.ci_lower_kg)} – {fmtKg(data.state_total!.ci_upper_kg)}</>} />
            <Metric label="Relative standard error" value={fmtPct(data.state_total!.rse_percent)}
              sub={`target ≤ 10% · SE ${fmtKg(data.state_total!.standard_error_kg)}`} />
            <Metric label="Productivity" value={`${fmtNum(data.state_total!.productivity_kg_per_ha)} kg/ha`}
              sub={`${fmtNum(data.state_total!.sample_n)} respondents / ${fmtNum(data.state_total!.population_n)} frame`} />
            <Metric label="Registered ponds & tanks" value={fmtNum(ops?.registered_resources)}
              sub={<Link href="/command/resources" className="underline">Open registry →</Link>} />
          </div>

          <div className="grid lg:grid-cols-[1.6fr_1fr] gap-4 mt-4">
            <Card>
              <div className="flex items-center justify-between">
                <h2 className="font-display font-bold">District estimates with 95% CI</h2>
                <Link href="/command/analytics" className="text-xs font-bold underline underline-offset-4">Full analytics →</Link>
              </div>
              <p className="text-muted text-xs mt-1 mb-4">Tonnes per district (zero-substitution domain estimates; overlapping intervals are not significant differences).</p>
              <div className="h-[260px]" role="img" aria-label="District production estimates with confidence intervals">
                <ResponsiveContainer>
                  <AreaChart data={districtData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
                    <CartesianGrid vertical={false} stroke="#E8EEE9" />
                    <XAxis dataKey="name" tick={{ fontSize: 11, fill: "#52665C" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: "#52665C" }} axisLine={false} tickLine={false} width={42} />
                    <Tooltip formatter={(v: number) => `${fmtNum(v)} t`} contentStyle={{ borderRadius: 10, borderColor: "#DCE5DF", fontSize: 12 }} />
                    <Area type="monotone" dataKey="high" stroke="none" fill="#C9F45D" fillOpacity={0.35} name="CI upper" />
                    <Area type="monotone" dataKey="low" stroke="none" fill="#F2F5F3" fillOpacity={1} name="CI lower" />
                    <Area type="monotone" dataKey="estimate" stroke="#102D27" strokeWidth={2} fill="none" name="Estimate" dot={{ r: 3 }} />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            </Card>

            <Card>
              <h2 className="font-display font-bold">Field operations</h2>
              <div className="grid gap-4 mt-4">
                <div>
                  <div className="flex justify-between text-[13px] mb-1.5">
                    <span className="text-muted">Visit completion</span>
                    <span className="font-bold tabular-nums">{fmtNum(ops?.approved_visits)} / {fmtNum(ops?.total_assignments)}</span>
                  </div>
                  <Bar pct={ops && ops.total_assignments ? 100 * ops.approved_visits / ops.total_assignments : 0} />
                </div>
                <div className="grid grid-cols-2 gap-3 pt-2">
                  <div className="rounded-xl bg-mist p-3.5">
                    <p className="text-[11px] text-muted font-semibold">Pending verification</p>
                    <p className="font-display font-bold text-[22px] tabular-nums mt-1">{fmtNum(ops?.pending_verification)}</p>
                    <Link href="/command/verification" className="text-[11px] font-bold underline underline-offset-2">Review →</Link>
                  </div>
                  <div className="rounded-xl bg-mist p-3.5">
                    <p className="text-[11px] text-muted font-semibold">Open quality tasks</p>
                    <p className="font-display font-bold text-[22px] tabular-nums mt-1">{fmtNum(ops?.open_verification_tasks)}</p>
                    <Link href="/command/verification" className="text-[11px] font-bold underline underline-offset-2">Inspect →</Link>
                  </div>
                </div>
                <div className="rounded-xl border border-line p-3.5 text-xs text-muted">
                  <p className="font-bold text-ink text-[13px] mb-1">Latest run</p>
                  <p>Estimator: <code>{data.run?.estimator_id}</code></p>
                  <p className="mt-1">Finished {fmtDate(data.run?.finished_at)} · code v{data.run?.code_version} · seed {data.run?.random_seed ?? "—"}</p>
                  {data.run?.warnings?.length ? (
                    <div className="mt-2"><StatusChip status="reopened" /> <span className="align-middle">{data.run.warnings.length} quality warning(s)</span></div>
                  ) : (
                    <div className="mt-2"><Chip tone="green">No statistical warnings</Chip></div>
                  )}
                </div>
              </div>
            </Card>
          </div>

          <div className="grid lg:grid-cols-2 gap-4 mt-4">
            <Card>
              <h2 className="font-display font-bold">Species composition</h2>
              <Table head={["Species", "Estimate", "SE", "RSE %"]}>
                {(data.species || []).map((s) => (
                  <tr key={s.code}>
                    <Td><span className="capitalize">{s.code.replace(/_/g, " ")}</span></Td>
                    <Td>{fmtKg(s.estimate_kg)}</Td>
                    <Td>{fmtKg(s.se_kg)}</Td>
                    <Td>{fmtPct(s.rse_percent)}</Td>
                  </tr>
                ))}
              </Table>
            </Card>
            <Card>
              <h2 className="font-display font-bold">Recent estimation runs</h2>
              <Table head={["Run", "Domain", "Status", "Created"]}>
                {(runs.data || []).slice(0, 8).map((r) => (
                  <tr key={r.id}>
                    <Td><Link href="/command/analytics" className="font-semibold underline underline-offset-2">{r.id.slice(0, 8)}</Link></Td>
                    <Td>{r.domain}</Td>
                    <Td><StatusChip status={r.status} /></Td>
                    <Td>{fmtDate(r.created_at)}</Td>
                  </tr>
                ))}
              </Table>
            </Card>
          </div>

          <Eyebrow className="mt-6">Statistical quality</Eyebrow>
          <Card className="mt-2">
            <p className="text-sm text-muted leading-relaxed">
              All figures on this page are computed by the stratified SRSWOR engine from stored
              harvest records of sampled resources, with documented respondent-based nonresponse
              handling. Run <code className="text-xs">{data.run?.id.slice(0, 8)}</code> carries
              {" "}{data.run?.warnings?.length || 0} statistical warning(s) and its full
              assumptions in the <Link href="/command/analytics" className="underline font-semibold">analytics workspace</Link>.
              Demonstration data is synthetic and clearly labelled; these are not official statistics.
            </p>
          </Card>
        </>
      )}
    </div>
  );
}
