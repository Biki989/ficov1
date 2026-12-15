import { Card, PageHead } from "@/components/ui";

export const metadata = { title: "Help" };

const FAQ = [
  { q: "Why am I being asked about my pond?",
    a: "Your pond may be one of a representative scientific sample. Only sampled ponds are visited — participation is what makes the state-level estimate trustworthy. The results are statistics about the whole state, not a register of your business." },
  { q: "Do I have to report every harvest?",
    a: "No. Only sampled farmers are invited to keep a diary, and even then it is voluntary. The estimate is designed around sampling with documented nonresponse handling — it never depends on compulsory reporting by every fish farmer." },
  { q: "What happens to my data?",
    a: "Your identity and pond coordinates are never public. Published statistics are aggregate numbers with small cells suppressed. Field staff see only the records they are assigned; every access is audit-logged." },
  { q: "The surveyor visited when I wasn't home — what now?",
    a: "The visit is recorded as a nonresponse with a reason, and the follow-up procedure may schedule a return visit. Nothing is estimated for your pond from guesswork." },
  { q: "I made a mistake in a harvest record.",
    a: "Open the record in FICO Farm and request a correction. Corrections are human-controlled: a verification officer compares the original with evidence before anything changes, and the full revision history is preserved." },
  { q: "Does the app work without internet?",
    a: "Yes. FICO Field and FICO Farm store records on your phone and send them when connectivity returns. You'll see each record's status: saved locally, waiting, sending, sent, or needs attention." },
];

export default function Help() {
  return (
    <div className="max-w-[820px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="Help" sub="Common questions from farmers, surveyors and the public." />
      <div className="grid gap-3 mt-2">
        {FAQ.map((f) => (
          <Card key={f.q}>
            <h2 className="font-display font-bold">{f.q}</h2>
            <p className="text-muted text-sm leading-relaxed mt-2">{f.a}</p>
          </Card>
        ))}
      </div>
    </div>
  );
}
