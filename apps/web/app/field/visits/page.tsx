"use client";
/** Field visits list: server list with offline-bundle fallback. */
import { useQuery } from "@tanstack/react-query";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Card, EmptyState, Eyebrow, Loading, StatusChip } from "@/components/ui";
import { get } from "@/lib/api";
import { offlineDb } from "@/lib/offline";
import { fmtDate } from "@/lib/format";

type ServerRow = { id: string; status: string; scheduled_for: string | null; resource_code: string; resource_name: string | null };
type Visit = { id: string; status: string; scheduled_for: string | null; resource: { resource_code: string; kind: string; name: string | null } | null };

export default function FieldVisitsPage() {
  const server = useQuery<Visit[]>({
    queryKey: ["field-visits"],
    queryFn: async () => {
      const page = await get<{ items: ServerRow[]; total: number }>(
        "/surveys/assignments?mine_only=true&page_size=100");
      return page.items.map((a) => ({
        id: a.id, status: a.status, scheduled_for: a.scheduled_for,
        resource: { resource_code: a.resource_code, kind: "pond", name: a.resource_name },
      }));
    },
    retry: false,
  });
  const [local, setLocal] = useState<Visit[]>([]);

  useEffect(() => {
    offlineDb.bundleVisits.toArray().then(setLocal);
  }, []);

  const rows: Visit[] = server.data?.length ? server.data : local;
  const offlineMode = !server.data?.length;

  return (
    <div className="grid gap-3">
      <Eyebrow>{offlineMode ? "Offline bundle" : "Assigned visits"}</Eyebrow>
      {server.isLoading ? <Loading /> : !rows.length ? (
        <EmptyState title="No visits" body="Nothing assigned yet. Refresh the bundle from the home screen when new assignments arrive." />
      ) : (
        rows.map((v) => (
          <Link key={v.id} href={`/field/visit/${v.id}`}
            className="block rounded-2xl border border-line bg-white px-4 py-4 hover:bg-mist transition-colors">
            <div className="flex items-center justify-between gap-2">
              <span className="text-[14px] font-bold">{v.resource?.resource_code || "visit"}</span>
              <StatusChip status={v.status} />
            </div>
            <p className="text-[12px] text-muted mt-1">
              {v.resource?.kind || "pond"} · {fmtDate(v.scheduled_for)} · {v.resource?.name || ""}
            </p>
          </Link>
        ))
      )}
      <Card className="!p-4">
        <p className="text-[12px] text-muted">
          {offlineMode
            ? "Showing the offline bundle stored on this phone. Records you submit are queued safely and synced later."
            : "Tap a visit to open the survey form. Drafts autosave on this phone while you work."}
        </p>
      </Card>
    </div>
  );
}
