import { PageHead } from "@/components/ui";

export const metadata = { title: "Accessibility statement" };

export default function Accessibility() {
  return (
    <div className="max-w-[820px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="Accessibility statement"
        sub="FICO is built to be usable on inexpensive phones, slow connections, and with assistive technology." />
      <div className="grid gap-6 text-[15px] leading-relaxed text-ink/90 mt-2">
        <section>
          <h2 className="font-display font-bold text-lg">What we implement</h2>
          <ul className="mt-2 grid gap-2 text-sm">
            <li>• WCAG 2.1 AA-oriented design: colour contrast against the deep-forest ink background, no colour-only information.</li>
            <li>• Full keyboard navigability with a strong visible focus outline on every interactive element.</li>
            <li>• Semantic landmarks, labelled forms, aria-current navigation states and alert roles for errors.</li>
            <li>• Touch targets at least 44 px on mobile interfaces for gloved or imprecise fingers.</li>
            <li>• <code>prefers-reduced-motion</code> respected: animations and transitions are disabled for users who request reduced motion.</li>
            <li>• Statistical dashboards use tabular numerals; charts include accessible text alternatives and the underlying tables.</li>
            <li>• Responsive layouts from 320 px phones to large desktops, with mobile bottom navigation and action sheets.</li>
            <li>• Assamese interface support in FICO Field and FICO Farm via Noto Sans Bengali.</li>
          </ul>
        </section>
        <section>
          <h2 className="font-display font-bold text-lg">Known limitations</h2>
          <p className="mt-2 text-sm">
            Complex map interactions and chart tooltips remain mouse-first in this release; keyboard
            alternatives are documented in the help pages. Full conformance to GIGW and a formal
            WCAG audit are department activities planned before production rollout — this statement
            describes engineering practice, not certification.
          </p>
        </section>
      </div>
    </div>
  );
}
