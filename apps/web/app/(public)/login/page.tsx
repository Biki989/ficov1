"use client";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { Button, Card, Eyebrow, Field, Logo, inputCls } from "@/components/ui";
import { useAuth, workspaceFor } from "@/lib/auth";

const DEMO_ACCOUNTS = [
  { role: "Super administrator", email: "admin@fico.demo" },
  { role: "State administrator", email: "state@fico.demo" },
  { role: "District officer (Kamrup)", email: "dofficer.kamrup@fico.demo" },
  { role: "Field surveyor", email: "surveyor1@fico.demo" },
  { role: "Verification officer", email: "verifier@fico.demo" },
  { role: "Statistician", email: "statistician@fico.demo" },
  { role: "Farmer", email: "farmer@fico.demo" },
];
const DEMO_PASSWORD = "FicoDemo2026!";

export default function LoginPage() {
  const { login } = useAuth();
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      const user = await login(email.trim().toLowerCase(), password);
      router.replace(workspaceFor(user.role));
    } catch (err) {
      setError((err as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen grid lg:grid-cols-2">
      <div className="hidden lg:flex bg-ink text-white flex-col justify-between p-10 contour-bg">
        <div><Logo light className="text-[40px] text-white" /></div>
        <div>
          <p className="font-display font-extrabold text-[clamp(30px,3.6vw,48px)] tracking-tight leading-tight">
            Better data. Better fisheries.
          </p>
          <p className="text-white/60 text-sm mt-4 max-w-md leading-relaxed">
            One sign-in for FICO Command, FICO Field and FICO Farm — role-based, district-scoped
            and audited.
          </p>
        </div>
        <div className="text-white/50 text-xs">
          Demonstration environment · synthetic data only · production deployments disable these accounts.
        </div>
      </div>

      <div className="flex items-center justify-center p-6 bg-mist overflow-auto">
        <div className="w-full max-w-[440px]">
          <div className="lg:hidden mb-8"><Logo className="text-[36px]" /></div>
          <Card className="!p-7">
            <Eyebrow>Sign in</Eyebrow>
            <h1 className="font-display font-bold text-[26px] tracking-tight mt-1">Welcome to FICO</h1>
            <form onSubmit={submit} className="mt-4">
              <Field label="Email" required>
                <input className={inputCls} type="email" autoComplete="username" required
                  value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@fico.demo" />
              </Field>
              <Field label="Password" required>
                <input className={inputCls} type="password" autoComplete="current-password" required
                  value={password} onChange={(e) => setPassword(e.target.value)} placeholder="••••••••" />
              </Field>
              {error && (
                <p role="alert" className="text-danger text-sm font-semibold bg-[#FBF1F0] rounded-lg px-3 py-2.5 mb-3">
                  {error}
                </p>
              )}
              <Button type="submit" variant="lime" className="w-full mt-2" disabled={busy}>
                {busy ? "Signing in…" : "Sign in"}
              </Button>
            </form>
            <div className="border-t border-line mt-6 pt-4">
              <p className="text-xs font-bold text-muted uppercase tracking-wider mb-2">
                Demonstration accounts (password: {DEMO_PASSWORD})
              </p>
              <ul className="grid grid-cols-1 sm:grid-cols-2 gap-1.5 text-xs">
                {DEMO_ACCOUNTS.map((a) => (
                  <li key={a.email}>
                    <button type="button"
                      onClick={() => { setEmail(a.email); setPassword(DEMO_PASSWORD); }}
                      className="text-left w-full rounded-md hover:bg-mist px-2 py-1.5 transition-colors">
                      <span className="block font-semibold text-ink">{a.role}</span>
                      <span className="block text-muted">{a.email}</span>
                    </button>
                  </li>
                ))}
              </ul>
            </div>
          </Card>
          <p className="text-muted text-xs mt-4 text-center">
            <a href="/" className="underline">← Back to the public site</a>
          </p>
        </div>
      </div>
    </div>
  );
}
