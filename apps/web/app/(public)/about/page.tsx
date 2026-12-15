import { Card, Eyebrow, PageHead } from "@/components/ui";

export const metadata = { title: "About FICO" };

export default function About() {
  return (
    <div className="max-w-[900px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="About FICO"
        sub="Fisheries Intelligence, Scientific Survey and Aquaculture Production Estimation Platform." />
      <div className="grid gap-6 text-[15px] leading-relaxed text-ink/90">
        <p>
          FICO is a unified web application developed for challenge <strong>NESFIC-D-32 —
          Scientific Sample Survey for Pond and Tank Aquaculture Production Estimation</strong>,
          issued for the Directorate of Fisheries, Government of Assam. Its purpose is narrow and
          practical: give the department a statistically defensible, repeatable and fully digital
          way to estimate fish production from Assam&rsquo;s dispersed ponds and tanks — without
          trying to enumerate every harvest.
        </p>
        <p>
          Assam reported approximately 4.75 lakh metric tonnes of fish production in 2023–24. A
          large share comes from small private ponds where harvesting is partial and spread across
          the year. Farmer recall is weak, self-consumption goes unrecorded, farm-gate sales are
          informal, and uniform productivity assumptions hide enormous variation between extensive
          backyard ponds and intensively managed units. Estimating by multiplying an average yield
          by a pond count produces numbers nobody can defend.
        </p>
        <Eyebrow>Who it serves</Eyebrow>
        <Card>
          <ul className="grid gap-2 text-sm">
            <li><strong>State and district fisheries officers</strong> — manage the resource frame, approve designs and monitor field operations.</li>
            <li><strong>Field surveyors</strong> — conduct interviews, capture GPS and photographs, weigh samples, all offline.</li>
            <li><strong>Statisticians</strong> — configure stratification, allocation and estimators; review uncertainty diagnostics.</li>
            <li><strong>Verification officers</strong> — resolve duplicates, outliers and GPS inconsistencies with a full audit trail.</li>
            <li><strong>Farmers</strong> — record harvests in three taps, in English or Assamese, with or without internet.</li>
            <li><strong>Researchers and planners</strong> — use published, method-tagged aggregate statistics.</li>
          </ul>
        </Card>
        <Eyebrow>Honest boundaries</Eyebrow>
        <p>
          This deployment is an engineering demonstration. All geographic locations, farmers,
          ponds and production records are <strong>clearly labelled synthetic data</strong>; no real
          farmer information or government dataset is included. Machine-learning components are
          trained on synthetic data only and are never presented as validated predictors. Nothing
          here implies government endorsement, certification or readiness for statewide rollout —
          those require department approval, real datasets and independent scientific review.
        </p>
      </div>
    </div>
  );
}
