import Link from "next/link";

export const metadata = { title: "Offline" };

export default function OfflinePage() {
  return (
    <div className="min-h-screen grid place-items-center bg-mist px-6">
      <div className="max-w-sm text-center">
        <div className="w-14 h-14 rounded-full bg-ink text-white grid place-items-center mx-auto font-bold text-[18px]">
          fico<span className="text-lime">.</span>
        </div>
        <h1 className="font-display font-bold text-[24px] mt-5">You&rsquo;re offline</h1>
        <p className="text-muted text-sm mt-2 leading-relaxed">
          The pages you visited before are still available. Field records you save are stored on
          this device and will sync when the connection returns.
        </p>
        <Link href="/" className="mt-6 inline-block rounded-lg bg-lime text-ink font-bold px-5 py-3">
          Try the home page
        </Link>
      </div>
    </div>
  );
}
