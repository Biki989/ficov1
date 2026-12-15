import { Card, Eyebrow, PageHead } from "@/components/ui";

export const metadata = { title: "Scientific methodology" };

export default function Methodology() {
  return (
    <div className="max-w-[900px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="Scientific methodology"
        sub="The estimator, its variance, its assumptions — written down before any number is published." />
      <div className="grid gap-6 text-[15px] leading-relaxed text-ink/90">
        <Eyebrow>Target quantity</Eyebrow>
        <p>
          The target is the total eligible pond-and-tank aquaculture production (kilograms) over a
          defined reporting period. Production is recorded as <strong>harvest events</strong> — partial
          and complete harvests with species line items and dispositions (farm-gate sales, market
          sales, household consumption, gifts) — never as a single annual self-reported total.
        </p>
        <Eyebrow>Design: stratified simple random sampling without replacement</Eyebrow>
        <p>
          The frame is stratified by district and farming intensity (configurable). Within stratum
          <em> h</em> with population <em>N<sub>h</sub></em> and sample <em>n<sub>h</sub></em>, each unit has
          inclusion probability π = n<sub>h</sub>/N<sub>h</sub> and design weight w = N<sub>h</sub>/n<sub>h</sub>.
          Selection uses a seeded PCG64 generator over sorted resource identifiers, so every design
          is exactly reproducible and auditable.
        </p>
        <Card>
          <p className="font-bold text-sm mb-2">Estimator</p>
          <p className="text-sm">
            Ŷ = Σ<sub>h</sub> N<sub>h</sub> · ȳ<sub>h</sub> (mean over <em>responding</em> units)
          </p>
          <p className="text-sm mt-3"><span className="font-bold">Sampling variance</span></p>
          <p className="text-sm">
            V̂ = Σ<sub>h</sub> N<sub>h</sub>² (1 − n<sub>h</sub>/N<sub>h</sub>) · s²<sub>h</sub>/n<sub>h</sub>
          </p>
          <p className="text-sm mt-3">
            with the finite population correction applied per stratum. Census strata (n = N)
            contribute zero sampling variance by design. The coefficient uses the Satterthwaite
            t approximation with df = Σ(n<sub>h</sub> − 1).
          </p>
        </Card>
        <Eyebrow>Documented decisions</Eyebrow>
        <ul className="grid gap-2 text-sm">
          <li>• <strong>Nonresponse</strong> — respondent-based reweighting: within-stratum means use respondents only; variances are inflated by 1/r²<sub>h</sub>. The response-at-random assumption is recorded on every run.</li>
          <li>• <strong>Singleton strata</strong> — a non-census stratum with one respondent has unknowable variance. The engine flags it and applies a conservative pooled-variance floor; it never silently reports zero.</li>
          <li>• <strong>Zero vs missing</strong> — an approved visit with no harvest records is a genuine zero; a missed visit is missing. These are never conflated.</li>
          <li>• <strong>Domain estimation</strong> — district totals use zero-substitution within strata, which is unbiased when domain sizes are unknown.</li>
          <li>• <strong>Productivity</strong> — kg/ha uses a linearized combined ratio estimator with surface area as the auxiliary variable.</li>
          <li>• <strong>Double counting</strong> — stocking transfers are recorded on the stocking side and are excluded from production events by design.</li>
        </ul>
        <Eyebrow>Machine learning: assistive only</Eyebrow>
        <p>
          Any model output is <strong>clearly separated</strong> from design-based estimates: measured
          production, reported production, statistical estimates, model predictions and
          model-assisted estimates are distinct concepts in both the database and the UI. The
          bundled ML pipeline is trained on synthetic data only, is labelled as such, and the
          model-assisted estimator stays disabled unless a validated improvement over the
          design-based baseline is demonstrated.
        </p>
        <Eyebrow>Verification</Eyebrow>
        <p>
          A Monte-Carlo harness evaluates the estimator on synthetic finite populations with known
          totals — measuring bias, RMSE and confidence-interval coverage under nonresponse and
          heterogeneous productivity. Results are recorded honestly in the test suite; nominal 95%
          coverage is claimed only where simulation supports it.
        </p>
      </div>
    </div>
  );
}
