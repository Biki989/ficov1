"use client";
/** FICO Field home: today's visits, daily progress, offline status. */
import { useMutation, useQuery } from "@tanstack/react-query";
import { ArrowRight, CloudDownload, MapPin, NotebookPen } from "lucide-react";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Button, Card, Chip, EmptyState, Eyebrow, Loading, StatusChip } from "@/components/ui";
import { get } from "@/lib/api";
import { downloadBundle, offlineDb } from "@/lib/offline";
import { useI18n } from "@/lib/i18n";
import { fmtDate } from "@/lib/format";

type AssignmentRow = { id: string; status: string; scheduled_for: string | null; resource_code: string; resource_name: string | null };
type BundleVisit = { id: string; status: string; scheduled_for: string | null; resource: { resource_code: string; kind: string; name: string | null } | null };
type VisitRow = BundleVisit;
type OutboxCount = number;

export default function FieldHome() {
  const { t } = useI18n();
  const [visitCount, setVisitCount] = useState<number | null>(null);
  const [pending, setPending] = useState<OutboxCount>(0);
  const [bundleMsg, setBundleMsg] = useState<string | null>(null);

  const visits = useQuery<VisitRow[]>({
    queryKey: ["field-visits"],
    queryFn: async () => {
      const page = await get<{ items: AssignmentRow[]; total: number }>(
        "/surveys/assignments?mine_only=true&page_size=50");
      return page.items.map((a) => ({
        id: a.id, status: a.status, scheduled_for: a.scheduled_for,
        resource: { resource_code: a.resource_code, kind: "pond", name: a.resource_name },
      }));
    },
    retry: false,
  });

  useEffect(() => {
    offlineDb.bundleVisits.count().then(setVisitCount);
    offlineDb.outbox.where("status").anyOf(["pending", "conflict", "uploading"]).count().then(setPending);
  }, [visits.data]);

  const refreshBundle = useMutation({
    mutationFn: () => downloadBundle(),
    onSuccess: (n) => {
      setBundleMsg(`${n} visit(s) available offline.`);
      setVisitCount(n);
    },
    onError: (e) => setBundleMsg(`Bundle download failed: ${(e as Error).message}. You can still work from the offline bundle.`),
  });

  const today = (visits.data || []).filter((v) => v.status === "assigned" || v.status === "in_progress");

  return (
    <div className="grid gap-4">
      <div>
        <Eyebrow>{t("today")}</Eyebrow>
        <h1 className="font-display font-extrabold text-[34px] tracking-tight mt-1 leading-none">
          {today.length || (visitCount ?? 0)} <span className="text-[16px] font-semibold text-muted">visit{(today.length || visitCount) === 1 ? "" : "s"} on your list</span>
        </h1>
      </div>

      <Card dark className="!p-4">
        <div className="flex items-center justify-between">
          <div>
            <p className="text-white/60 text-[11px] font-bold uppercase tracking-wider">{t("sync")}</p>
            <p className="font-display font-bold text-[26px] mt-0.5 tabular-nums">{pending}</p>
            <p className="text-white/60 text-[11px]">records waiting to send</p>
          </div>
          <Link href="/field/sync" className="rounded-lg bg-lime text-ink font-bold text-[13px] px-3.5 py-2.5">
            Open sync
          </Link>
        </div>
      </Card>

      <Card className="!p-4">
        <div className="flex items-center gap-3">
          <CloudDownload size={18} className="text-ok" aria-hidden />
          <div className="flex-1">
            <p className="text-[13px] font-bold">Offline bundle</p>
            <p className="text-[12px] text-muted">{visitCount ?? "…"} visit(s) stored on this phone</p>
          </div>
          <Button variant="outline" onClick={() => refreshBundle.mutate()} disabled={refreshBundle.isPending}>
            {refreshBundle.isPending ? "Syncing…" : "Refresh"}
          </Button>
        </div>
        {bundleMsg && <p className="text-[12px] text-muted mt-2">{bundleMsg}</p>}
      </Card>

      <div className="grid gap-2.5">
        <Eyebrow>{t("visits")}</Eyebrow>
        {visits.isLoading ? <Loading /> : !today.length ? (
          <EmptyState title="No open visits"
            body={visits.error ? "Showing offline bundle (server unreachable)." : "You're all caught up. New assignments appear here."} />
        ) : (
          today.slice(0, 8).map((v) => (
            <Link key={v.id} href={`/field/visit/${v.id}`}
              className="flex items-center gap-3 rounded-2xl border border-line px-4 py-4 bg-white hover:bg-mist transition-colors">
              <span className="w-10 h-10 rounded-full bg-mist grid place-items-center shrink-0">
                <MapPin size={17} className="text-ok" aria-hidden />
              </span>
              <span className="flex-1 min-w-0">
                <span className="block text-[14px] font-bold truncate">{v.resource?.resource_code || "visit"}</span>
                <span className="block text-[12px] text-muted">
                  {v.resource?.name || v.resource?.kind || "pond"} · {fmtDate(v.scheduled_for)}
                </span>
              </span>
              <StatusChip status={v.status} />
            </Link>
          ))
        )}
      </div>

      <Link href="/field/visits" className="flex items-center justify-between rounded-2xl bg-ink text-white px-5 py-4">
        <span className="flex items-center gap-2 font-bold text-[14px]"><NotebookPen size={16} /> All visits & history</span>
        <ArrowRight size={16} />
      </Link>

      <p className="text-[11px] text-muted flex items-center gap-1.5 px-1">
        <Chip tone="lime">demo</Chip> Synthetic demonstration assignments only.
      </p>
    </div>
  );
}
