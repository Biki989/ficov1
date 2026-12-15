"use client";
/** Public site chrome: top navigation and footer. */
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { Logo, LinkButton } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const LINKS = [
  { href: "/about", label: "About" },
  { href: "/how-it-works", label: "How it works" },
  { href: "/methodology", label: "Methodology" },
  { href: "/statistics", label: "Statistics" },
  { href: "/publications", label: "Publications" },
  { href: "/help", label: "Help" },
  { href: "/contact", label: "Contact" },
];

export default function PublicLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const dashHref = user ? (user.role === "farmer" ? "/farm" : user.role === "field_surveyor" ? "/field" : "/command") : "/login";

  return (
    <div className="min-h-screen bg-white flex flex-col">
      <header className="sticky top-0 bg-white/95 backdrop-blur border-b border-line z-40">
        <div className="max-w-[1360px] mx-auto px-5 md:px-10">
          <div className="flex items-center justify-between py-4">
            <Link href="/" aria-label="FICO home"><Logo className="text-[30px]" /></Link>
            <nav className="hidden md:flex items-center gap-6 text-[13px] font-semibold" aria-label="Public">
              {LINKS.map((l) => (
                <Link key={l.href} href={l.href}
                  className={pathname === l.href ? "text-ink underline underline-offset-4 decoration-lime decoration-2" : "text-muted hover:text-ink"}>
                  {l.label}
                </Link>
              ))}
            </nav>
            <div className="flex items-center gap-2">
              <LinkButton href="/login" variant="outline" className="hidden sm:inline-flex min-h-[40px]">Sign in</LinkButton>
              <LinkButton href={dashHref} variant="lime" className="hidden sm:inline-flex min-h-[40px]">Open FICO</LinkButton>
              <button className="md:hidden p-2" aria-label="Toggle menu" aria-expanded={open}
                onClick={() => setOpen(!open)}>
                <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                  {open ? <path d="M6 6l12 12M18 6L6 18" /> : <path d="M4 7h16M4 12h16M4 17h16" />}
                </svg>
              </button>
            </div>
          </div>
          {open && (
            <nav className="md:hidden pb-4 grid gap-1 text-sm font-semibold" aria-label="Public mobile">
              {LINKS.map((l) => (
                <Link key={l.href} href={l.href} onClick={() => setOpen(false)} className="py-2">{l.label}</Link>
              ))}
              <Link href="/login" onClick={() => setOpen(false)} className="py-2">Sign in</Link>
            </nav>
          )}
        </div>
      </header>
      <main className="flex-1">{children}</main>
      <footer className="border-t border-line mt-16">
        <div className="max-w-[1360px] mx-auto px-5 md:px-10 py-9 grid gap-6 md:grid-cols-4 text-[13px]">
          <div>
            <Logo className="text-[26px]" />
            <p className="text-muted mt-3 max-w-[240px]">Better data. Better fisheries. A scientific survey platform for pond and tank aquaculture in Assam.</p>
          </div>
          <div>
            <p className="font-bold mb-2">Platform</p>
            <ul className="grid gap-1.5 text-muted">
              <li><Link href="/statistics" className="hover:text-ink">Public statistics</Link></li>
              <li><Link href="/publications" className="hover:text-ink">Publications</Link></li>
              <li><Link href="/methodology" className="hover:text-ink">Scientific methodology</Link></li>
            </ul>
          </div>
          <div>
            <p className="font-bold mb-2">About</p>
            <ul className="grid gap-1.5 text-muted">
              <li><Link href="/about" className="hover:text-ink">About FICO</Link></li>
              <li><Link href="/how-it-works" className="hover:text-ink">How it works</Link></li>
              <li><Link href="/contact" className="hover:text-ink">Contact</Link></li>
            </ul>
          </div>
          <div>
            <p className="font-bold mb-2">Trust</p>
            <ul className="grid gap-1.5 text-muted">
              <li><Link href="/privacy" className="hover:text-ink">Privacy policy</Link></li>
              <li><Link href="/accessibility" className="hover:text-ink">Accessibility statement</Link></li>
              <li><Link href="/help" className="hover:text-ink">Help</Link></li>
            </ul>
          </div>
        </div>
        <div className="max-w-[1360px] mx-auto px-5 md:px-10 pb-8 text-[11px] text-muted">
          FICO is a development demonstration for challenge NESFIC-D-32. Figures shown are computed from
          clearly-labelled synthetic demonstration data and are not official statistics of the Government of Assam.
        </div>
      </footer>
    </div>
  );
}
