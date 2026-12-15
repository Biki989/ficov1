"use client";
/** Sampling Studio: the 10-step wizard backed by the sampling engine API. */
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, Download, Play } from "lucide-react";
import { useState } from "react";
import {
  Button, Card, Chip, ErrorState, Eyebrow, Field, Loading, Note, PageHead,
  StatusChip, Table, Td, inputCls,
} from "@/components/ui";
import { get, post } from "@/lib/api";
import { fmtNum } from "@/lib/format";

type Frame = { id: string; name: string; version_no: number; status: string; resource_count: number; frame_hash: string | null };
type Cycle = { id: string; name: string; reporting_period: string; status: string; assignments: number; completed: number };
type Design = {
  id: string; version_no: number; status: string; cycle_name: string | null;
  allocation_method: string; random_seed: number; selections: number;
  confidence_level: number; nonresponse_allowance_pct: number; created_at: string;
};
type DesignDetail = {
  id: string; status: string; random_seed: number; selection_algorithm: string;
  design_hash: string | null; strata: { label: string; population_n: number; sample_n: number; is_census: boolean }[];
  selections: { resource_id: string; stratum_label: string; inclusion_probability: number; sampling_weight: number; rotation_group: string | null; status: string }[];
};

const STEPS = ["Cycle", "Frame", "Allocation", "Strata preview", "Draw", "Approve"];

