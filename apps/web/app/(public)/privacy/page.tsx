import { PageHead } from "@/components/ui";

export const metadata = { title: "Privacy policy" };

export default function Privacy() {
  return (
    <div className="max-w-[820px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="Privacy policy"
        sub="What FICO collects, why, who can see it, and what it never does." />
      <div className="grid gap-6 text-[15px] leading-relaxed text-ink/90 mt-2">
        <section>
          <h2 className="font-display font-bold text-lg">Data minimisation</h2>
          <p className="mt-2">
            FICO collects only what the estimation requires: pond location and structure, farming
            practices, harvest quantities and dispositions. It does not collect identity documents,
            financial account details or any information beyond the survey questionnaires approved
            for the pilot.
          </p>
        </section>
        <section>
          <h2 className="font-display font-bold text-lg">Confidentiality of farmer records</h2>
          <p className="mt-2">
            Individual farmer identities, contact details and pond coordinates are private.
            The public website and statistics pages expose only aggregate estimates; small-cell
            values below a suppression threshold are withheld. Farmers access only their own records;
            surveyors only their assigned visits; district officers only their districts. Every
            access to records is audit-logged with actor, action and timestamp.
          </p>
        </section>
        <section>
          <h2 className="font-display font-bold text-lg">Photographic evidence</h2>
          <p className="mt-2">
            Photographs taken during surveys are stored in non-public object storage and served
            only through authorised links to permitted roles. Uploads are validated by type and
            size, and fingerprinted (SHA-256) so the chain of evidence is verifiable.
          </p>
        </section>
        <section>
          <h2 className="font-display font-bold text-lg">Security controls</h2>
          <p className="mt-2">
            Passwords are salted and hashed with scrypt (never stored or logged in plain text);
            sessions expire and are revoked on sign-out; privileged production accounts require
            MFA; login attempts are rate-limited; secrets live in environment configuration, never
            in code. Transport security and restrictive headers are enforced in production.
          </p>
        </section>
        <section>
          <h2 className="font-display font-bold text-lg">Retention and your choices</h2>
          <p className="mt-2">
            Survey records are retained for the period the department defines in its retention
            policy (configurable in Administration). Farmers may request correction of their
            records through the transparent correction workflow, which preserves the full revision
            history rather than silently overwriting.
          </p>
        </section>
        <section>
          <h2 className="font-display font-bold text-lg">Scope of this document</h2>
          <p className="mt-2">
            This policy describes the demonstration deployment. Legal compliance claims (including
            alignment with Indian data-protection obligations and GIGW guidance) require formal
            assessment by the department before any production launch — no such claim is made here.
          </p>
        </section>
      </div>
    </div>
  );
}
