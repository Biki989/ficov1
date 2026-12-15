"use client";
/** FICO design-system primitives — tokens from the brand blueprint. */
import clsx from "clsx";
import Link from "next/link";

export function Logo({ light = false, className }: { light?: boolean; className?: string }) {
  return (
    <span className={clsx("font-display font-extrabold tracking-tight leading-none select-none", className)}
      style={{ letterSpacing: "-0.06em" }}>
      fic<span className={light ? "text-ink" : "text-ink"}>o</span>
      <span className="text-lime">.</span>
    </span>
  );
}

export function Eyebrow({ children, className }: { children: React.ReactNode; className?: string }) {
  return (
    <p className={clsx("text-[10px] font-bold tracking-[0.19em] uppercase text-muted", className)}>
      {children}
    </p>
  );
}

export function Card({ children, className, dark = false }: {
  children: React.ReactNode; className?: string; dark?: boolean;
}) {
  return (
    <div className={clsx(
      "rounded-2xl border p-5 min-w-0",
      dark ? "bg-ink text-white border-ink" : "bg-surface border-line",
      className)}>
      {children}
    </div>
  );
}

export function Metric({ label, value, sub, tone = "default" }: {
  label: string; value: React.ReactNode; sub?: React.ReactNode;
  tone?: "default" | "dark" | "lime";
}) {
  return (
    <Card dark={tone === "dark"} className={clsx(tone === "lime" && "bg-lime text-ink border-lime")}>
      <Eyebrow className={tone !== "default" ? "opacity-70" : ""}>{label}</Eyebrow>
      <div className="font-display text-[28px] md:text-[34px] font-bold tracking-tight mt-2 tabular-nums leading-none">
        {value}
      </div>
      {sub && <div className={clsx("mt-2 text-xs", tone === "dark" ? "text-white/60" : "text-muted")}>{sub}</div>}
    </Card>
  );
}

export function Button({ children, variant = "primary", className, ...props }: {
  children: React.ReactNode;
  variant?: "primary" | "lime" | "outline" | "ghost" | "danger";
} & React.ButtonHTMLAttributes<HTMLButtonElement>) {
  return (
    <button
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-lg min-h-[44px] px-4 py-2 font-semibold text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt disabled:opacity-50 disabled:cursor-not-allowed",
        variant === "primary" && "bg-ink text-white hover:bg-ink-soft",
        variant === "lime" && "bg-lime text-ink hover:brightness-95",
        variant === "outline" && "border border-line bg-surface text-ink hover:bg-mist",
        variant === "ghost" && "text-ink hover:bg-mist",
        variant === "danger" && "bg-danger text-white hover:brightness-95",
        className,
      )}
      {...props}
    >
      {children}
    </button>
  );
}

export function LinkButton({ href, children, variant = "primary", className }: {
  href: string; children: React.ReactNode; variant?: "primary" | "lime" | "outline"; className?: string;
}) {
  return (
    <Link href={href} className={clsx(
      "inline-flex items-center justify-center gap-2 rounded-lg min-h-[44px] px-4 py-2 font-semibold text-sm transition-colors focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-cobalt",
      variant === "primary" && "bg-ink text-white hover:bg-ink-soft",
      variant === "lime" && "bg-lime text-ink hover:brightness-95",
      variant === "outline" && "border border-line bg-surface text-ink hover:bg-mist",
      className)}>
      {children}
    </Link>
  );
}

const chipTones: Record<string, string> = {
  green: "bg-[#E5EFEA] text-[#215640]",
  warn: "bg-[#FFF1CE] text-warn",
  blue: "bg-[#E5EDFF] text-[#214AAF]",
  neutral: "bg-mist text-muted",
  danger: "bg-[#F8E3E2] text-danger",
  lime: "bg-lime text-ink",
};

export function Chip({ tone = "neutral", children, className }: {
  tone?: keyof typeof chipTones; children: React.ReactNode; className?: string;
}) {
  return (
    <span className={clsx("inline-block text-[11px] font-bold rounded-full px-2.5 py-1 whitespace-nowrap",
      chipTones[tone], className)}>
      {children}
    </span>
  );
}

