"use client";
/** Harvest records: event-level production with species lines and dispositions. */
import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import {
  Button, Card, Chip, EmptyState, ErrorState, Loading, Metric, PageHead,
  StatusChip, Table, Td, inputCls,
} from "@/components/ui";
import { get, type Page as PageT } from "@/lib/api";
import { fmtDate, fmtKg, fmtNum } from "@/lib/format";

type HarvestEvent = {
  id: string; resource_id: string; event_type: string; harvest_date: string;
  measurement_method: string; status: string; total_weight_kg: number;
  total_value_inr: number | null; recorded_via: string; note: string | null;
  lines: { id: string; species_name: string | null; weight_kg: number; dispositions: { disposition: string; weight_kg: number; price_inr_per_kg?: number }[] }[];
};

export default function HarvestPage() {
  const [page, setPage] = useState(1);
  const [method, setMethod] = useState("");
  const harvests = useQuery<PageT<HarvestEvent>>({
    queryKey: ["harvests", page, method],
    queryFn: () => get(`/harvest?page=${page}&page_size=20${method ? `&measurement_method=${method}` : ""}`),
  });
  const species = useQuery<{ id: string; code: string; name_english: string }[]>({
    queryKey: ["species"], queryFn: () => get("/species"),
  });

  const speciesName = (id: string | null) =>
    species.data?.find((s) => s.id === id)?.name_english || "—";

  return (
    <div>
      <PageHead title="Harvest records"
        sub="Production is recorded per event — partial harvests, species lines and dispositions — never as annual self-reported totals."
        actions={
          <select className={`${inputCls} w-48`} value={method} onChange={(e) => { setMethod(e.target.value); setPage(1); }}
            aria-label="Filter by measurement method">
            <option value="">All methods</option>
            <option value="measured_scale">Measured on scale</option>
            <option value="farmer_reported">Farmer-reported</option>
            <option value="surveyor_observed">Surveyor-observed</option>
            <option value="sample_weighing">Sample weighing</option>
          </select>
        } />

      {harvests.isLoading ? <Loading /> : harvests.error ? (
        <ErrorState message={(harvests.error as Error).message} />
      ) : !harvests.data?.items.length ? (
        <EmptyState title="No harvest events"
          body="Farmers and surveyors record harvests here; duplicates and implausible values are flagged automatically for review." />
      ) : (
        <div className="grid gap-4">
          <div className="grid grid-cols-2 xl:grid-cols-4 gap-4">
            <Metric label="Events (filtered)" value={fmtNum(harvests.data.total)} />
            <Metric label="Total weight (filtered)"
              value={fmtKg(harvests.data.items.reduce((s, e) => s + e.total_weight_kg, 0))}
              sub="current page" />
            <Metric label="Farmer-reported share"
              value={`${Math.round(100 * harvests.data.items.filter((e) => e.measurement_method === "farmer_reported").length / Math.max(1, harvests.data.items.length))}%`}
              sub="flagged for sample weighing" />
            <Metric label="Complete harvests"
              value={fmtNum(harvests.data.items.filter((e) => e.event_type === "complete").length)}
              sub="current page" />
          </div>

          {harvests.data.items.map((e) => (
            <Card key={e.id}>
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div>
                  <div className="flex items-center gap-2">
                    <h2 className="font-display font-bold text-[15px]">{e.id.slice(0, 8)}…</h2>
                    <Chip tone={e.event_type === "complete" ? "lime" : "neutral"}>{e.event_type}</Chip>
                    <StatusChip status={e.status} />
                    <Chip tone={e.measurement_method === "farmer_reported" ? "warn" : "blue"}>
                      {e.measurement_method.replace(/_/g, " ")}
                    </Chip>
                  </div>
                  <p className="text-muted text-[13px] mt-1.5">
                    {fmtDate(e.harvest_date)} · via {e.recorded_via} · {fmtKg(e.total_weight_kg, 1)}
                    {e.total_value_inr !== null && ` · ₹${fmtNum(e.total_value_inr)}`}
                  </p>
                </div>
              </div>
              <Table head={["Species", "Weight", "Dispositions"]} className="mt-3">
                {e.lines.map((ln) => (
                  <tr key={ln.id}>
                    <Td>{ln.species_name || "—"}</Td>
                    <Td>{fmtKg(ln.weight_kg, 1)}</Td>
                    <Td className="whitespace-normal">
                      <div className="flex flex-wrap gap-1.5">
                        {ln.dispositions.map((d, i) => (
                          <Chip key={i} tone="neutral">
                            {d.disposition.replace(/_/g, " ")} · {fmtNum(d.weight_kg, 1)} kg
                            {d.price_inr_per_kg ? ` · ₹${fmtNum(d.price_inr_per_kg)}/kg` : ""}
                          </Chip>
                        ))}
                      </div>
                    </Td>
                  </tr>
                ))}
              </Table>
            </Card>
          ))}

          <div className="flex items-center justify-between text-[13px]">
            <span className="text-muted tabular-nums">Page {harvests.data.page} of {harvests.data.pages}</span>
            <div className="flex gap-2">
              <Button variant="outline" disabled={page <= 1} onClick={() => setPage(page - 1)}>Previous</Button>
              <Button variant="outline" disabled={page >= harvests.data.pages} onClick={() => setPage(page + 1)}>Next</Button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
