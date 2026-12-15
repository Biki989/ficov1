"use client";
import Link from "next/link";
import { motion } from "framer-motion";
import { ArrowRight, BarChart3, Compass, LineChart, MapPin, ShieldCheck, Waves } from "lucide-react";
import { Card, Chip, Eyebrow, LinkButton } from "@/components/ui";
import { get } from "@/lib/api";
import { fmtNum } from "@/lib/format";
import { useQuery } from "@tanstack/react-query";

type PublicStats = {
  has_estimate: boolean;
  period?: string;
  state?: { estimate_tonnes: number; ci_lower_tonnes: number; ci_upper_tonnes: number; rse_percent: number; productivity_kg_per_ha: number | null; sample_n: number };
  districts?: { domain: string; estimate_tonnes: number }[];
  disclosure_note?: string;
};

export default function Landing() {
  const { data } = useQuery<PublicStats>({
    queryKey: ["public-stats"],
    queryFn: () => get<PublicStats>("/public/statistics"),
  });

  return (
    <div>
      {/* Hero */}
      <section className="contour-bg border-b border-line">
        <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-16 md:py-24 grid md:grid-cols-[1.15fr_1fr] gap-10 items-center">
          <motion.div initial={{ opacity: 0, y: 16 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5 }}>
            <Eyebrow>Challenge NESFIC-D-32 · Assam, India</Eyebrow>
            <h1 className="font-display font-extrabold tracking-[-0.055em] leading-[0.98] text-[clamp(44px,8vw,92px)] mt-4">
              Understanding Assam, one pond at a time.
            </h1>
            <p className="text-muted text-[17px] leading-relaxed max-w-[480px] mt-6">
              Scientific surveys, geographical intelligence and better fisheries data for a more
              informed future — estimating production from Assam&rsquo;s ponds and tanks without
              counting every harvest.
            </p>
            <div className="flex flex-wrap gap-3 mt-8">
              <LinkButton href="/how-it-works" variant="primary">How it works <ArrowRight size={16} /></LinkButton>
              <LinkButton href="/statistics" variant="lime">See public statistics</LinkButton>
            </div>
          </motion.div>
          <motion.div
            initial={{ opacity: 0, scale: 0.97 }} animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.6, delay: 0.15 }} aria-hidden>
            <HeroMapIllustration />
          </motion.div>
        </div>
      </section>

      {/* Live estimate strip */}
      <section className="max-w-[1360px] mx-auto px-5 md:px-10 -mt-8 relative z-10">
        <Card className="shadow-sm">
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div>
              <Eyebrow>Latest demonstration estimate</Eyebrow>
              {data?.has_estimate ? (
                <>
                  <p className="font-display font-bold text-[clamp(28px,4.5vw,44px)] tracking-tight tabular-nums mt-1">
                    {fmtNum(data.state!.estimate_tonnes)} tonnes
                    <span className="text-muted text-base font-semibold ml-2 tabular-nums">
                      95% CI {fmtNum(data.state!.ci_lower_tonnes)}–{fmtNum(data.state!.ci_upper_tonnes)} t
                    </span>
                  </p>
                  <p className="text-muted text-[13px] mt-1">
                    Reporting period {data.period} · RSE {fmtNum(data.state!.rse_percent)}% ·
                    {" "}{fmtNum(data.state!.sample_n)} sampled ponds ·
                    {" "}{fmtNum(data.state!.productivity_kg_per_ha)} kg/ha
                  </p>
                </>
              ) : (
                <p className="text-muted mt-1 text-sm">
                  No approved estimate yet — run the sampling → survey → estimation pipeline in FICO Command.
                </p>
              )}
            </div>
            <Link href="/methodology" className="text-[13px] font-bold underline underline-offset-4">
              How was this calculated?
            </Link>
          </div>
          {data?.disclosure_note && (
            <p className="text-[11px] text-muted mt-4 border-t border-line pt-3">{data.disclosure_note}</p>
          )}
        </Card>
      </section>

      {/* Value pillars */}
      <section className="max-w-[1360px] mx-auto px-5 md:px-10 py-16">
        <Eyebrow>What FICO does</Eyebrow>
        <h2 className="font-display font-bold text-[clamp(26px,4vw,40px)] tracking-tight mt-2 max-w-2xl">
          A sampling system the department can defend, repeat and audit.
        </h2>
        <div className="grid md:grid-cols-3 gap-4 mt-10">
          {[
            { icon: Compass, title: "Probability sampling, not guesswork",
              body: "Versioned resource frames, stratified designs, reproducible random selection with recorded seeds and inclusion probabilities." },
            { icon: Waves, title: "Field data that survives the real world",
              body: "Offline-first mobile surveys with GPS capture, photographic evidence and an outbox that never loses or duplicates a submission." },
            { icon: BarChart3, title: "Estimates with honest uncertainty",
              body: "Design-based estimators with standard errors, confidence intervals and relative standard errors — every number traces to stored records." },
          ].map((p) => (
            <Card key={p.title} className="hover:shadow-md transition-shadow">
              <p.icon size={22} className="text-ok" aria-hidden />
              <h3 className="font-display font-bold text-lg mt-3">{p.title}</h3>
              <p className="text-muted text-sm leading-relaxed mt-2">{p.body}</p>
            </Card>
          ))}
        </div>
      </section>

      {/* Workspaces */}
      <section className="bg-ink text-white">
        <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-16">
          <Eyebrow className="text-lime">One platform, four workspaces</Eyebrow>
          <div className="grid md:grid-cols-4 gap-4 mt-8">
            {[
              { name: "FICO Command", body: "Government portal: registry, GIS, sampling, estimation, reporting." },
              { name: "FICO Field", body: "Mobile-first surveys for field officers under poor connectivity." },
              { name: "FICO Farm", body: "A three-tap harvest diary for farmers, in English and Assamese." },
              { name: "FICO Public", body: "Approved aggregate statistics and publications for everyone." },
            ].map((w, i) => (
              <div key={w.name} className="rounded-xl bg-[#1C4239] p-5">
                <Chip tone="lime">0{i + 1}</Chip>
                <h3 className="font-display font-bold text-lg mt-3">{w.name}</h3>
                <p className="text-white/70 text-sm mt-2 leading-relaxed">{w.body}</p>
              </div>
            ))}
          </div>
        </div>
      </section>

      {/* Method teaser */}
      <section className="max-w-[1360px] mx-auto px-5 md:px-10 py-16 grid md:grid-cols-2 gap-10 items-center">
        <div>
          <Eyebrow>Why sampling</Eyebrow>
          <h2 className="font-display font-bold text-[clamp(24px,3.5vw,36px)] tracking-tight mt-2">
            You don&rsquo;t need to drain every pond to know the catch.
          </h2>
          <p className="text-muted leading-relaxed mt-4">
            Assam reported roughly 4.75 lakh metric tonnes of fish production in 2023–24. Much of it
            comes from small private ponds with partial, year-round harvesting — where farmer recall,
            unrecorded self-consumption and uniform productivity assumptions make full enumeration
            unreliable. FICO instead selects a representative probability sample and measures
            directly, scaling from sample to state with quantified uncertainty.
          </p>
          <div className="flex flex-wrap gap-3 mt-6">
            <LinkButton href="/methodology" variant="outline">Read the methodology</LinkButton>
            <LinkButton href="/statistics" variant="primary">Explore the data</LinkButton>
          </div>
        </div>
        <Card dark className="!p-7">
          <LineChart size={22} className="text-lime" aria-hidden />
          <p className="font-display text-[22px] font-bold mt-3 leading-snug">
            Every published figure carries its method.
          </p>
          <ul className="text-white/70 text-sm mt-4 grid gap-2">
            {["Estimator identifier and configuration", "Resource-frame and sampling-design versions",
              "Dataset hash and calculation timestamp", "Assumptions, warnings and statistical quality flags"]
              .map((li) => (
                <li key={li} className="flex gap-2"><ShieldCheck size={16} className="text-lime shrink-0 mt-0.5" aria-hidden />{li}</li>
              ))}
          </ul>
          <p className="text-white/50 text-xs mt-5 flex items-center gap-2">
            <MapPin size={13} /> Synthetic demonstration geography — no real farmer records.
          </p>
        </Card>
      </section>
    </div>
  );
}

