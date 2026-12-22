"use client";

import { AudioLines, Camera, Flag, Ghost, Menu, Orbit, Rows3, TrendingUp, Trees, X } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useEffect, useState, useTransition } from "react";
import type { Source } from "@/lib/types";
import { cn } from "@/lib/utils";

export const NAV = [
  { href: "/", label: "Overview", icon: Trees },
  { href: "/species", label: "Species results", icon: Rows3 },
  { href: "/acoustic", label: "Acoustic signals", icon: AudioLines },
  { href: "/camera", label: "Camera traps", icon: Camera },
  { href: "/clusters", label: "Unknown clusters", icon: Orbit },
  { href: "/trends", label: "Trends and ecology", icon: TrendingUp },
  { href: "/ghost", label: "Ghost population", icon: Ghost },
  { href: "/investigate", label: "Investigate first", icon: Flag },
] as const;

const COOKIE = "canopy-src";
const setCookie = (s: Source) => {
  document.cookie = `${COOKIE}=${s}; path=/; max-age=31536000; samesite=lax`;
};

export function Nav({ cookieSource, liveAvailable }: { cookieSource: Source; liveAvailable: boolean }) {
  const pathname = usePathname();
  const params = useSearchParams();
  const router = useRouter();
  const [open, setOpen] = useState(false);
  const [pending, startTransition] = useTransition();
  const q = params.get("src");
  const fromQuery: Source | null = q === "mock" || q === "live" ? q : null;
  const wanted = fromQuery ?? cookieSource;
  const source: Source = wanted === "live" && !liveAvailable ? "mock" : wanted;

  // A ?src= link sticks for the rest of the visit.
  useEffect(() => {
    if (fromQuery && fromQuery !== cookieSource) setCookie(fromQuery);
  }, [fromQuery, cookieSource]);

  useEffect(() => setOpen(false), [pathname]);

  const choose = (s: Source) => {
    if (s === source) return;
    setCookie(s);
    startTransition(() => {
      if (fromQuery) router.replace(pathname);
      router.refresh();
    });
  };

  const links = (
    <ul className="flex flex-col gap-1">
      {NAV.map(({ href, label, icon: Icon }) => {
        const active = href === "/" ? pathname === "/" : pathname.startsWith(href);
        return (
          <li key={href}>
            <Link
              href={href}
              aria-current={active ? "page" : undefined}
              className={cn(
                "flex min-h-11 items-center gap-3 rounded-tag px-3 text-[15px] transition-colors",
                active ? "bg-accent-wash text-ink" : "text-muted hover:bg-panel hover:text-ink",
              )}
            >
              <Icon aria-hidden className={cn("size-[18px] shrink-0", active ? "text-accent" : "text-muted")} strokeWidth={1.75} />
              <span className="truncate">{label}</span>
            </Link>
          </li>
        );
      })}
    </ul>
  );

  const toggle = (
    <fieldset className="mt-auto border-t border-rule pt-5">
      <legend className="mb-2 text-sm text-muted">Data source</legend>
      <div className="grid grid-cols-2 gap-1 rounded-panel border border-edge p-1">
        {(["live", "mock"] as const).map((s) => {
          const disabled = s === "live" && !liveAvailable;
          return (
            <button
              key={s}
              type="button"
              aria-pressed={source === s}
              disabled={disabled}
              onClick={() => choose(s)}
              className={cn(
                "min-h-11 rounded-[6px] text-sm font-medium transition-colors disabled:opacity-50",
                source === s ? "bg-ink text-white" : "text-muted hover:text-ink",
              )}
            >
              {s === "live" ? "Live" : "Mock"}
            </button>
          );
        })}
      </div>
      <p className="mt-2 text-[13px] leading-snug text-muted" role="status">
        {pending
          ? "Loading the other folder"
          : source === "live"
            ? "Pipeline outputs from the last run"
            : liveAvailable
              ? "Demo data with coordinates and audio"
              : "Live files are missing, so demo data is shown"}
      </p>
    </fieldset>
  );

  return (
    <>
      {/* Phones and tablets: a top bar and a sheet. */}
      <header className="max-lg:sticky top-0 z-40 flex h-16 items-center justify-between border-b border-rule bg-rail px-4 lg:hidden">
        <Link href="/" className="flex min-h-11 items-center font-display text-lg text-ink">
          Beyond the Canopy
        </Link>
        <button
          type="button"
          aria-expanded={open}
          aria-controls="nav-sheet"
          onClick={() => setOpen((o) => !o)}
          className="flex min-h-11 items-center gap-2 rounded-tag border border-edge px-3 text-sm text-ink"
        >
          {open ? <X aria-hidden className="size-4" /> : <Menu aria-hidden className="size-4" />}
          {open ? "Close" : "Menu"}
        </button>
      </header>
      {open && (
        <nav
          id="nav-sheet"
          aria-label="Pages"
          className="fixed inset-x-0 bottom-0 top-16 z-40 flex flex-col overflow-y-auto bg-rail px-4 pb-6 pt-4 lg:hidden"
        >
          {links}
          <div className="mt-6">{toggle}</div>
        </nav>
      )}

      {/* Desktop rail. */}
      <aside className="top-0 hidden h-dvh lg:sticky flex-col border-r border-rule bg-rail px-4 py-7 lg:flex">
        <Link href="/" className="mb-8 block px-3">
          <span className="block font-display text-[22px] leading-tight text-ink">Beyond the Canopy</span>
          <span className="mt-1 block text-[13px] text-muted">Nilgiris field station</span>
        </Link>
        <nav aria-label="Pages">{links}</nav>
        {toggle}
      </aside>
    </>
  );
}
