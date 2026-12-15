"use client";
/** Environmental intelligence: sources, acquisition, observation history. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Button, Card, Chip, EmptyState, ErrorState, Eyebrow, Loading, Note, PageHead, Table, Td, inputCls } from "@/components/ui";
import { get, post, type Page as PageT } from "@/lib/api";
import { fmtDate, fmtNum } from "@/lib/format";

type Source = { key: string; name: string; kind: string; license: string | null; requires_credentials: boolean; spatial_resolution: string | null; temporal_resolution: string | null; enabled: boolean };
type Resource = { id: string; resource_code: string; name: string | null };
type Observation = { id: string; variable: string; obs_kind: string; obs_date: string; value: number | null; unit: string; source_key: string; quality_flag: string | null; resolution_note: string | null; fetched_at: string };

export default function EnvironmentPage() {
  const sources = useQuery<{ sources: Source[]; note: string }>({ queryKey: ["env-sources"], queryFn: () => get("/environment/sources") });
  const resources = useQuery<PageT<Resource>>({ queryKey: ["env-resources"], queryFn: () => get("/resources?page_size=100") });
  const [resourceId, setResourceId] = useState("");
  const [acquireResult, setAcquireResult] = useState<string | null>(null);

  const observations = useQuery<{ observations: Observation[]; freshness: Record<string, { latest: string; source: string; kind: string }> }>({
    queryKey: ["env-obs", resourceId],
    queryFn: () => get(`/environment/resources/${resourceId}/observations`),
    enabled: !!resourceId,
  });
  const acquire = useMutation({
    mutationFn: () => post<{ sources: Record<string, { status: string; stored?: number; error?: string }> }>(
      `/environment/resources/${resourceId}/acquire?date_from=2025-06-01&date_to=2025-08-31`),
    onSuccess: (r) => {
      setAcquireResult(Object.entries(r.sources).map(([k, v]) => `${k}: ${v.status}${v.stored ? ` (${v.stored} values)` : v.error ? ` (${v.error})` : ""}`).join(" · "));
      observations.refetch();
    },
    onError: (e) => setAcquireResult(`Acquisition failed: ${(e as Error).message}`),
  });

  return (
    <div>
      <PageHead title="Environmental intelligence"
        sub="Openly licensed weather and climate data acquired by resource coordinates — with caching, retries and source attribution." />

      <div className="grid lg:grid-cols-[1fr_360px] gap-4 items-start">
        <div className="grid gap-4">
          <Card>
            <Eyebrow>Acquire for a resource</Eyebrow>
            <div className="flex flex-wrap gap-2 mt-3">
              <select className={`${inputCls} sm:w-72`} value={resourceId} onChange={(e) => setResourceId(e.target.value)}
                aria-label="Choose resource">
                <option value="">— choose a pond or tank —</option>
                {(resources.data?.items || []).map((r) => (
                  <option key={r.id} value={r.id}>{r.resource_code} {r.name ? `· ${r.name}` : ""}</option>
                ))}
              </select>
              <Button variant="lime" disabled={!resourceId || acquire.isPending} onClick={() => acquire.mutate()}>
                {acquire.isPending ? "Acquiring…" : "Acquire weather data"}
              </Button>
            </div>
            {acquireResult && <p className="text-[13px] mt-3 rounded-lg bg-mist px-3 py-2.5">{acquireResult}</p>}
            <p className="text-[11px] text-muted mt-2">
              First acquisition calls the live Open-Meteo archive and NASA POWER APIs. Offline or
              blocked networks produce recorded errors — never fabricated values.
            </p>
          </Card>

          {resourceId && (
            <Card>
              <h2 className="font-display font-bold text-lg">Observation history</h2>
              {observations.isLoading ? <Loading /> : !observations.data?.observations.length ? (
                <EmptyState title="No observations yet" body="Run an acquisition for this resource." />
              ) : (
                <>
                  <div className="flex flex-wrap gap-2 mt-3 mb-3">
                    {Object.entries(observations.data.freshness).map(([k, f]) => (
                      <Chip key={k} tone={f.kind === "observed" ? "green" : f.kind === "modelled" ? "blue" : "neutral"}>
                        {k.replace(/_/g, " ")} · latest {fmtDate(f.latest)} · {f.source}
                      </Chip>
                    ))}
                  </div>
                  <Table head={["Date", "Variable", "Kind", "Value", "Source", "Fetched"]}>
                    {observations.data.observations.slice(0, 25).map((o) => (
                      <tr key={o.id}>
                        <Td>{fmtDate(o.obs_date)}</Td>
                        <Td>{o.variable.replace(/_/g, " ")}</Td>
                        <Td><Chip tone={o.obs_kind === "observed" ? "green" : o.obs_kind === "modelled" ? "blue" : "neutral"}>{o.obs_kind}</Chip></Td>
                        <Td className="font-semibold">{o.value === null ? "—" : `${fmtNum(o.value, 1)} ${o.unit}`}</Td>
                        <Td>{o.source_key}</Td>
                        <Td>{fmtDate(o.fetched_at)}</Td>
                      </tr>
                    ))}
                  </Table>
                  <p className="text-[11px] text-muted mt-3">
                    Showing the most recent 25 of {fmtNum(observations.data.observations.length)} observations.
                  </p>
                </>
              )}
            </Card>
          )}
        </div>

        <div className="grid gap-4">
          <Card>
            <Eyebrow>Registered sources</Eyebrow>
            <ul className="grid gap-3 mt-3">
              {(sources.data?.sources || []).map((s) => (
                <li key={s.key} className="rounded-xl border border-line p-3.5">
                  <div className="flex items-center justify-between">
                    <span className="text-[13px] font-bold">{s.name}</span>
                    <Chip tone={s.enabled ? "green" : "neutral"}>{s.enabled ? "enabled" : "disabled"}</Chip>
                  </div>
                  <p className="text-[11px] text-muted mt-1.5">
                    {s.kind} · licence: {s.license} · {s.spatial_resolution} · {s.temporal_resolution}
                    {s.requires_credentials ? " · credentials required (not configured)" : " · no credentials needed"}
                  </p>
                </li>
              ))}
            </ul>
          </Card>
          <Note>
            <strong>Honest scope.</strong> Observed variables come from weather records; climatology
            normals are modelled. Dissolved oxygen, stocking density, feed consumption, fish biomass
            and actual harvest production cannot be measured by satellite without a validated method
            — FICO never claims otherwise, and elevation remains unavailable until a DEM source is
            connected.
          </Note>
        </div>
      </div>
    </div>
  );
}
