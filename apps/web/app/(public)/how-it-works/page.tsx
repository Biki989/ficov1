import { Card, Eyebrow, LinkButton, PageHead } from "@/components/ui";

export const metadata = { title: "How it works" };

const STEPS = [
  { n: "01", title: "Build the frame",
    body: "Every registered pond and tank forms a versioned resource frame — location, area, depth, water source, ownership and farming intensity. Freezing a frame version locks the eligible list for a survey cycle." },
  { n: "02", title: "Design the sample",
    body: "The Sampling Studio strata the frame by geography and intensity, allocates samples proportionally or by Neyman allocation, draws a reproducible random sample with a recorded seed, and computes inclusion probabilities and design weights." },
  { n: "03", title: "Survey in the field",
    body: "Field officers receive assigned visits in FICO Field. The app works offline: interviews, GPS capture, photographs and sample weighing are stored on the phone and synchronised with idempotency keys — no duplicates, no lost drafts." },
  { n: "04", title: "Verify and correct",
    body: "The Verification Centre flags potential duplicates, implausible values, missing measurements and GPS inconsistencies for human review. Anomaly scores only prioritise review — they never auto-reject a farmer's record." },
  { n: "05", title: "Estimate with uncertainty",
    body: "The statistical engine computes the stratified total with a finite population correction, standard errors, confidence intervals and relative standard errors — at state, district and species level — from stored records only." },
  { n: "06", title: "Publish with method",
    body: "Reports pass a draft → review → approval → publication workflow. Approved publications reference immutable estimation runs and appear on the public site with their full methodology." },
];

export default function HowItWorks() {
  return (
    <div className="max-w-[1000px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="How FICO works"
        sub="From a frozen resource frame to a published, uncertainty-quantified production estimate." />
      <div className="grid md:grid-cols-2 gap-4 mt-4">
        {STEPS.map((s) => (
          <Card key={s.n}>
            <span className="font-display font-extrabold text-[26px] text-lime bg-ink rounded-lg px-2.5 py-1 inline-block">{s.n}</span>
            <h2 className="font-display font-bold text-lg mt-3">{s.title}</h2>
            <p className="text-muted text-sm leading-relaxed mt-2">{s.body}</p>
          </Card>
        ))}
      </div>
      <div className="mt-10 flex flex-wrap gap-3">
        <LinkButton href="/methodology" variant="primary">The statistical methodology</LinkButton>
        <LinkButton href="/statistics" variant="lime">Live public statistics</LinkButton>
      </div>
    </div>
  );
}
