import type { Metadata, Viewport } from "next";
import { Inter, Manrope, Noto_Sans_Bengali } from "next/font/google";
import "./globals.css";
import { Providers } from "@/components/Providers";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter", display: "swap" });
const manrope = Manrope({ subsets: ["latin"], variable: "--font-manrope", display: "swap" });
const notoBengali = Noto_Sans_Bengali({
  subsets: ["bengali"], variable: "--font-noto-bengali", display: "swap",
});

export const metadata: Metadata = {
  title: { default: "FICO — Better data. Better fisheries.", template: "%s · FICO" },
  description:
    "Fisheries Intelligence, Scientific Survey and Aquaculture Production Estimation Platform for Assam — challenge NESFIC-D-32.",
  manifest: "/manifest.json",
  icons: { icon: "/icon.svg" },
};

export const viewport: Viewport = {
  width: "device-width",
  initialScale: 1,
  themeColor: "#102D27",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body
        className={`${inter.variable} ${manrope.variable} ${notoBengali.variable} font-body text-ink bg-mist antialiased`}
      >
        <Providers>{children}</Providers>
      </body>
    </html>
  );
}
