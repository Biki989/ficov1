"use client";
/** FICO Command shell: collapsible dark sidebar, top bar, role-aware nav. */
import clsx from "clsx";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect, useState } from "react";
import {
  Bell, Database, FileText, FlaskConical, LayoutDashboard, LogOut, Map,
  Menu, PenSquare, Scale, Sprout, Users, Waves, X, Zap,
} from "lucide-react";
import { Logo } from "@/components/ui";
import { useAuth, workspaceFor } from "@/lib/auth";
import { get } from "@/lib/api";

const NAV = [
  { group: "Overview", items: [
    { href: "/command", label: "Dashboard", icon: LayoutDashboard },
    { href: "/command/map", label: "GIS explorer", icon: Map },
  ]},
  { group: "Survey programme", items: [
    { href: "/command/resources", label: "Resource registry", icon: Database },
    { href: "/command/sampling", label: "Sampling Studio", icon: Zap },
    { href: "/command/surveys", label: "Survey operations", icon: PenSquare },
    { href: "/command/questionnaires", label: "Questionnaires", icon: FlaskConical },
  ]},
  { group: "Data quality", items: [
    { href: "/command/harvest", label: "Harvest records", icon: Sprout },
    { href: "/command/verification", label: "Verification centre", icon: Scale },
  ]},
  { group: "Intelligence", items: [
    { href: "/command/analytics", label: "Production analytics", icon: Waves },
    { href: "/command/environment", label: "Environment", icon: Waves },
    { href: "/command/intelligence", label: "FICO Intelligence", icon: Zap },
    { href: "/command/reports", label: "Reports & publications", icon: FileText },
  ]},
  { group: "Administration", items: [
    { href: "/command/admin", label: "Administration", icon: Users },
  ]},
];

export default function CommandShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);

  useEffect(() => {
    if (user && user.role && !["farmer", "public_visitor"].includes(user.role) &&
        !pathname.startsWith(workspaceFor(user.role))) {
      router.replace(workspaceFor(user.role));
      return;
    }
    if (user) {
      get<{ id: string }[]>("/notifications?unread_only=true")
        .then((rows) => setUnread(rows.length))
        .catch(() => setUnread(0));
    }
  }, [user, pathname, router]);

  if (loading) {
    return <div className="min-h-screen grid place-items-center bg-mist">
      <div className="w-8 h-8 rounded-full border-[3px] border-line border-t-ink animate-spin" />
    </div>;
  }
  if (!user) {
    router.replace("/login");
    return null;
  }

  return (
    <div className="min-h-screen bg-mist lg:grid lg:grid-cols-[236px_minmax(0,1fr)]">
      {/* Sidebar */}
      <aside className={clsx(
        "bg-ink text-white lg:sticky lg:top-0 lg:h-screen lg:overflow-auto lg:flex lg:flex-col z-40",
        open ? "fixed inset-0 overflow-auto py-6 px-5" : "hidden lg:flex lg:py-7 lg:px-4")}>
        <div className="flex items-center justify-between lg:px-2.5 mb-2">
          <Link href="/command" aria-label="FICO Command home"><Logo light className="text-[34px] text-white" /></Link>
          <button className="lg:hidden p-2" onClick={() => setOpen(false)} aria-label="Close menu">
            <X size={20} />
          </button>
        </div>
        <p className="text-[10px] font-bold tracking-[0.19em] uppercase text-[#A9BFB1] lg:px-3.5 lg:mb-7 mb-6">
          FICO Command
        </p>
        <nav className="flex-1">
          {NAV.map((group) => (
            <div key={group.group}>
              <p className="text-[10px] tracking-wider text-[#9DB6A8] mx-3 mt-5 mb-2 first:mt-0">{group.group}</p>
              {group.items.map((item) => {
                const active = pathname === item.href ||
                  (item.href !== "/command" && pathname.startsWith(item.href));
                const Icon = item.icon;
                return (
                  <Link key={item.href} href={item.href} onClick={() => setOpen(false)}
                    className={clsx(
                      "flex items-center gap-3 rounded-lg px-3 py-2.5 my-0.5 text-[13px] transition-colors",
                      active ? "bg-lime text-ink font-bold" : "text-[#DCE9E1] hover:bg-[#23463D]")}>
                    <Icon size={17} strokeWidth={1.6} aria-hidden />
                    {item.label}
                  </Link>
                );
              })}
            </div>
          ))}
        </nav>
        <div className="mt-6 lg:px-1">
          <div className="rounded-lg border border-[#49675A] p-3 text-[12px] text-white/80">
            <p className="font-semibold text-white">{user.full_name}</p>
            <p className="mt-0.5">{user.role.replace(/_/g, " ")}</p>
            <button onClick={async () => { await logout(); router.push("/login"); }}
              className="mt-2 inline-flex items-center gap-1.5 text-lime font-semibold">
              <LogOut size={14} /> Sign out
            </button>
          </div>
        </div>
      </aside>

      {/* Main */}
      <div className="min-w-0">
        <header className="h-[64px] bg-surface border-b border-line flex items-center justify-between px-4 md:px-8 sticky top-0 z-30">
          <button className="lg:hidden p-2 -ml-2" onClick={() => setOpen(true)} aria-label="Open menu">
            <Menu size={22} />
          </button>
          <p className="hidden lg:block text-[13px] text-muted">
            Directorate of Fisheries, Assam — demonstration environment
          </p>
          <div className="flex items-center gap-3">
            <Link href="/command" className="relative p-2 text-ink" aria-label={`Notifications (${unread} unread)`}>
              <Bell size={19} />
              {unread > 0 && (
                <span className="absolute -top-0.5 -right-0.5 w-4 h-4 rounded-full bg-danger text-white text-[9px] grid place-items-center font-bold">
                  {unread > 9 ? "9+" : unread}
                </span>
              )}
            </Link>
            <div className="w-9 h-9 rounded-full bg-ink text-white grid place-items-center text-[12px] font-bold" aria-hidden>
              {user.full_name.split(" ").map((w) => w[0]).slice(0, 2).join("")}
            </div>
          </div>
        </header>
        <main className="px-4 md:px-8 py-6 md:py-8 max-w-[1600px]">{children}</main>
        <footer className="px-8 py-6 text-xs text-muted">
          FICO v1.0.0 — demonstration instance on synthetic data · {" "}
          <Link href="/privacy" className="underline">Privacy</Link> · {" "}
          <Link href="/accessibility" className="underline">Accessibility</Link>
        </footer>
      </div>
    </div>
  );
}
