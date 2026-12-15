import MobileShell from "@/components/MobileShell";

export default function FieldLayout({ children }: { children: React.ReactNode }) {
  return <MobileShell workspace="field">{children}</MobileShell>;
}
