import { Suspense } from "react";
import { liveComplete, resolveSource } from "@/lib/data";
import { Nav } from "./nav";

/** The app frame: a left rail on wide screens, a top bar with a menu sheet on phones. */
export async function Shell({ children }: { children: React.ReactNode }) {
  const { source } = await resolveSource();
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[248px_minmax(0,1fr)]">
      <a
        href="#main"
        className="fixed left-3 top-3 z-50 flex min-h-11 -translate-y-[200%] items-center rounded-tag bg-accent px-4 text-accent-ink focus:translate-y-0"
      >
        Skip to content
      </a>
      <Suspense fallback={<div className="h-16 bg-rail lg:h-auto" />}>
        <Nav cookieSource={source} liveAvailable={liveComplete()} />
      </Suspense>
      <main id="main" className="min-w-0 px-4 pb-24 pt-6 sm:px-6 lg:px-10 lg:pt-10">
        <div className="mx-auto w-full max-w-[1360px]">{children}</div>
      </main>
    </div>
  );
}