export function StatusChip({ status }: { status: string }) {
  const map: Record<string, { tone: keyof typeof chipTones; label: string }> = {
    registered: { tone: "blue", label: "Registered" },
    verified: { tone: "green", label: "Verified" },
    archived: { tone: "neutral", label: "Archived" },
    draft: { tone: "neutral", label: "Draft" },
    approved: { tone: "green", label: "Approved" },
    superseded: { tone: "neutral", label: "Superseded" },
    assigned: { tone: "blue", label: "Assigned" },
    in_progress: { tone: "warn", label: "In progress" },
    submitted: { tone: "warn", label: "Awaiting review" },
    nonresponse: { tone: "danger", label: "Nonresponse" },
    cancelled: { tone: "neutral", label: "Cancelled" },
    open: { tone: "warn", label: "Open" },
    rejected: { tone: "danger", label: "Rejected" },
    clarified: { tone: "blue", label: "Clarified" },
    reopened: { tone: "warn", label: "Reopened" },
    completed: { tone: "green", label: "Completed" },
    failed: { tone: "danger", label: "Failed" },
    pending: { tone: "warn", label: "Pending" },
    running: { tone: "blue", label: "Running" },
    review: { tone: "warn", label: "In review" },
    published: { tone: "green", label: "Published" },
    withdrawn: { tone: "neutral", label: "Withdrawn" },
    frozen: { tone: "green", label: "Frozen" },
    saved_locally: { tone: "warn", label: "Saved locally" },
    pending_upload: { tone: "warn", label: "Pending" },
    uploading: { tone: "blue", label: "Uploading…" },
    synced: { tone: "green", label: "Synced" },
    conflict: { tone: "danger", label: "Conflict" },
  };
  const cfg = map[status] || { tone: "neutral" as const, label: status.replace(/_/g, " ") };
  return <Chip tone={cfg.tone}>{cfg.label}</Chip>;
}

export function Bar({ pct, tone = "green" }: { pct: number; tone?: "green" | "cobalt" | "lime" }) {
  return (
    <div className="h-2 bg-[#E8EEE9] rounded-full overflow-hidden" role="progressbar"
      aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}>
      <div className={clsx("h-full rounded-full",
        tone === "green" && "bg-ok", tone === "cobalt" && "bg-cobalt", tone === "lime" && "bg-lime")}
        style={{ width: `${Math.min(100, Math.max(0, pct))}%` }} />
    </div>
  );
}

export function Table({ head, children, className }: {
  head: React.ReactNode[]; children: React.ReactNode; className?: string;
}) {
  return (
    <div className="overflow-x-auto -mx-1">
      <table className={clsx("w-full border-collapse text-left whitespace-nowrap", className)}>
        <thead>
          <tr>
            {head.map((h, i) => (
              <th key={i} className="text-[11px] uppercase tracking-wider text-muted font-semibold border-b border-line px-3 py-3">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Td({ children, className }: { children: React.ReactNode; className?: string }) {
  return <td className={clsx("px-3 py-3.5 border-b border-[#EEF2EF] text-[13px] tabular-nums", className)}>{children}</td>;
}

export function EmptyState({ title, body, action }: {
  title: string; body: string; action?: React.ReactNode;
}) {
  return (
    <div className="text-center py-14 px-6">
      <div className="w-12 h-12 rounded-full bg-mist mx-auto mb-4 grid place-items-center text-muted" aria-hidden>
        <svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6">
          <circle cx="11" cy="11" r="7" /><path d="m21 21-4.3-4.3" />
        </svg>
      </div>
      <h3 className="font-display font-bold text-lg">{title}</h3>
      <p className="text-muted text-sm mt-1.5 max-w-sm mx-auto">{body}</p>
      {action && <div className="mt-5 flex justify-center">{action}</div>}
    </div>
  );
}

export function ErrorState({ message, retry }: { message: string; retry?: () => void }) {
  return (
    <div role="alert" className="rounded-xl border border-[#F0D9D8] bg-[#FBF1F0] p-5">
      <h3 className="font-bold text-danger text-sm">Something went wrong</h3>
      <p className="text-danger/80 text-sm mt-1">{message}</p>
      {retry && (
        <Button variant="outline" className="mt-3" onClick={retry}>Try again</Button>
      )}
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="py-14 grid place-items-center" role="status" aria-live="polite">
      <div className="w-7 h-7 rounded-full border-[3px] border-line border-t-ink animate-spin" />
      <p className="text-muted text-sm mt-3">{label}</p>
    </div>
  );
}

export function Field({ label, hint, children, required }: {
  label: string; hint?: string; children: React.ReactNode; required?: boolean;
}) {
  return (
    <label className="grid gap-1.5 my-4">
      <span className="text-[13px] font-semibold">
        {label}{required && <span className="text-danger"> *</span>}
      </span>
      {children}
      {hint && <span className="text-xs text-muted">{hint}</span>}
    </label>
  );
}

export const inputCls =
  "w-full min-h-[44px] px-3 py-2 rounded-lg border border-[#BDCEC3] bg-white text-sm focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-1 focus-visible:outline-cobalt";

export function Note({ children }: { children: React.ReactNode }) {
  return (
    <div className="bg-[#E9F0EB] border-l-[3px] border-ok rounded-md px-4 py-3 text-[13px] text-[#345448] leading-relaxed">
      {children}
    </div>
  );
}

export function PageHead({ title, sub, actions }: {
  title: string; sub?: string; actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3 mb-6">
      <div>
        <h1 className="font-display text-[26px] md:text-[32px] font-bold tracking-tight leading-tight">{title}</h1>
        {sub && <p className="text-muted mt-1.5 text-sm max-w-2xl">{sub}</p>}
      </div>
      {actions && <div className="flex gap-2 flex-wrap">{actions}</div>}
    </div>
  );
}