export default function SamplingStudio() {
  const qc = useQueryClient();
  const [step, setStep] = useState(0);
  const [cycleId, setCycleId] = useState("");
  const [frameId, setFrameId] = useState("");
  const [cfg, setCfg] = useState({
    allocation_method: "proportional", total_n: "300", target_rse_percent: "",
    nonresponse_allowance_pct: "15", min_per_stratum: "2", random_seed: "",
  });
  const [designId, setDesignId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [notice, setNotice] = useState<string | null>(null);

  const frames = useQuery<Frame[]>({ queryKey: ["frames"], queryFn: () => get("/frames") });
  const cycles = useQuery<Cycle[]>({ queryKey: ["cycles"], queryFn: () => get("/surveys/cycles") });
  const designs = useQuery<Design[]>({ queryKey: ["designs"], queryFn: () => get("/sampling/designs") });
  const design = useQuery<DesignDetail>({
    queryKey: ["design", designId],
    queryFn: () => get(`/sampling/designs/${designId}`),
    enabled: !!designId,
  });

  const createCycle = useMutation({
    mutationFn: () => post<{ id: string }>("/surveys/cycles", {
      name: `Pilot survey cycle ${new Date().getFullYear() + 1}`,
      reporting_period: "2025-26", period_start: "2025-04-01", period_end: "2026-03-31",
    }),
    onSuccess: (c) => { setCycleId(c.id); qc.invalidateQueries({ queryKey: ["cycles"] }); setNotice("Cycle created."); },
    onError: (e) => setError((e as Error).message),
  });
  const createFrame = useMutation({
    mutationFn: async () => {
      const f = await post<{ id: string; resource_count: number }>("/frames", {
        name: `Pilot frame ${new Date().getFullYear()}`, definition_json: {},
      });
      await post(`/frames/${f.id}/freeze`);
      return f;
    },
    onSuccess: (f) => { setFrameId(f.id); qc.invalidateQueries({ queryKey: ["frames"] }); setNotice(`Frame frozen with ${f.resource_count} resources.`); },
    onError: (e) => setError((e as Error).message),
  });
  const createDesign = useMutation({
    mutationFn: () => post<{ id: string; strata: { label: string; N_h: number; n_h: number }[]; random_seed: number }>(
      "/sampling/designs", {
      cycle_id: cycleId, frame_id: frameId,
      allocation_method: cfg.allocation_method,
      total_n: cfg.total_n ? parseInt(cfg.total_n, 10) : null,
      target_rse_percent: cfg.target_rse_percent ? parseFloat(cfg.target_rse_percent) : null,
      nonresponse_allowance_pct: parseFloat(cfg.nonresponse_allowance_pct || "0"),
      min_per_stratum: parseInt(cfg.min_per_stratum, 10),
      random_seed: cfg.random_seed ? parseInt(cfg.random_seed, 10) : undefined,
    }),
    onSuccess: (d) => {
      setDesignId(d.id); setStep(3);
      qc.invalidateQueries({ queryKey: ["designs"] });
      setNotice(`Design draft created with seed ${d.random_seed}.`);
    },
    onError: (e) => setError((e as Error).message),
  });
  const drawSample = useMutation({
    mutationFn: () => post<{ selected: number }>(`/sampling/designs/${designId}/select`),
    onSuccess: (r) => { qc.invalidateQueries({ queryKey: ["design", designId] }); setNotice(`Sample drawn: ${r.selected} resources (deterministic, reproducible).`); },
    onError: (e) => setError((e as Error).message),
  });
  const approve = useMutation({
    mutationFn: () => post<{ assignments_created: number }>(`/sampling/designs/${designId}/approve`),
    onSuccess: (r) => {
      qc.invalidateQueries({ queryKey: ["design", designId] });
      qc.invalidateQueries({ queryKey: ["designs"] });
      setNotice(`Design approved and frozen. ${r.assignments_created} survey visits created.`);
    },
    onError: (e) => setError((e as Error).message),
  });

  const frozenFrames = (frames.data || []).filter((f) => f.status === "frozen");
  const detail = design.data;

  return (
    <div>
      <PageHead title="Sampling Studio"
        sub="Frozen frames → allocation → reproducible random selection → approval. Approved designs are immutable; amendments create a versioned supersedes record." />
      {notice && <Note>{notice}</Note>}
      {error && <div className="mt-3"><ErrorState message={error} /></div>}

      {/* stepper */}
      <ol className="flex flex-wrap gap-2 mt-5 mb-6" aria-label="Wizard steps">
        {STEPS.map((s, i) => (
          <li key={s} className={`text-[11px] rounded-full border px-3 py-1.5 font-bold ${
            i === step ? "bg-ink text-white border-ink" : "bg-white text-muted border-line"}`}>
            {i < step ? "✓ " : `${i + 1}. `}{s}
          </li>
        ))}
      </ol>

      <div className="grid lg:grid-cols-[1.5fr_1fr] gap-4 items-start">
        <div className="grid gap-4">
          {step === 0 && (
            <Card>
              <h2 className="font-display font-bold text-lg">1–2 · Reporting period &amp; cycle</h2>
              <p className="text-muted text-sm mt-1 mb-3">Select the survey cycle this design belongs to.</p>
              <div className="grid gap-2">
                {(cycles.data || []).map((c) => (
                  <label key={c.id} className="flex items-center gap-3 rounded-xl border border-line px-4 py-3 cursor-pointer hover:bg-mist has-[:checked]:bg-mist">
                    <input type="radio" name="cycle" checked={cycleId === c.id} onChange={() => setCycleId(c.id)} />
                    <span className="text-sm flex-1"><strong>{c.name}</strong> · {c.reporting_period} · {c.assignments} visits</span>
                    <StatusChip status={c.status} />
                  </label>
                ))}
              </div>
              <Button className="mt-4" onClick={() => createCycle.mutate()} disabled={createCycle.isPending}>
                {createCycle.isPending ? "Creating…" : "Create cycle 2025-26"}
              </Button>
              <Button variant="lime" className="mt-2" disabled={!cycleId} onClick={() => setStep(1)}>
                Continue with selected cycle →
              </Button>
            </Card>
          )}

          {step === 1 && (
            <Card>
              <h2 className="font-display font-bold text-lg">3 · Immutable resource-frame version</h2>
              <p className="text-muted text-sm mt-1 mb-3">Only frozen frames can be sampled. Freezing hashes the membership list.</p>
              <div className="grid gap-2">
                {frozenFrames.map((f) => (
                  <label key={f.id} className="flex items-center gap-3 rounded-xl border border-line px-4 py-3 cursor-pointer hover:bg-mist has-[:checked]:bg-mist">
                    <input type="radio" name="frame" checked={frameId === f.id} onChange={() => setFrameId(f.id)} />
                    <span className="text-sm flex-1"><strong>{f.name}</strong> v{f.version_no} · {fmtNum(f.resource_count)} resources · hash {f.frame_hash?.slice(0, 10)}…</span>
                    <StatusChip status={f.status} />
                  </label>
                ))}
              </div>
              <Button className="mt-4" onClick={() => createFrame.mutate()} disabled={createFrame.isPending}>
                {createFrame.isPending ? "Freezing…" : "Create & freeze current registry"}
              </Button>
              <Button variant="lime" className="mt-2" disabled={!frameId} onClick={() => setStep(2)}>
                Continue →
              </Button>
            </Card>
          )}

          {step === 2 && (
            <Card>
              <h2 className="font-display font-bold text-lg">4–6 · Allocation &amp; precision</h2>
              <div className="grid md:grid-cols-2 gap-x-4">
                <Field label="Allocation method">
                  <select className={inputCls} value={cfg.allocation_method}
                    onChange={(e) => setCfg({ ...cfg, allocation_method: e.target.value })}>
                    <option value="proportional">Proportional (n_h ∝ N_h)</option>
                    <option value="neyman">Neyman (requires variance hints)</option>
                  </select>
                </Field>
                <Field label="Total sample size" hint="Before the nonresponse allowance">
                  <input className={inputCls} type="number" min="2" value={cfg.total_n}
                    onChange={(e) => setCfg({ ...cfg, total_n: e.target.value })} />
                </Field>
                <Field label="Nonresponse allowance %" hint="Inflates the draw, e.g. 15 for 15%">
                  <input className={inputCls} type="number" min="0" max="60" value={cfg.nonresponse_allowance_pct}
                    onChange={(e) => setCfg({ ...cfg, nonresponse_allowance_pct: e.target.value })} />
                </Field>
                <Field label="Minimum per stratum" hint="Guards against unknowable variance">
                  <input className={inputCls} type="number" min="1" value={cfg.min_per_stratum}
                    onChange={(e) => setCfg({ ...cfg, min_per_stratum: e.target.value })} />
                </Field>
                <Field label="Random seed" hint="Leave blank to auto-generate; same seed = same sample">
                  <input className={inputCls} type="number" value={cfg.random_seed}
                    onChange={(e) => setCfg({ ...cfg, random_seed: e.target.value })} />
                </Field>
              </div>
              <Button variant="lime" onClick={() => createDesign.mutate()} disabled={createDesign.isPending || !frameId}>
                {createDesign.isPending ? "Resolving allocation…" : "Resolve allocation → create draft design"}
              </Button>
            </Card>
          )}

          {step === 3 && detail && (
            <Card>
              <h2 className="font-display font-bold text-lg">7 · Strata &amp; allocation preview</h2>
              <p className="text-muted text-sm mt-1 mb-3">
                N<sub>h</sub> = frame units, n<sub>h</sub> = allocated sample (includes allowance). Census strata are sampled completely.
              </p>
              <Table head={["Stratum", "N_h", "n_h", "π = n/N"]}>
                {detail.strata.map((s) => (
                  <tr key={s.label}>
                    <Td className="max-w-[260px] whitespace-normal text-[12px]">{s.label}</Td>
                    <Td>{fmtNum(s.population_n)}</Td>
                    <Td>{fmtNum(s.sample_n)}{s.is_census && <Chip tone="lime" className="ml-1.5">census</Chip>}</Td>
                    <Td className="tabular-nums">{(s.sample_n / s.population_n).toFixed(3)}</Td>
                  </tr>
                ))}
              </Table>
              {detail.status === "draft" && detail.selections.length === 0 && (
                <Button variant="lime" className="mt-4" onClick={() => drawSample.mutate()} disabled={drawSample.isPending}>
                  <Play size={15} /> {drawSample.isPending ? "Drawing…" : "Draw the random sample"}
                </Button>
              )}
            </Card>
          )}

          {step >= 3 && detail && detail.selections.length > 0 && (
            <Card>
              <h2 className="font-display font-bold text-lg">8–9 · Inclusion probabilities &amp; weights</h2>
              <p className="text-muted text-sm mt-1 mb-3">
                First 12 of {fmtNum(detail.selections.length)} selections · algorithm <code className="text-xs">{detail.selection_algorithm}</code>
                {" "}· seed {detail.random_seed}
              </p>
              <Table head={["Resource", "Stratum", "π", "Weight", "Rotation"]}>
                {detail.selections.slice(0, 12).map((s) => (
                  <tr key={s.resource_id}>
                    <Td className="font-semibold">{s.resource_id.slice(0, 8)}…</Td>
                    <Td className="max-w-[220px] whitespace-normal text-[12px]">{s.stratum_label}</Td>
                    <Td className="tabular-nums">{s.inclusion_probability.toFixed(4)}</Td>
                    <Td className="tabular-nums">{s.sampling_weight.toFixed(2)}</Td>
                    <Td>{s.rotation_group || "—"}</Td>
                  </tr>
                ))}
              </Table>
              {detail.status === "draft" && (
                <div className="mt-4 flex flex-wrap gap-2 items-center">
                  <Button variant="lime" onClick={() => approve.mutate()} disabled={approve.isPending}>
                    <CheckCircle2 size={15} /> {approve.isPending ? "Approving…" : "Approve & freeze design"}
                  </Button>
                  <a href={`/api/proxy-ignore`} onClick={(e) => {
                    e.preventDefault();
                    window.open(`${process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1"}/sampling/designs/${designId}/export?format=csv`,
                      "_blank", "noopener");
                  }} className="text-sm font-bold underline underline-offset-4">
                    <Download size={14} className="inline mr-1" />Export sample (CSV)
                  </a>
                </div>
              )}
            </Card>
          )}
        </div>

        <div className="grid gap-4">
          <Card>
            <h2 className="font-display font-bold text-lg">Designs</h2>
            {(designs.data || []).length === 0 ? (
              <p className="text-muted text-sm mt-2">No designs yet — the wizard on the left creates the first one.</p>
            ) : (
              <ul className="grid gap-2 mt-3">
                {(designs.data || []).slice(0, 6).map((d) => (
                  <li key={d.id}>
                    <button onClick={() => { setDesignId(d.id); setStep(d.selections ? 4 : 3); }}
                      className="w-full text-left rounded-xl border border-line px-3.5 py-3 hover:bg-mist">
                      <div className="flex items-center justify-between gap-2">
                        <span className="text-[13px] font-bold">{d.id.slice(0, 8)} · v{d.version_no}</span>
                        <StatusChip status={d.status} />
                      </div>
                      <p className="text-[12px] text-muted mt-1">
                        {d.allocation_method} · seed {d.random_seed} · {d.selections} selections · CI {d.confidence_level * 100}%
                      </p>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </Card>
          <Note>
            <strong>Scientific guards.</strong> Designs are rejected when n<sub>h</sub> &gt; N<sub>h</sub>,
            when allocations fall below the per-stratum minimum, or when the frame is not frozen.
            Approval creates the survey assignments; re-drawing an approved design is refused —
            amendments go through the versioned amendment path. Reserve samples and rotation groups
            are supported by the engine for follow-up cycles.
          </Note>
        </div>
      </div>
    </div>
  );
}
