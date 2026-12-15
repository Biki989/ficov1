"use client";
/** Field profile: language, account, sign-out. */
import { useQuery } from "@tanstack/react-query";
import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { Card, Chip, Eyebrow, Field, inputCls } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export default function FieldProfilePage() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const { locale, setLocale, t } = useI18n();
  const me = useQuery({ queryKey: ["me"], queryFn: () => fetchUserInfo(), retry: false });

  async function fetchUserInfo() {
    const { get } = await import("@/lib/api");
    return get<{ role: string; email: string; district_id: string | null }>("/auth/me");
  }

  return (
    <div className="grid gap-4">
      <Card className="!p-5 text-center">
        <div className="w-14 h-14 rounded-full bg-ink text-white grid place-items-center font-bold text-[18px] mx-auto">
          {user?.full_name.split(" ").map((w) => w[0]).slice(0, 2).join("")}
        </div>
        <h1 className="font-display font-bold text-[20px] mt-3">{user?.full_name}</h1>
        <p className="text-muted text-[13px]">{me.data?.email || user?.email}</p>
        <Chip tone="blue" className="mt-2">{(me.data?.role || user?.role || "").replace(/_/g, " ")}</Chip>
      </Card>

      <Card className="!p-5">
        <Eyebrow>{t("language")} / ভাষা</Eyebrow>
        <Field label="Interface language">
          <div className="grid grid-cols-2 gap-2">
            {[["en", "English"], ["as", "অসমীয়া (Assamese)"]].map(([code, label]) => (
              <button key={code} type="button" onClick={() => setLocale(code as "en" | "as")}
                className={`rounded-xl border min-h-[48px] font-semibold text-[14px] ${
                  locale === code ? "bg-ink text-white border-ink" : "border-line bg-white"}`}>
                {label}
              </button>
            ))}
          </div>
        </Field>
        <p className="text-[11px] text-muted">
          Assamese labels use Noto Sans Bengali glyphs verified for render. Survey question text
          follows the published instrument&rsquo;s multilingual labels where provided.
        </p>
      </Card>

      <Card className="!p-5">
        <Eyebrow>Account</Eyebrow>
        <ul className="text-[13px] mt-2 grid gap-1.5 text-muted">
          <li>District scope: {me.data?.district_id?.slice(0, 8) || "state-wide"}</li>
          <li>Offline drafts survive reloads and are removed when you sign out.</li>
          <li>Password changes are done by the administrator or via reset flow.</li>
        </ul>
        <button
          onClick={async () => { await logout(); router.push("/login"); }}
          className="mt-4 w-full inline-flex items-center justify-center gap-2 rounded-lg bg-danger text-white font-bold min-h-[48px]">
          <LogOut size={16} /> Sign out
        </button>
      </Card>
    </div>
  );
}
