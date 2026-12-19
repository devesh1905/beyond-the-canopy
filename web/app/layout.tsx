import type { Metadata, Viewport } from "next";
import localFont from "next/font/local";
import { Shell } from "@/components/shell/shell";
import "./globals.css";

// Inter and Geist Mono, self-hosted (OFL): this machine cannot reach Google Fonts,
// so next/font/google fails here; next/font/local gives the same CSS variables.
const inter = localFont({
  src: [
    { path: "./fonts/Inter-latin-wght.woff2", weight: "100 900", style: "normal" },
    { path: "./fonts/Inter-latin-wght-italic.woff2", weight: "100 900", style: "italic" },
  ],
  variable: "--font-inter",
  display: "swap",
});
const geistMono = localFont({
  src: [{ path: "./fonts/GeistMono-latin-wght.woff2", weight: "100 900", style: "normal" }],
  variable: "--font-geist-mono",
  display: "swap",
});

export const metadata: Metadata = {
  title: { default: "Beyond the Canopy", template: "%s | Beyond the Canopy" },
  description:
    "Field station dashboard for multimodal biodiversity AI in the Nilgiris: forest audio and camera traps, open-set triage and a review queue.",
};

export const viewport: Viewport = {
  themeColor: "#f5f5f7",
  colorScheme: "light",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${inter.variable} ${geistMono.variable}`}>
      <body>
        <Shell>{children}</Shell>
      </body>
    </html>
  );
}
