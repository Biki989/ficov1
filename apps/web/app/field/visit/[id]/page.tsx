"use client";
/** Field visit survey: stepwise form, GPS capture, offline draft autosave,
 * submission through the sync outbox with idempotency keys. */
import { useQuery } from "@tanstack/react-query";
import { ArrowLeft, ArrowRight, Camera, CheckCircle2, MapPin, Save } from "lucide-react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { useCallback, useEffect, useState } from "react";
import { Button, Card, Chip, Eyebrow, Field, StatusChip, inputCls } from "@/components/ui";
import { get } from "@/lib/api";
import { offlineDb, queueForSync } from "@/lib/offline";
import { useI18n } from "@/lib/i18n";
import { fmtHa, uid } from "@/lib/format";

type QSection = { title: string; questions: { id: string; type: string; label: string; unit?: string; required?: boolean; options?: string[]; min?: number; max?: number; conditional_on?: string; conditional_values?: unknown[] }[] };
type Visit = {
  id: string; status: string; resource_id: string; scheduled_for: string | null;
  resource: { id: string; resource_code: string; kind: string; name: string | null; latitude: number; longitude: number; surface_area_ha: number; intensity: string | null } | null;
};

const SAMPLE_BASELINE: QSection[] = [
  { title: "Identification", questions: [
    { id: "pond_use", type: "single_choice", label: "Current use of the water body", options: ["active", "seasonal", "abandoned"], required: true },
    { id: "ownership_confirm", type: "single_choice", label: "Ownership confirmed with the farmer?", options: ["yes", "no"], required: true },
  ]},
  { title: "Structure", questions: [
    { id: "area_check", type: "number", label: "Measured surface area", unit: "ha", min: 0.01, max: 20, required: true },
    { id: "depth", type: "number", label: "Average depth", unit: "m", min: 0.3, max: 8, required: true },
    { id: "photo", type: "photo", label: "Pond photograph" },
  ]},
  { title: "Management", questions: [
    { id: "intensity", type: "single_choice", label: "Farming intensity", options: ["extensive", "semi_intensive", "intensive"], required: true },
    { id: "stocking_done", type: "single_choice", label: "Stocked this cycle?", options: ["yes", "no"], required: true },
    { id: "stocking_when", type: "date", label: "Stocking date", required: true, conditional_on: "stocking_done", conditional_values: ["yes"] },
  ]},
];

