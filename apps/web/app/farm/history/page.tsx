"use client";
/** Farmer harvest history: server records + pending local records. */
import { useQuery } from "@tanstack/react-query";
import { useEffect, useState } from "react";
import { Card, Chip, EmptyState, Eyebrow, Loading } from "@/components/ui";
import { get, type Page as PageT } from "@/lib/api";
import { offlineDb, type OutboxItem } from "@/lib/offline";
import { fmtDate, fmtKg } from "@/lib/format";

type Harvest = { id: string; harvest_date: string; total_weight_kg: number; status: string; lines: { species_name: string | null; weight_kg: number }[] };

export default function FarmHistoryPage() {
  const harvests = useQuery<PageT<Harvest>>({
    queryKey: ["farm-harvests"],
    queryFn: () => get("/harvest?page_size=50"),
    retry: false,
  });
  const [pending, setPending] = useState<OutboxItem[]>([]);

  useEffect(() => {
    offlineDb.outbox.where("entity_type").equals("harvest_event").toArray().then(setPending);
  }, [harvests.data]);

  return (
    <div className="grid gap-3">
      <Eyebrow>Harvest history</Eyebrow>

      {pending.length > 0 && (
        <>
          <p className="text-[12px] font-bold text-warn flex items-center gap-2">
            <Chip tone="warn">saved on this phone</Chip> {pending.length} record(s) waiting to send
          </p>
          {pending.map((p) => (
            <Card key={p.client_uid} className="!p-4 opacity-90">
              <div className="flex justify-between">
                <span className="text-[13px] font-bold">Harvest · {fmtKg((p.payload as { lines?: { weight_kg: number }[] })?.lines?.[0]?.weight_kg || 0, 1)}</span>
                <Chip tone={p.status === "conflict" ? "danger" : "warn"}>{p.status.replace(/_/g, " ")}</Chip>
              </div>
              <p className="text-[11px] text-muted mt-1">Recorded {fmtDate(p.created_at)} · sends automatically</p>
            </Card>
          ))}
        </>
      )}

      {harvests.isLoading ? <Loading /> : !harvests.data?.items.length && !pending.length ? (
        <EmptyState title="No harvests recorded yet"
          body="Your records appear here after they are saved and sent. Recording takes about thirty seconds." />
      ) : (
        (harvests.data?.items || []).map((h) => (
          <Card key={h.id} className="!p-4">
            <div className="flex items-center justify-between">
              <span className="text-[14px] font-bold">{fmtKg(h.total_weight_kg, 1)}</span>
              <Chip tone={h.status === "approved" ? "green" : h.status === "rejected" ? "danger" : "blue"}>{h.status}</Chip>
            </div>
            <p className="text-[12px] text-muted mt-1">
              {fmtDate(h.harvest_date)} · {h.lines.map((l) => l.species_name).filter(Boolean).join(", ") || "mixed species"}
            </p>
            {h.status === "rejected" && (
              <p className="text-[11px] text-danger mt-2">
                A verifier had a question about this record — your surveyor will help you correct it.
              </p>
            )}
          </Card>
        ))
      )}

      <Card className="!p-4">
        <p className="text-[12px] text-muted leading-relaxed">
          Mistakes happen. Ask your surveyor — or open a correction from any record at your next
          visit — and a verifier will compare the original with the evidence before anything
          changes. Nothing is ever edited silently.
        </p>
      </Card>
    </div>
  );
}
