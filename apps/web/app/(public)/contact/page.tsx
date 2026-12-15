import { Card, Eyebrow, PageHead } from "@/components/ui";

export const metadata = { title: "Contact" };

export default function Contact() {
  return (
    <div className="max-w-[820px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="Contact" sub="Reaching the FICO programme team." />
      <div className="grid md:grid-cols-2 gap-4 mt-2">
        <Card>
          <Eyebrow>Programme office</Eyebrow>
          <p className="text-sm leading-relaxed mt-3">
            FICO Programme Team<br />
            Directorate of Fisheries, Government of Assam<br />
            Guwahati, Assam, India
          </p>
          <p className="text-muted text-sm mt-3">
            This demonstration deployment does not publish real contact details. In a production
            deployment this page lists the programme office address, public enquiry telephone
            numbers and office hours verified by the department.
          </p>
        </Card>
        <Card>
          <Eyebrow>Support for app users</Eyebrow>
          <p className="text-sm leading-relaxed mt-3">
            Farmers and surveyors using FICO Farm or FICO Field should use the in-app Help section
            first — it works offline. Account issues (sign-in, role or district assignment) are
            handled by your district officer or the state administrator through FICO Command.
          </p>
          <p className="text-muted text-sm mt-3">
            For technical problems, include the date, time and a screenshot. Support staff never
            need your password — never share it with anyone.
          </p>
        </Card>
      </div>
    </div>
  );
}
