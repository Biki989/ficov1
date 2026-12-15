"use client";
/** FICO Farm home: farmer's ponds, quick harvest action, personal summary. */
import { useQuery } from "@tanstack/react-query";
import { BookOpen, CloudRain, MapPin, NotebookPen, Plus, Users } from "lucide-react";
import Link from "next/link";
import { Card, Chip, EmptyState, Eyebrow, Loading } from "@/components/ui";
import { get, type Page as PageT } from "@/lib/api";
import { fmtHa, fmtKg } from "@/lib/format";

type Resource = { id: string; resource_code: string; kind: string; name: string | null; surface_area_ha: number; status: string };
type Harvest = { id: string; harvest_date: string; total_weight_kg: number };

export default function FarmHome() {
  const ponds = useQuery<PageT<Resource>>({
    queryKey: ["farm-ponds"],
    queryFn: () => get("/resources?page_size=50"),
    retry: false,
  });
  const harvests = useQuery<PageT<Harvest>>({
    queryKey: ["farm-harvests"],
    queryFn: () => get("/harvest?page_size=100"),
    retry: false,
  });

  const totalKg = (harvests.data?.items || []).reduce((s, h) => s + h.total_weight_kg, 0);
  const thisYear = (harvests.data?.items || []).filter((h) => h.harvest_date.startsWith("2026")).length;

  return (
    <div className="grid gap-4">
      <div>
        <Eyebrow>FICO Farm</Eyebrow>
        <h1 className="font-display font-extrabold text-[30px] tracking-tight mt-1 leading-tight">
          Record what you harvest — that&rsquo;s all we ask.
        </h1>
        <p className="text-muted text-[13px] mt-2">
          Three taps per harvest, works offline, in English or Assamese. Only farmers in the
          scientific sample are invited — participation is voluntary.
        </p>
      </div>

      {/* primary action */}
      <Link href="/farm/record"
        className="flex items-center justify-between rounded-2xl bg-lime text-ink px-5 py-5 font-bold shadow-sm active:brightness-95 transition">
        <span className="flex items-center gap-2.5 text-[16px]">
          <NotebookPen size={20} /> Record harvest
        </span>
        <Plus size={22} />
      </Link>

      <div className="grid grid-cols-2 gap-3">
        <Card className="!p-4">
          <p className="text-[11px] text-muted font-semibold uppercase">My total recorded</p>
          <p className="font-display font-bold text-[26px] tabular-nums mt-1">{fmtKg(totalKg)}</p>
        </Card>
        <Card className="!p-4">
          <p className="text-[11px] text-muted font-semibold uppercase">This year</p>
          <p className="font-display font-bold text-[26px] tabular-nums mt-1">{thisYear}</p>
          <p className="text-[11px] text-muted">harvest events</p>
        </Card>
      </div>

      <div className="grid gap-2.5">
        <Eyebrow>My ponds</Eyebrow>
        {ponds.isLoading ? <Loading /> : !ponds.data?.items.length ? (
          <EmptyState title="No ponds linked"
            body="Your ponds appear here once the district office links your farm to the registry." />
        ) : (
          ponds.data.items.slice(0, 4).map((p) => (
            <Card key={p.id} className="!p-4 flex items-center gap-3">
              <span className="w-10 h-10 rounded-full bg-mist grid place-items-center shrink-0">
                <MapPin size={16} className="text-ok" aria-hidden />
              </span>
              <div className="flex-1 min-w-0">
                <p className="text-[14px] font-bold truncate">{p.name || p.resource_code}</p>
                <p className="text-[12px] text-muted capitalize">{p.kind} · {fmtHa(p.surface_area_ha)}</p>
              </div>
              <Chip tone={p.status === "verified" ? "green" : "blue"}>{p.status}</Chip>
            </Card>
          ))
        )}
      </div>

      <div className="grid grid-cols-3 gap-3">
        <Link href="/farm/history" className="rounded-2xl border border-line bg-white px-2 py-4 text-center">
          <BookOpen size={18} className="mx-auto text-ink" aria-hidden />
          <p className="text-[12px] font-bold mt-1.5">History</p>
        </Link>
        <Link href="/farm/ponds" className="rounded-2xl border border-line bg-white px-2 py-4 text-center">
          <MapPin size={18} className="mx-auto text-ink" aria-hidden />
          <p className="text-[12px] font-bold mt-1.5">My ponds</p>
        </Link>
        <Link href="/farm/profile" className="rounded-2xl border border-line bg-white px-2 py-4 text-center">
          <Users size={18} className="mx-auto text-ink" aria-hidden />
          <p className="text-[12px] font-bold mt-1.5">Help</p>
        </Link>
      </div>

      <Card className="!p-4 flex items-center gap-3">
        <CloudRain size={18} className="text-cobalt shrink-0" aria-hidden />
        <p className="text-[12px] text-muted">
          Local weather for your ponds is collected by the programme for scientific analysis — you
          can ask your surveyor about it at the next visit.
        </p>
      </Card>
    </div>
  );
}
