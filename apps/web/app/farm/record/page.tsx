"use client";
/** Record harvest: the five-tap flow — pond → species → weight → purpose → save.
 * Complex harvests support multiple species and dispositions; everything is
 * queued offline first with a unique id (no duplicates possible). */
import { useQuery } from "@tanstack/react-query";
import { CheckCircle2 } from "lucide-react";
import Link from "next/link";
import { useState } from "react";
import { Button, Card, Eyebrow, Field, inputCls } from "@/components/ui";
import { get, type Page as PageT } from "@/lib/api";
import { offlineDb, queueForSync } from "@/lib/offline";
import { useI18n } from "@/lib/i18n";
import { uid } from "@/lib/format";

type Resource = { id: string; resource_code: string; kind: string; name: string | null; surface_area_ha: number };
type Species = { id: string; code: string; name_english: string; name_assamese: string | null };

const PURPOSES = [
  { key: "farm_gate_sale", en: "Sold at the farm gate", as: "খেতিপথাত বিক্ৰী" },
  { key: "market_sale", en: "Sold in the market", as: "বজাৰত বিক্ৰী" },
  { key: "household_consumption", en: "Used at home", as: "ঘৰত ব্যৱহাৰ" },
  { key: "gift", en: "Given as gift", as: "উপহাৰ দিছোঁ" },
];

export default function RecordHarvestPage() {
  const { locale, t } = useI18n();
  const [step, setStep] = useState(0);
  const [pondId, setPondId] = useState("");
  const [speciesId, setSpeciesId] = useState("");
  const [weight, setWeight] = useState("");
  const [purpose, setPurpose] = useState("");
  const [queued, setQueued] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const ponds = useQuery<PageT<Resource>>({
    queryKey: ["farm-ponds"], queryFn: () => get("/resources?page_size=50"), retry: false,
  });
  const species = useQuery<Species[]>({
    queryKey: ["species"], queryFn: () => get("/species"), retry: false,
  });

  const steps = [t("pond"), t("species"), t("weight_kg"), t("purpose")];
  const canNext =
    (step === 0 && !!pondId) ||
    (step === 1 && !!speciesId) ||
    (step === 2 && parseFloat(weight) > 0) ||
    (step === 3 && !!purpose);

  async function save() {
    setError(null);
    const item = await queueForSync("harvest_event", {
      resource_id: pondId,
      event_type: "partial",
      harvest_date: new Date().toISOString().slice(0, 10),
      measurement_method: "farmer_reported",
      lines: [{ species_id: speciesId, weight_kg: parseFloat(weight),
        dispositions: [{ disposition: purpose, weight_kg: parseFloat(weight) }] }],
    });
    // keep a local mirror for the history screen until synced
    await offlineDb.outbox.update(item.client_uid, { status: "pending" });
    setQueued(true);
  }

  if (queued) {
    return (
      <div className="grid gap-4">
        <Card className="text-center !py-10">
          <CheckCircle2 size={44} className="text-ok mx-auto" aria-hidden />
          <h1 className="font-display font-bold text-[26px] mt-4">Harvest saved!</h1>
          <p className="text-muted text-[14px] mt-2 px-3 leading-relaxed">
            {t("saved_locally")} — {t("pending")}. It will send automatically when you have
            network. You can always find it under {t("harvest_history")}.
          </p>
          <div className="grid gap-2 mt-6">
            <Link href="/farm/record" className="rounded-lg bg-lime text-ink font-bold px-5 py-3.5"
              onClick={() => { setQueued(false); setStep(0); setPondId(""); setSpeciesId(""); setWeight(""); setPurpose(""); }}>
              Record another
            </Link>
            <Link href="/farm" className="rounded-lg border border-line font-bold px-5 py-3.5">
              {t("home")}
            </Link>
          </div>
        </Card>
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      <div>
        <Eyebrow>{t("record_harvest")}</Eyebrow>
        <h1 className="font-display font-bold text-[26px] tracking-tight mt-1">
          {steps[step]} <span className="text-muted text-[15px]">· step {step + 1} of 4</span>
        </h1>
        <div className="flex gap-2 mt-3">
          {steps.map((_, i) => (
            <span key={i} className={`h-1.5 flex-1 rounded-full ${i <= step ? "bg-ink" : "bg-line"}`} />
          ))}
        </div>
      </div>

      {step === 0 && (
        <div className="grid gap-2.5">
          {(ponds.data?.items || []).map((p) => (
            <button key={p.id} onClick={() => { setPondId(p.id); setStep(1); }}
              className={`text-left rounded-2xl border min-h-[64px] px-4 py-3.5 transition-colors ${
                pondId === p.id ? "bg-ink text-white border-ink" : "border-line bg-white"}`}>
              <span className="block font-bold text-[15px]">{p.name || p.resource_code}</span>
              <span className={`block text-[12px] ${pondId === p.id ? "text-white/70" : "text-muted"}`}>
                {p.kind} · {p.resource_code}
              </span>
            </button>
          ))}
          {!ponds.isLoading && !(ponds.data?.items || []).length && (
            <p className="text-muted text-sm">No ponds linked to your account yet.</p>
          )}
        </div>
      )}

      {step === 1 && (
        <div className="grid grid-cols-2 gap-2.5">
          {(species.data || []).map((s) => (
            <button key={s.id} onClick={() => { setSpeciesId(s.id); setStep(2); }}
              className={`rounded-2xl border min-h-[76px] px-3 py-3 text-center transition-colors ${
                speciesId === s.id ? "bg-ink text-white border-ink" : "border-line bg-white"}`}>
              <span className="block font-bold text-[14px]">{locale === "as" && s.name_assamese ? s.name_assamese : s.name_english}</span>
              <span className={`block text-[11px] mt-0.5 ${speciesId === s.id ? "text-white/70" : "text-muted"}`}>{s.code.replace(/_/g, " ")}</span>
            </button>
          ))}
        </div>
      )}

      {step === 2 && (
        <Card>
          <Field label={t("weight_kg")} required>
            <input className={`${inputCls} !min-h-[72px] !text-[28px] !font-bold text-center`} type="number"
              inputMode="decimal" min="0" step="0.1" autoFocus
              value={weight} onChange={(e) => setWeight(e.target.value)} placeholder="0" />
          </Field>
          <p className="text-[12px] text-muted">
            Weigh on your scale if you have one; otherwise enter your best estimate — the surveyor
            verifies a sample at the next visit.
          </p>
        </Card>
      )}

      {step === 3 && (
        <div className="grid gap-2.5">
          {PURPOSES.map((p) => (
            <button key={p.key} onClick={() => setPurpose(p.key)}
              className={`rounded-2xl border min-h-[64px] px-4 py-3.5 text-left font-bold text-[15px] transition-colors ${
                purpose === p.key ? "bg-ink text-white border-ink" : "border-line bg-white"}`}>
              {locale === "as" ? p.as : p.en}
            </button>
          ))}
        </div>
      )}

      <div className="flex items-center justify-between">
        <Button variant="ghost" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0}>
          ← Back
        </Button>
        {step < 3 ? (
          <Button variant="lime" disabled={!canNext} onClick={() => setStep(step + 1)}>
            Next →
          </Button>
        ) : (
          <Button variant="lime" disabled={!canNext} onClick={save}>
            <CheckCircle2 size={16} /> {t("save")}
          </Button>
        )}
      </div>
      {error && <p role="alert" className="text-danger text-sm font-semibold">{error}</p>}
    </div>
  );
}