function HeroMapIllustration() {
  return (
    <svg viewBox="0 0 560 420" className="w-full h-auto" role="img" aria-label="Stylised map of sampled ponds">
      <rect x="0" y="0" width="560" height="420" rx="18" fill="#F2F5F3" />
      <g stroke="#DCE5DF" strokeWidth="1">
        {Array.from({ length: 9 }).map((_, i) => (
          <line key={`h${i}`} x1="0" y1={40 + i * 44} x2="560" y2={40 + i * 44} />
        ))}
        {Array.from({ length: 12 }).map((_, i) => (
          <line key={`v${i}`} x1={20 + i * 48} y1="0" x2={20 + i * 48} y2="420" />
        ))}
      </g>
      {/* river */}
      <path d="M40 380 C 150 320, 260 340, 340 250 S 470 140, 540 90" fill="none" stroke="#3267E3" strokeOpacity="0.5" strokeWidth="10" strokeLinecap="round" />
      {/* district boundary */}
      <path d="M90 80 L 300 60 L 430 130 L 470 300 L 280 380 L 120 330 Z" fill="#C9F45D" fillOpacity="0.14" stroke="#102D27" strokeWidth="2" strokeDasharray="6 5" />
      {/* ponds */}
      {[[180, 140, 12], [240, 110, 8], [300, 170, 15], [350, 130, 9], [220, 210, 10], [330, 240, 13], [400, 210, 8], [270, 290, 11], [390, 280, 9], [160, 250, 7], [430, 160, 10], [300, 320, 8]].map(([cx, cy, r], i) => (
        <g key={i}>
          <circle cx={cx} cy={cy} r={r} fill={i % 3 === 0 ? "#3267E3" : "#287C5C"} fillOpacity="0.85" />
          <circle cx={cx} cy={cy} r={r + 7} fill="none" stroke={i % 3 === 0 ? "#3267E3" : "#287C5C"} strokeOpacity="0.25" strokeWidth="2" />
        </g>
      ))}
      <g transform="translate(30, 30)">
        <rect width="210" height="64" rx="10" fill="#102D27" />
        <circle cx="22" cy="22" r="5" fill="#287C5C" />
        <text x="36" y="27" fill="#FFFFFF" fontSize="12" fontFamily="Inter, sans-serif">Sampled ponds (n = 345)</text>
        <circle cx="22" cy="46" r="5" fill="#3267E3" />
        <text x="36" y="51" fill="#9DB6A8" fontSize="12" fontFamily="Inter, sans-serif">Verified production events</text>
      </g>
    </svg>
  );
}
