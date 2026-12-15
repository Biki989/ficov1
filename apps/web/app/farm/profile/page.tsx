"use client";
/** Farmer profile: language, data-use explanation, sign-out. */
import { LogOut } from "lucide-react";
import { useRouter } from "next/navigation";
import { Card, Chip, Eyebrow, Field } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export default function FarmProfilePage() {
  const { user, logout } = useAuth();
  const router = useRouter();
  const { locale, setLocale } = useI18n();

  return (
    <div className="grid gap-4">
      <Card className="!p-5 text-center">
        <div className="w-14 h-14 rounded-full bg-ink text-white grid place-items-center font-bold text-[18px] mx-auto">
          {user?.full_name.split(" ").map((w) => w[0]).slice(0, 2).join("")}
        </div>
        <h1 className="font-display font-bold text-[20px] mt-3">{user?.full_name}</h1>
        <p className="text-muted text-[13px]">{user?.email}</p>
        <Chip tone="blue" className="mt-2">farmer</Chip>
      </Card>

      <Card className="!p-5">
        <Eyebrow>Language / ভাষা</Eyebrow>
        <Field label="Interface language">
          <div className="grid grid-cols-2 gap-2">
            {[["en", "English"], ["as", "অসমীয়া"]].map(([code, label]) => (
              <button key={code} type="button" onClick={() => setLocale(code as "en" | "as")}
                className={`rounded-xl border min-h-[48px] font-semibold text-[14px] ${
                  locale === code ? "bg-ink text-white border-ink" : "border-line bg-white"}`}>
                {label}
              </button>
            ))}
          </div>
        </Field>
      </Card>

      <Card className="!p-5">
        <Eyebrow>How your data is used</Eyebrow>
        <p className="text-[13px] text-muted mt-2 leading-relaxed">
          Your harvest records are combined with records from hundreds of other sampled ponds to
          estimate fish production for Assam. Your name, phone number and pond location are never
          shown publicly — only combined totals are published. A surveyor may visit to weigh a
          sample of your catch, which keeps the statistics accurate for everyone.
        </p>
        <p className="text-[13px] text-muted mt-2 leading-relaxed">
          Recording harvests is voluntary and takes about thirty seconds per harvest. Corrections
          always go through a person, never silent edits.
        </p>
      </Card>

      <button onClick={async () => { await logout(); router.push("/login"); }}
        className="w-full inline-flex items-center justify-center gap-2 rounded-lg bg-danger text-white font-bold min-h-[48px]">
        <LogOut size={16} /> Sign out
      </button>
    </div>
  );
}
