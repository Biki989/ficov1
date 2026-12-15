"use client";
import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { Card, EmptyState, ErrorState, Eyebrow, Loading, Note, PageHead } from "@/components/ui";
import { get } from "@/lib/api";
import { fmtNum } from "@/lib/format";

type PublicStats = {
  has_estimate: boolean;
  message?: string;
  period?: string;
  state?: { estimate_tonnes: number; ci_lower_tonnes: number; ci_upper_tonnes: number; rse_percent: number; productivity_kg_per_ha: number | null; sample_n: number };
  districts?: { domain: string; estimate_tonnes: number; ci_lower_tonnes: number; ci_upper_tonnes: number }[];
  species?: { code: string; estimate_tonnes: number }[];
  disclosure_note?: string;
  run_reference?: string;
};

export default function PublicStatistics() {
  const { data, isLoading, error, refetch } = useQuery<PublicStats>({
    queryKey: ["public-stats"],
    queryFn: () => get<PublicStats>("/public/statistics"),
  });

  if (isLoading) return <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-12"><Loading /></div>;
  if (error) return <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-12"><ErrorState message={(error as Error).message} retry={refetch} /></div>;

  const districtData = (data?.districts || []).map((d) => ({
    name: d.domain.replace(" (demo)", ""),
    tonnes: d.estimate_tonnes,
    low: d.ci_lower_tonnes,
    high: d.ci_upper_tonnes,
  }));

  return (
    <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-12">
      <PageHead
        title="Public statistics"
        sub="Aggregate estimates published from approved statistical runs. Small cells are suppressed to protect confidentiality."
      />
      {!data?.has_estimate ? (
        <EmptyState title="No published estimate yet"
          body={data?.message || "Once the department approves and publishes an estimation run, aggregate statistics appear here."} />
      ) : (
        <div className="grid gap-5">
          <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4">
            <Card><Eyebrow>Estimated production</Eyebrow>
              <p className="font-display font-bold text-[30px] tabular-nums mt-1">{fmtNum(data.state!.estimate_tonnes)} t</p></Card>
            <Card><Eyebrow>95% confidence interval</Eyebrow>
              <p className="font-display font-bold text-[30px] tabular-nums mt-1">{fmtNum(data.state!.ci_lower_tonnes)}–{fmtNum(data.state!.ci_upper_tonnes)} t</p></Card>
            <Card><Eyebrow>Relative standard error</Eyebrow>
              <p className="font-display font-bold text-[30px] tabular-nums mt-1">{fmtNum(data.state!.rse_percent)}%</p></Card>
            <Card><Eyebrow>Productivity</Eyebrow>
              <p className="font-display font-bold text-[30px] tabular-nums mt-1">{fmtNum(data.state!.productivity_kg_per_ha)} kg/ha</p></Card>
          </div>

          <Card>
            <h2 className="font-display font-bold text-lg">District estimates</h2>
            <p className="text-muted text-sm mb-4">Reporting period {data.period}. Bars show the estimated total per district (tonnes).</p>
            {districtData.length === 0 ? (
              <EmptyState title="No district detail published" body="The published run does not include district-level detail above the suppression threshold." />
            ) : (
              <div className="h-[280px]" role="img" aria-label="Bar chart of district production estimates">
                <ResponsiveContainer>
                  <BarChart data={districtData} margin={{ top: 8, right: 8, left: 0, bottom: 8 }}>
                    <CartesianGrid vertical={false} stroke="#E8EEE9" />
                    <XAxis dataKey="name" tick={{ fontSize: 12, fill: "#52665C" }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 12, fill: "#52665C" }} axisLine={false} tickLine={false} width={44} />
                    <Tooltip formatter={(v: number) => `${fmtNum(v)} t`} contentStyle={{ borderRadius: 10, borderColor: "#DCE5DF", fontSize: 12 }} />
                    <Bar dataKey="tonnes" fill="#102D27" radius={[6, 6, 0, 0]} maxBarSize={54} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </Card>

          {data.species && data.species.length > 0 && (
            <Card>
              <h2 className="font-display font-bold text-lg">Species composition</h2>
              <div className="grid sm:grid-cols-3 gap-3 mt-4">
                {data.species.map((s) => (
                  <div key={s.code} className="rounded-xl bg-mist p-4">
                    <p className="font-bold text-sm capitalize">{s.code.replace(/_/g, " ")}</p>
                    <p className="font-display font-bold text-[22px] tabular-nums mt-1">{fmtNum(s.estimate_tonnes)} t</p>
                  </div>
                ))}
              </div>
            </Card>
          )}

          <Note>
            <strong>How was this calculated?</strong> Estimates come from the latest completed
            statistical run (reference <code className="text-xs">{data.run_reference?.slice(0, 8)}</code>),
            computed by the stratified SRSWOR engine over sampled records with documented
            nonresponse handling. See the <a href="/methodology" className="underline font-semibold">methodology page</a> for formulas and assumptions.
          </Note>
          <p className="text-[11px] text-muted">{data.disclosure_note}</p>
        </div>
      )}
    </div>
  );
}