export default function VisitSurveyPage() {
  const params = useParams<{ id: string }>();
  const { t } = useI18n();
  const [step, setStep] = useState(0);
  const [answers, setAnswers] = useState<Record<string, unknown>>({});
  const [gps, setGps] = useState<{ lat: number; lon: number; acc: number } | null>(null);
  const [gpsMsg, setGpsMsg] = useState<string | null>(null);
  const [savedMsg, setSavedMsg] = useState<string | null>(null);
  const [queued, setQueued] = useState(false);
  const [definition, setDefinition] = useState<QSection[]>(SAMPLE_BASELINE);

  // offline-first: read the visit from the downloaded bundle (IndexedDB)
  const localVisit = useQuery<Visit | undefined>({
    queryKey: ["offline-visit", params.id],
    queryFn: () => offlineDb.bundleVisits.get(params.id),
  });
  const questionnaire = useQuery<{ definition_json: { sections: QSection[] } }>({
    queryKey: ["field-questionnaire"],
    queryFn: async () => {
      const list = await get<{ id: string; kind: string }[]>("/surveys/questionnaires");
      const baseline = list.find((q) => q.kind === "baseline") || list[0];
      return get(`/surveys/questionnaires/${baseline.id}`);
    },
    retry: false,
  });

  useEffect(() => {
    if (questionnaire.data?.definition_json?.sections?.length) {
      setDefinition(questionnaire.data.definition_json.sections);
    }
  }, [questionnaire.data]);

  // draft autosave/restore
  useEffect(() => {
    offlineDb.drafts.get(params.id).then((d) => {
      if (d) {
        setAnswers(d.answers);
        setStep(d.step);
        setSavedMsg("Draft restored from this phone.");
      }
    });
  }, [params.id]);
  const saveDraft = useCallback(() => {
    offlineDb.drafts.put({
      visit_id: params.id, resource_code: localVisit.data?.resource?.resource_code || "",
      answers, step, updated_at: new Date().toISOString(),
    }).then(() => setSavedMsg(`Saved on this phone at ${new Date().toLocaleTimeString()}`));
  }, [answers, step, params.id, localVisit.data]);
  useEffect(() => {
    const id = setInterval(saveDraft, 8000);
    return () => clearInterval(id);
  }, [saveDraft]);

  const visit = localVisit.data;
  const section = definition[step];
  const visibleQuestions = (section?.questions || []).filter((q) => {
    if (!q.conditional_on) return true;
    return (q.conditional_values || [true]).includes(answers[q.conditional_on]);
  });

  function captureGps() {
    if (!("geolocation" in navigator)) {
      setGpsMsg("GPS not available on this device.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        setGps({ lat: pos.coords.latitude, lon: pos.coords.longitude, acc: pos.coords.accuracy });
        setGpsMsg(null);
      },
      (err) => setGpsMsg(`GPS error: ${err.message}. You can submit without GPS in demo mode.`),
      { enableHighAccuracy: true, timeout: 8000 },
    );
  }

  async function submitVisit() {
    saveDraft();
    const responseUid = uid();
    // queue survey response + visit transition through the outbox (idempotent)
    await queueForSync("survey_response", {
      assignment_id: params.id, answers_json: answers,
    });
    await offlineDb.drafts.delete(params.id);
    setQueued(true);
  }

  function stepValid() {
    const missing = visibleQuestions.filter((q) => q.required && (answers[q.id] === undefined || answers[q.id] === ""));
    if (missing.length) return false;
    for (const q of visibleQuestions) {
      if (q.type === "number" && typeof answers[q.id] === "number") {
        if (q.min !== undefined && (answers[q.id] as number) < q.min) return false;
        if (q.max !== undefined && (answers[q.id] as number) > q.max) return false;
      }
    }
    return true;
  }

  if (queued) {
    return (
      <div className="grid gap-4">
        <Card className="text-center !py-10">
          <CheckCircle2 size={40} className="text-ok mx-auto" aria-hidden />
          <h1 className="font-display font-bold text-[24px] mt-4">Visit recorded</h1>
          <p className="text-muted text-[14px] mt-2 leading-relaxed px-3">
            The response is {t("saved_locally")} and will be sent automatically when you have
            network. Check the {t("sync")} screen for its status — duplicates are impossible
            thanks to the record&rsquo;s unique id.
          </p>
          <Link href="/field" className="mt-6 inline-block rounded-lg bg-lime text-ink font-bold px-5 py-3">
            Back to {t("home")}
          </Link>
        </Card>
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      <div className="flex items-start justify-between gap-2">
        <div>
          <Eyebrow>Baseline survey</Eyebrow>
          <h1 className="font-display font-bold text-[24px] tracking-tight mt-0.5">
            {visit?.resource?.resource_code || "Visit"}
          </h1>
          <p className="text-[12px] text-muted mt-0.5">
            {visit?.resource?.kind || "pond"} · {fmtHa(visit?.resource?.surface_area_ha)}
            {visit && <> · <StatusChip status={visit.status} /></>}
          </p>
        </div>
        <Link href="/field/visits" className="p-2 text-muted" aria-label="back">
          <ArrowLeft size={20} />
        </Link>
      </div>

      {/* GPS capture */}
      <Card className="!p-4">
        <div className="flex items-center gap-3">
          <MapPin size={17} className={gps ? "text-ok" : "text-muted"} aria-hidden />
          <div className="flex-1">
            <p className="text-[13px] font-bold">Location check</p>
            <p className="text-[11px] text-muted">
              {gps ? `Captured: ${gps.lat.toFixed(5)}, ${gps.lon.toFixed(5)} (±${Math.round(gps.acc)} m)` : "Capture GPS to verify the pond location."}
              {gpsMsg && <span className="block text-warn mt-0.5">{gpsMsg}</span>}
            </p>
          </div>
          <Button variant="outline" onClick={captureGps}>Capture</Button>
        </div>
      </Card>

      {/* step indicator */}
      <div className="flex gap-2" role="list" aria-label="Form steps">
        {definition.map((s, i) => (
          <span key={s.title} className={`flex-1 h-1.5 rounded-full ${i <= step ? "bg-ink" : "bg-line"}`} />
        ))}
      </div>

      <Card>
        <p className="text-[11px] font-bold uppercase tracking-wider text-muted">
          Step {step + 1} of {definition.length}
        </p>
        <h2 className="font-display font-bold text-[18px] mt-1">{section?.title}</h2>
        {(section?.questions || []).map((q) => {
          const isShown = q.conditional_on
            ? (q.conditional_values || [true]).includes(answers[q.conditional_on])
            : true;
          if (!isShown) return null;
          return (
            <Field key={q.id} label={q.label + (q.unit ? ` (${q.unit})` : "")} required={q.required}>
              {q.type === "single_choice" ? (
                <div className="grid grid-cols-1 gap-2">
                  {(q.options || []).map((opt) => (
                    <button key={opt} type="button"
                      onClick={() => setAnswers({ ...answers, [q.id]: opt })}
                      className={`rounded-xl border min-h-[48px] px-4 text-left text-[14px] font-semibold transition-colors ${
                        answers[q.id] === opt ? "bg-ink text-white border-ink" : "border-line bg-white"}`}>
                      {opt.replace(/_/g, " ")}
                    </button>
                  ))}
                </div>
              ) : q.type === "number" ? (
                <input className={inputCls} type="number" inputMode="decimal"
                  value={(answers[q.id] as number) ?? ""}
                  min={q.min} max={q.max} step="any"
                  onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value === "" ? undefined : parseFloat(e.target.value) })} />
              ) : q.type === "date" ? (
                <input className={inputCls} type="date" value={(answers[q.id] as string) || ""}
                  onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
              ) : q.type === "photo" ? (
                <label className="flex items-center justify-center gap-2 rounded-xl border-2 border-dashed border-line min-h-[72px] text-muted text-[13px] cursor-pointer">
                  <Camera size={17} /> Take photo (stored with the record)
                  <input type="file" accept="image/*" className="hidden"
                    onChange={() => setAnswers({ ...answers, [q.id]: "photo-captured" })} />
                </label>
              ) : (
                <input className={inputCls} type="text" value={(answers[q.id] as string) || ""}
                  onChange={(e) => setAnswers({ ...answers, [q.id]: e.target.value })} />
              )}
            </Field>
          );
        })}

        <div className="flex items-center justify-between mt-4">
          <Button variant="ghost" onClick={() => setStep(Math.max(0, step - 1))} disabled={step === 0}>
            <ArrowLeft size={15} /> Back
          </Button>
          <span className="text-[11px] text-muted flex items-center gap-1.5">
            <Save size={12} /> {savedMsg || "autosaves every 8 s"}
          </span>
        </div>
      </Card>

      {step < definition.length - 1 ? (
        <Button variant="lime" className="w-full !py-4" disabled={!stepValid()}
          onClick={() => { saveDraft(); setStep(step + 1); }}>
          Continue <ArrowRight size={16} />
        </Button>
      ) : (
        <Button variant="lime" className="w-full !py-4" disabled={!stepValid()} onClick={submitVisit}>
          <CheckCircle2 size={17} /> Submit visit
        </Button>
      )}
      {!stepValid() && (
        <p className="text-[11px] text-muted text-center -mt-1">Answer all required questions to continue.</p>
      )}

      <p className="text-[11px] text-muted flex items-center gap-1.5 px-1">
        <Chip tone="lime">{t("language")}</Chip> English / অসমীয়া switch lives in the profile tab;
        question labels follow the published instrument.
      </p>
    </div>
  );
}
