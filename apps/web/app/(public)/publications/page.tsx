"use client";
import { useQuery } from "@tanstack/react-query";
import { Card, Chip, EmptyState, Eyebrow, Loading, PageHead } from "@/components/ui";
import { get } from "@/lib/api";
import { fmtDate } from "@/lib/format";

type Publication = { id: string; title: string; description: string | null; run_id: string | null; published_at: string | null };

export default function Publications() {
  const { data, isLoading } = useQuery<Publication[]>({
    queryKey: ["public-publications"],
    queryFn: () => get<Publication[]>("/public/publications"),
  });

  return (
    <div className="max-w-[900px] mx-auto px-5 md:px-10 py-12">
      <PageHead title="Publications"
        sub="Reports that completed the draft → review → approval → publication workflow. Approved publications always reference an immutable estimation run." />
      {isLoading ? <Loading /> : !data?.length ? (
        <EmptyState title="No published documents yet"
          body="Once the department approves statistical reports for release, they will be listed and downloadable here." />
      ) : (
        <div className="grid gap-4 mt-2">
          {data.map((p) => (
            <Card key={p.id}>
              <div className="flex items-start justify-between gap-3">
                <div>
                  <h2 className="font-display font-bold text-lg">{p.title}</h2>
                  {p.description && <p className="text-muted text-sm mt-1">{p.description}</p>}
                </div>
                <Chip tone="green">Published</Chip>
              </div>
              <div className="text-xs text-muted mt-3 flex gap-4">
                {p.published_at && <span>Published {fmtDate(p.published_at)}</span>}
                {p.run_id && <span>Estimation run {p.run_id.slice(0, 8)}</span>}
              </div>
            </Card>
          ))}
        </div>
      )}
      <Eyebrow className="mt-10">Publication policy</Eyebrow>
      <p className="text-muted text-sm mt-2 leading-relaxed">
        Publications become public only after independent approval by an officer other than the
        author. Drafts, reviews and approvals are audit-logged. Withdrawn documents disappear from
        this list immediately.
      </p>
    </div>
  );
}
