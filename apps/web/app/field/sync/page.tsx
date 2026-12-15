"use client";
/** Field sync screen: outbox queue with per-record status + manual sync. */
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2, CloudUpload, RefreshCw, TriangleAlert } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { Button, Card, Chip, EmptyState, Eyebrow, StatusChip } from "@/components/ui";
import { offlineDb, statusLabel, syncOutbox, type OutboxItem } from "@/lib/offline";
import { fmtDate } from "@/lib/format";

export default function FieldSyncPage() {
  const [items, setItems] = useState<OutboxItem[]>([]);
  const [syncing, setSyncing] = useState(false);
  const [msg, setMsg] = useState<string | null>(null);
  const [online, setOnline] = useState(true);

  const refresh = useCallback(async () => {
    const rows = await offlineDb.outbox.orderBy("created_at").reverse().limit(50).toArray();
    setItems(rows);
    const pending = await offlineDb.outbox.where("status").anyOf(["pending", "conflict", "uploading"]).count();
    if (pending === 0) {
      try { await fetch(process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1/health"); setOnline(true); } catch { setOnline(false); }
    }
  }, []);

  useEffect(() => {
    refresh();
    const t = setInterval(refresh, 4000);
    return () => clearInterval(t);
  }, [refresh]);

  async function runSync() {
    setSyncing(true);
    setMsg(null);
    try {
      const r = await syncOutbox();
      setMsg(r.failed ? `Sent ${r.sent}, needs attention ${r.failed}.` : `All clear — ${r.sent} record(s) sent.`);
    } catch (e) {
      setMsg(`Sync problem: ${(e as Error).message}`);
    } finally {
      setSyncing(false);
      refresh();
    }
  }

  const pending = items.filter((i) => ["pending", "uploading", "conflict"].includes(i.status)).length;
  const synced = items.filter((i) => i.status === "synced").length;

  return (
    <div className="grid gap-4">
      <Card dark className="!p-5">
        <Eyebrow className="text-lime">Synchronisation</Eyebrow>
        <div className="grid grid-cols-3 gap-3 mt-2 text-center">
          <div>
            <p className="font-display font-bold text-[30px] tabular-nums">{pending}</p>
            <p className="text-[11px] text-white/60">waiting</p>
          </div>
          <div>
            <p className="font-display font-bold text-[30px] tabular-nums">{synced}</p>
            <p className="text-[11px] text-white/60">synced</p>
          </div>
          <div>
            <p className="font-display font-bold text-[30px] tabular-nums">{items.length}</p>
            <p className="text-[11px] text-white/60">total records</p>
          </div>
        </div>
        <Button variant="lime" className="w-full mt-4" onClick={runSync} disabled={syncing}>
          <CloudUpload size={16} /> {syncing ? "Sending…" : "Send pending records now"}
        </Button>
        {!online && <p className="text-[12px] text-lime mt-3 text-center">Offline — records stay safe on the phone.</p>}
        {msg && <p className="text-[12px] text-lime mt-3 text-center">{msg}</p>}
      </Card>

      {!items.length ? (
        <EmptyState title="Nothing queued"
          body="Survey responses you submit are stored here first, then sent to the server exactly once — no duplicates, no lost work." />
      ) : (
        <div className="grid gap-2">
          {items.map((i) => (
            <Card key={i.client_uid} className="!p-4">
              <div className="flex items-center justify-between gap-2">
                <span className="text-[13px] font-bold capitalize">{i.entity_type.replace(/_/g, " ")}</span>
                <StatusChip status={i.status === "uploading" ? "uploading" : i.status === "synced" ? "synced" : i.status === "conflict" ? "conflict" : i.status === "rejected" ? "rejected" : "pending_upload"} />
              </div>
              <p className="text-[11px] text-muted mt-1">Saved {fmtDate(i.created_at)} · id {i.client_uid.slice(0, 10)}…</p>
              {i.last_error && <p className="text-[11px] text-danger mt-1 flex gap-1.5"><TriangleAlert size={12} className="shrink-0 mt-0.5" />{i.last_error}</p>}
              {i.status === "synced" && (
                <p className="text-[11px] text-ok mt-1 flex gap-1.5"><CheckCircle2 size={12} className="shrink-0 mt-0.5" />Delivered{typeof i.synced_at === "string" ? ` ${fmtDate(i.synced_at)}` : ""}</p>
              )}
              {i.status === "conflict" && (
                <p className="text-[11px] text-warn mt-2">The server holds a different version. A supervisor can help you keep the correct one.</p>
              )}
            </Card>
          ))}
        </div>
      )}

      <Card className="!p-4">
        <p className="text-[12px] text-muted leading-relaxed">
          <RefreshCw size={12} className="inline mr-1" aria-hidden />
          Automatic retries use increasing waiting times (4s → 8s → 16s …). Nothing is ever sent
          twice: every record carries a unique id the server recognises.
        </p>
      </Card>
      <p className="text-[11px] text-muted px-1 flex gap-1.5 items-center"><Chip tone="lime">demo</Chip> statuses shown for the current account.</p>
    </div>
  );
}
