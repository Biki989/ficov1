/** Formatting helpers — tabular numbers, SI units, dates. */

export function fmtNum(v: number | null | undefined, digits = 0): string {
  if (v === null || v === undefined || !isFinite(v)) return "—";
  return v.toLocaleString("en-IN", {
    minimumFractionDigits: digits,
    maximumFractionDigits: digits,
  });
}

export function fmtKg(kg: number | null | undefined, digits = 0): string {
  if (kg === null || kg === undefined || !isFinite(kg)) return "—";
  if (kg >= 100_000) return `${fmtNum(kg / 1000, digits)} t`;
  return `${fmtNum(kg, digits)} kg`;
}

export function fmtHa(ha: number | null | undefined): string {
  if (ha === null || ha === undefined || !isFinite(ha)) return "—";
  return `${fmtNum(ha, 2)} ha`;
}

export function fmtPct(v: number | null | undefined, digits = 1): string {
  if (v === null || v === undefined || !isFinite(v)) return "—";
  return `${fmtNum(v, digits)}%`;
}

export function fmtDate(iso: string | null | undefined): string {
  if (!iso) return "—";
  const d = new Date(iso.length <= 10 ? `${iso}T00:00:00` : iso);
  if (isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function titleCase(s: string | null | undefined): string {
  if (!s) return "—";
  return s.replace(/_/g, " ").replace(/\b\w/g, (c) => c.toUpperCase());
}

export function uid(): string {
  if (typeof crypto !== "undefined" && "randomUUID" in crypto) {
    return `${Date.now().toString(36)}-${crypto.randomUUID()}`;
  }
  return `${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 12)}`;
}
