"use client";
/** Farmer's ponds with simple profiles. */
import { useQuery } from "@tanstack/react-query";
import { Card, Chip, EmptyState, Eyebrow, Loading } from "@/components/ui";
import { get, type Page as PageT } from "@/lib/api";
import { fmtHa, fmtNum } from "@/lib/format";

type Resource = { id: string; resource_code: string; kind: string; name: string | null; surface_area_ha: number; avg_depth_m: number | null; status: string; water_source: string | null };

export default function FarmPondsPage() {
  const ponds = useQuery<PageT<Resource>>({
    queryKey: ["farm-ponds"],
    queryFn: () => get("/resources?page_size=50"),
    retry: false,
  });

  return (
    <div className="grid gap-3">
      <Eyebrow>My ponds</Eyebrow>
      {ponds.isLoading ? <Loading /> : !ponds.data?.items.length ? (
        <EmptyState title="No ponds linked"
          body="When the district office registers your farm in FICO, your ponds appear here with their details." />
      ) : (
        ponds.data.items.map((p) => (
          <Card key={p.id} className="!p-4">
            <div className="flex items-center justify-between">
              <span className="text-[15px] font-bold">{p.name || p.resource_code}</span>
              <Chip tone={p.status === "verified" ? "green" : "blue"}>{p.status}</Chip>
            </div>
            <dl className="grid grid-cols-2 gap-2 text-[12px] mt-3">
              <div><dt className="text-muted">Type</dt><dd className="font-semibold capitalize">{p.kind}</dd></div>
              <div><dt className="text-muted">Area</dt><dd className="font-semibold tabular-nums">{fmtHa(p.surface_area_ha)}</dd></div>
              <div><dt className="text-muted">Depth</dt><dd className="font-semibold tabular-nums">{p.avg_depth_m ? `${fmtNum(p.avg_depth_m, 1)} m` : "—"}</dd></div>
              <div><dt className="text-muted">Water</dt><dd className="font-semibold capitalize">{p.water_source?.replace(/_/g, " ") || "—"}</dd></div>
            </dl>
          </Card>
        ))
      )}
    </div>
  );
}
