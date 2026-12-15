"use client";
/** Mobile workspace shell (FICO Field / FICO Farm): top logo, bottom tab nav. */
import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import { HelpCircle, Home, Map, MapPin, NotebookPen, Radio, User, Waves, type LucideIcon } from "lucide-react";
import { Logo } from "@/components/ui";
import { useAuth, workspaceFor } from "@/lib/auth";
import { useI18n } from "@/lib/i18n";

export type Tab = { href: string; labelKey: string; icon: LucideIcon };

export default function MobileShell({ children, workspace }: {
  children: React.ReactNode;
  workspace: "field" | "farm";
}) {
  const { user, loading, logout } = useAuth();
  const { t } = useI18n();
  const pathname = usePathname();
  const router = useRouter();
  const [online, setOnline] = useState(true);

  useEffect(() => {
    setOnline(navigator.onLine);
    const on = () => setOnline(true);
    const off = () => setOnline(false);
    window.addEventListener("online", on);
    window.addEventListener("offline", off);
    return () => { window.removeEventListener("online", on); window.removeEventListener("offline", off); };
  }, []);

  useEffect(() => {
    if (user && user.role && !pathname.startsWith(workspaceFor(user.role))) {
      router.replace(workspaceFor(user.role));
    }
  }, [user, pathname, router]);

  if (loading) {
    return <div className="min-h-screen grid place-items-center"><div className="w-8 h-8 rounded-full border-[3px] border-line border-t-ink animate-spin" /></div>;
  }
  if (!user) {
    router.replace("/login");
    return null;
  }

  const tabs: Tab[] = workspace === "field"
    ? [
        { href: "/field", labelKey: "home", icon: Home },
        { href: "/field/visits", labelKey: "visits", icon: MapPin },
        { href: "/field/map", labelKey: "map", icon: Map },
        { href: "/field/sync", labelKey: "sync", icon: Radio },
        { href: "/field/profile", labelKey: "profile", icon: User },
      ]
    : [
        { href: "/farm", labelKey: "my_farm", icon: Home },
        { href: "/farm/record", labelKey: "record_harvest", icon: NotebookPen },
        { href: "/farm/history", labelKey: "harvest_history", icon: NotebookPen },
        { href: "/farm/ponds", labelKey: "my_ponds", icon: Waves },
        { href: "/farm/profile", labelKey: "profile", icon: User },
      ];

  return (
    <div className="min-h-screen bg-white flex flex-col">
      <div className="max-w-[520px] w-full mx-auto flex-1 flex flex-col min-h-screen">
        <header className="flex items-center justify-between px-6 pt-6 pb-4 border-b border-line">
          <Link href={workspace === "field" ? "/field" : "/farm"} aria-label="home">
            <Logo className="text-[32px] text-ink" />
          </Link>
          <div className="flex items-center gap-3">
            <span className={clsx("text-[11px] font-bold flex items-center gap-1.5",
              online ? "text-ok" : "text-warn")}>
              <span className={clsx("w-2 h-2 rounded-full", online ? "bg-ok" : "bg-warn")} />
              {online ? "Online" : "Offline"}
            </span>
            <Link href={workspace === "field" ? "/field/profile" : "/farm/profile"} aria-label="profile"
              className="w-9 h-9 rounded-full bg-ink text-white grid place-items-center text-[12px] font-bold">
              {user.full_name.split(" ").map((w) => w[0]).slice(0, 2).join("")}
            </Link>
          </div>
        </header>
        {!online && (
          <p className="bg-[#FFF7E0] text-warn text-xs font-semibold text-center py-2 px-4" role="status">
            {t("offline_notice")}
          </p>
        )}
        <main className="flex-1 px-5 pt-5 pb-28">{children}</main>
        <nav className="fixed bottom-0 inset-x-0 max-w-[520px] mx-auto bg-white border-t border-line flex justify-around px-1 py-2 z-40"
          aria-label="Primary">
          {tabs.map((tab) => {
            const active = pathname === tab.href;
            const Icon = tab.icon;
            return (
              <Link key={tab.href} href={tab.href} aria-current={active ? "page" : undefined}
                className={clsx("flex flex-col items-center gap-1 min-w-[56px] py-1.5 text-[11px] rounded-lg",
                  active ? "text-ink font-bold" : "text-muted")}>
                <Icon size={20} />
                {t(tab.labelKey as "home")}
              </Link>
            );
          })}
        </nav>
      </div>
    </div>
  );
}

export function HelpLink({ workspace }: { workspace: "field" | "farm" }) {
  return (
    <Link href={workspace === "field" ? "/field/profile" : "/farm/profile"}
      className="inline-flex items-center gap-1.5 text-xs text-muted">
      <HelpCircle size={13} /> {workspace === "field" ? "Field guide" : "Help"}
    </Link>
  );
}
