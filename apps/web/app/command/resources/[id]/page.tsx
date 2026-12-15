"use client";
/** Resource profile: full attributes, version history, survey history. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { useParams } from "next/navigation";
import Link from "next/link";
import { useState } from "react";
import {
  Button, Card, Chip, ErrorState, Loading, Note, PageHead, StatusChip, Table, Td,
} from "@/components/ui";
import { get, post } from "@/lib/api";
import { fmtDate, fmtHa, fmtNum } from "@/lib/format";

type ResourceProfile = {
  id: string; resource_code: string; kind: string; name: string | null;
  status: string; latitude: number; longitude: number; surface_area_ha: number;
  avg_depth_m: number | null; water_source: string | null; ownership: string | null;
  intensity: string | null; species_json: string[]; stocking_density_per_ha: number | null;
  feed_practice: string | null; is_synthetic: boolean;
  versions: { version_no: number; action: string; change_note: string | null; created_at: string; snapshot: Record<string, unknown> }[];
  survey_history: { id: string; status: string; scheduled_for: string | null; visited_on: string | null }[];
};

export default function ResourceProfilePage() {
  const params = useParams<{ id: string }>();
  const id = params.id;
  const { data, isLoading, error, refetch } = useQuery<ResourceProfile>({
    queryKey: ["resource", id],
    queryFn: () => get(`/resources/${id}`),
  });
  const verify = useMutation({
    mutationFn: () => post(`/resources/${id}/verify`, {}),
    onSuccess: () => refetch(),
  });
  const [showVersions, setShowVersions] = useState(false);

  if (isLoading) return <Loading />;
  if (error) return <ErrorState message={(error as Error).message} retry={refetch} />;
  const r = data!;

  return (
    <div>
      <PageHead title={r.name || r.resource_code}
        sub={`${r.resource_code} · ${r.kind} · synthetic demonstration record`}
        actions={
          <>
            {r.status !== "verified" && (
              <Button variant="lime" onClick={() => verify.mutate()} disabled={verify.isPending}>
                {verify.isPending ? "Marking…" : "Mark verified"}
              </Button>
            )}
            {r.status === "verified" && <StatusChip status="verified" />}
          </>
        } />

      <div className="grid lg:grid-cols-3 gap-4">
        <Card className="lg:col-span-2">
          <h2 className="font-display font-bold text-lg mb-3">Profile</h2>
          <dl className="grid sm:grid-cols-2 gap-x-6 gap-y-3 text-[13px]">
            {[
              ["Surface area", fmtHa(r.surface_area_ha)],
              ["Average depth", r.avg_depth_m ? `${fmtNum(r.avg_depth_m, 1)} m` : "—"],
              ["Water source", r.water_source || "—"],
              ["Ownership", r.ownership?.replace(/_/g, " ") || "—"],
              ["Farming intensity", r.intensity?.replace(/_/g, " ") || "—"],
              ["Stocking density", r.stocking_density_per_ha ? `${fmtNum(r.stocking_density_per_ha)} /ha` : "—"],
              ["Feed practice", r.feed_practice || "—"],
              ["Coordinates", `${r.latitude.toFixed(4)}, ${r.longitude.toFixed(4)}`],
            ].map(([k, v]) => (
              <div key={k as string} className="flex justify-between border-b border-[#EEF2EF] pb-2">
                <dt className="text-muted">{k}</dt>
                <dd className="font-semibold tabular-nums">{v}</dd>
              </div>
            ))}
          </dl>
          <div className="mt-4">
            <p className="text-[13px] font-semibold mb-2">Species present</p>
            <div className="flex flex-wrap gap-1.5">
              {r.species_json.length ? r.species_json.map((s, i) => <Chip key={i} tone="green">species {s.slice(0, 6)}…</Chip>)
                : <span className="text-muted text-sm">Not recorded — captured in the baseline survey.</span>}
            </div>
          </div>
        </Card>

        <div className="grid gap-4">
          <Card>
            <h2 className="font-display font-bold text-lg">Survey history</h2>
            {r.survey_history.length === 0 ? (
              <p className="text-muted text-sm mt-2">No visits assigned yet — this resource has not entered a sampling design.</p>
            ) : (
              <ul className="grid gap-2 mt-3">
                {r.survey_history.slice(0, 6).map((s) => (
                  <li key={s.id} className="flex items-center justify-between text-[13px]">
                    <span className="text-muted">{fmtDate(s.scheduled_for || s.visited_on)}</span>
                    <StatusChip status={s.status} />
                  </li>
                ))}
              </ul>
            )}
          </Card>
          {r.is_synthetic && (
            <Note>Synthetic demonstration record — generated seed data, not a real registered pond.</Note>
          )}
        </div>
      </div>

      <Card className="mt-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display font-bold text-lg">Version history</h2>
          <Button variant="outline" onClick={() => setShowVersions(!showVersions)}>
            {showVersions ? "Hide snapshots" : `Show all (${r.versions.length})`}
          </Button>
        </div>
        <Table head={["v", "Action", "Note", "When"]}>
          {(showVersions ? r.versions : r.versions.slice(0, 3)).map((v) => (
            <tr key={v.version_no}>
              <Td className="font-bold">v{v.version_no}</Td>
              <Td><Chip tone={v.action === "create" ? "blue" : v.action === "archive" ? "danger" : "neutral"}>{v.action}</Chip></Td>
              <Td className="max-w-[420px] whitespace-normal">{v.change_note}</Td>
              <Td>{fmtDate(v.created_at)}</Td>
            </tr>
          ))}
        </Table>
      </Card>

      <p className="text-[13px] mt-4">
        <Link href="/command/resources" className="font-bold underline underline-offset-4">← Back to registry</Link>
      </p>
    </div>
  );
}
