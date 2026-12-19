# Design references: Beyond the Canopy dashboard

The concept is a **daylight field station**: an Apple-like white dashboard for a bioacoustics team in the Nilgiris. Professional and calm, with the forest showing in the details (contour lines, waveform, specimen tags), not in the paint.

## Look

| Item | Choice |
|---|---|
| Background | Page `#f5f5f7`; cards `#ffffff` with a 1px `rgba(0,0,0,.08)` border, soft shadow, 14 to 16px radius; sidebar `#fbfbfd` with a hairline divider |
| Text | Main `#1d1d1f`, secondary `#6e6e73` |
| Accent (focus, active controls, key marks) | Forest green `#0a7d4f`, used sparingly, 2px focus ring |
| Alert (conflicts, implausible, priority) | `#c2410c` |
| Known / Uncertain / Possibly new / Noise | Marks `#1f9d6b` / `#b7791f` / `#8e44ad` / `#6b7280`; chip tints `#e8f6ef` / `#fdf3e1` / `#f4ebf8` / `#f1f2f4` |
| Charts | White paper, grid `#ececf0`, axes `#86868b` |
| Media | Spectrograms and camera frames stay dark, in rounded wells |
| Icons | Only where they aid scanning: one set (Lucide, via Better Icons / Iconify), inline SVG in `currentColor` |
| Font (everything) | One sans family, Apple-like: `-apple-system, BlinkMacSystemFont, "SF Pro Text", "Inter", "Segoe UI Variable", system-ui, sans-serif` (SF Pro on Apple devices, Inter from Google Fonts elsewhere), with `font-feature-settings: "cv11","ss01","ss03"` and tabular figures for numbers. No serif |
| Hierarchy | Large title 600, tracking -0.02em; section heads 600, -0.01em; body 15 to 16px 400; secondary 13px muted. Sentence case. Weights 400 / 500 / 600 only. Scientific names in italic 500 |
| Mono (IDs and coordinates only) | `ui-monospace, "SF Mono", "Geist Mono", Menlo, monospace` |
| Signature touches | Hairline contour lines (`#e5e5ea`) behind page titles, a hairline waveform under each title, specimen-tag cards |
| Motion | Hover glow only. Off for users who prefer reduced motion |

## Components and where to look for references

| Component | Used on | Reference |
|---|---|---|
| Number cards (stat tiles) | Home, every page header row | [Tremor KPI cards](https://blocks.tremor.so), [Magic UI number ticker](https://magicui.design/docs/components/number-ticker) |
| Donut chart + value list | Home | [Tremor donut + list](https://blocks.tremor.so) |
| Map with dots | Home, Trends | [Carto dark-matter tiles](https://carto.com/basemaps), [eBird species maps](https://ebird.org/science/status-and-trends) |
| Score table (targets vs results) | Home | [Linear insights](https://linear.app), [Tremor tables](https://blocks.tremor.so) |
| Filter bar (dropdowns, date picker, slider) | Species Results | [shadcn/ui](https://ui.shadcn.com) select, date picker, slider |
| Data table (clickable rows) | Species Results | [shadcn/ui data table](https://ui.shadcn.com/docs/components/data-table) |
| Specimen tag card | Species Results, Investigate First | Museum herbarium / specimen labels (e.g. [NHM data portal](https://data.nhm.ac.uk)), [Kokonut UI cards](https://kokonutui.com) |
| Confidence bars (top 5 guesses) | Species Results | [Tremor bar list](https://blocks.tremor.so) |
| Audio player + spectrogram | Acoustic Signals | [Xeno-canto](https://xeno-canto.org) recording pages, [Merlin Bird ID](https://merlin.allaboutbirds.org) live spectrogram |
| Waveform strip | Page headers, Acoustic Signals | [Aceternity UI](https://ui.aceternity.com) background patterns, SoundCloud waveform |
| Photo grid with boxes | Camera Traps | [Wildlife Insights](https://www.wildlifeinsights.org), [Zooniverse Snapshot Safari](https://www.zooniverse.org) |
| Burst groups | Camera Traps | Google Photos "stacks" |
| Scatter plot (dot map of groups) | Unknown Clusters | [Embedding Projector](https://projector.tensorflow.org), [Nomic Atlas](https://atlas.nomic.ai) |
| Group card | Unknown Clusters | [Kokonut UI cards](https://kokonutui.com) |
| Line chart over time | Trends | [Tremor area/line charts](https://blocks.tremor.so) |
| Heatmap (species × site, hour × day) | Trends | [Observable Plot cell marks](https://observablehq.com/plot/marks/cell), GitHub contribution graph |
| Warning list ("unusual here") | Trends | [shadcn/ui alert](https://ui.shadcn.com/docs/components/alert) |
| Ranked review cards + priority badge | Investigate First | [Linear triage inbox](https://linear.app), [shadcn/ui badge](https://ui.shadcn.com/docs/components/badge) |
| Confirm / New / Noise buttons | Investigate First | [shadcn/ui button group](https://ui.shadcn.com/docs/components/button) |
| Sidebar menu | All | [shadcn/ui sidebar](https://ui.shadcn.com/docs/components/sidebar) (tinted active item with an accent edge) |
| Status pill (Live / Demo) | All | [Vercel deployment status dot](https://vercel.com) |
| Coloured tags (chips) | All | [shadcn/ui badge](https://ui.shadcn.com/docs/components/badge) |
| Tooltips | All | [Radix tooltip](https://www.radix-ui.com/primitives/docs/components/tooltip) |
| Empty-state message | All | [Kokonut UI empty states](https://kokonutui.com) |
| Glow border on hover | Cards, tags | [Aceternity glowing / spotlight cards](https://ui.aceternity.com), [Magic UI border beam](https://magicui.design) |
| Focus ring + film grain | All | [Magic UI](https://magicui.design) |

## Still to add

| Component | Page | Reference |
|---|---|---|
| Before/after slider (clean vs rain/chainsaw clip) | Acoustic Signals | [Kokonut UI / Aceternity compare slider](https://ui.aceternity.com/components/compare) |
| Base model vs Canopy Analyst bar chart (Adaption) | Home or a new "Analyst" page | [Tremor bar chart](https://blocks.tremor.so) |

## Rules

- No emoji, gradient banners, rainbow chips or identical rounded boxes.
- Hide the Streamlit toolbar (Deploy and menu) and the Plotly chart toolbar.
- Use tabular numbers, and keep labels to one line (cut with "…" if they don't fit).
- Keep the four decision colours distinguishable for colour-blind viewers. Don't use them for anything else.
- Use the specimen-tag card for any single observation.
- Recreate React-library components in plain HTML, CSS and small inline scripts (`app/components.py`, styles in `app/theme.py`). No Node, React, Tailwind or new pip packages.



donut chart: Add the spending-ring component from Kokonut UI to this project with npx shadcn@latest add https://kokonutui.com/r/spending-ring.json, then show me how to use it.

Add the metric-card component from Kokonut UI to this project with npx shadcn@latest add https://kokonutui.com/r/metric-card.json, then show me how to use it.

Add the activity-terrain component from Kokonut UI to this project with npx shadcn@latest add https://kokonutui.com/r/activity-terrain.json, then show me how to use it.

Add the promise-toast component from Kokonut UI to this project with npx shadcn@latest add https://kokonutui.com/r/promise-toast.json, then show me how to use it.

specto: You are given a task to integrate an existing React component in the codebase

The codebase should support:
- shadcn project structure  
- Tailwind CSS
- Typescript

If it doesn't, provide instructions on how to setup project via shadcn CLI, install Tailwind or Typescript.

Determine the default path for components and styles. 
If default path for components is not /components/ui, provide instructions on why it's important to create this folder
Copy-paste this component to /components/ui folder:
```tsx
cosmos-spectrum.tsx
"use client"

import { useEffect, useRef } from "react"

interface CosmicSpectrumProps {
  color?:
    | "original"
    | "blue-pink"
    | "blue-orange"
    | "sunset"
    | "purple"
    | "monochrome"
    | "pink-purple"
    | "blue-black"
    | "beige-black"
  blur?: boolean
}

export function CosmicSpectrum({ color = "original", blur = false }: CosmicSpectrumProps) {
  const containerRef = useRef<HTMLDivElement>(null)

  const colorThemes = {
    original: ["#340B05", "#0358F7", "#5092C7", "#E1ECFE", "#FFD400", "#FA3D1D", "#FD02F5", "#FFC0FD"],
    "blue-pink": ["#1E3A8A", "#3B82F6", "#A855F7", "#EC4899", "#F472B6", "#F9A8D4", "#FBCFE8", "#FDF2F8"],
    "blue-orange": ["#1E40AF", "#3B82F6", "#60A5FA", "#FFFFFF", "#FED7AA", "#FB923C", "#EA580C", "#9A3412"],
    sunset: ["#FEF3C7", "#FCD34D", "#F59E0B", "#D97706", "#B45309", "#92400E", "#78350F", "#451A03"],
    purple: ["#F3E8FF", "#E9D5FF", "#D8B4FE", "#C084FC", "#A855F7", "#9333EA", "#7C3AED", "#6B21B6"],
    monochrome: ["#1A1A1A", "#404040", "#666666", "#999999", "#CCCCCC", "#E5E5E5", "#F5F5F5", "#FFFFFF"],
    "pink-purple": ["#FDF2F8", "#FCE7F3", "#F9A8D4", "#F472B6", "#EC4899", "#BE185D", "#831843", "#500724"],
    "blue-black": ["#000000", "#0F172A", "#1E293B", "#334155", "#475569", "#64748B", "#94A3B8", "#CBD5E1"],
    "beige-black": ["#FEF3C7", "#F59E0B", "#D97706", "#92400E", "#451A03", "#1C1917", "#0C0A09", "#000000"],
  }

  const darkThemes = ["blue-black", "beige-black", "monochrome"]
  const isDarkTheme = darkThemes.includes(color)

  useEffect(() => {
    // Load external scripts
    const loadScript = (src: string) => {
      return new Promise((resolve, reject) => {
        const script = document.createElement("script")
        script.src = src
        script.onload = resolve
        script.onerror = reject
        document.head.appendChild(script)
      })
    }

    const initializeAnimations = async () => {
      try {
        await Promise.all([
          loadScript("https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.2/gsap.min.js"),
          loadScript("https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.2/ScrollTrigger.min.js"),
          loadScript("https://cdnjs.cloudflare.com/ajax/libs/gsap/3.12.2/TextPlugin.min.js"),
        ])

        // Wait a bit for scripts to be ready
        setTimeout(() => {
          if (window.gsap && window.ScrollTrigger) {
            window.gsap.registerPlugin(window.ScrollTrigger)
            setupAnimations()
          }
        }, 100)
      } catch (error) {
        console.error("Failed to load GSAP:", error)
      }
    }

    initializeAnimations()
  }, [])

  const setupAnimations = () => {
    const gsap = window.gsap
    const ScrollTrigger = window.ScrollTrigger

    if (!gsap || !ScrollTrigger) return

    // Hero animations
    const heroTl = gsap.timeline({ delay: 0.5 })

    // Title animation
    const titleChars = document.querySelectorAll(".hero-title .char")
    if (titleChars.length > 0) {
      gsap.set(titleChars, { opacity: 0, filter: "blur(8px)", x: -20 })
      heroTl.to(
        titleChars,
        {
          opacity: 1,
          filter: "blur(0px)",
          x: 0,
          duration: 0.8,
          stagger: 0.03,
          ease: "power2.out",
        },
        0,
      )
    }

    // Nav items animation
    const navItems = document.querySelectorAll(".hero-nav-item")
    navItems.forEach((item) => {
      gsap.set(item, { opacity: 0, y: 30, filter: "blur(8px)" })
      heroTl.to(
        item,
        {
          opacity: 1,
          y: 0,
          filter: "blur(0px)",
          duration: 0.8,
          ease: "power2.out",
        },
        0.4,
      )
    })

    // Text content animation
    const textElements = document.querySelectorAll(".hero-text")
    textElements.forEach((textEl, index) => {
      gsap.set(textEl, { opacity: 0, y: 50, clipPath: "inset(0 0 100% 0)" })
      heroTl.to(
        textEl,
        {
          opacity: 1,
          y: 0,
          clipPath: "inset(0 0 0% 0)",
          duration: 0.8,
          ease: "power2.out",
        },
        0.8 + index * 0.2,
      )
    })

    // Scroll hint animation
    const scrollHintChars = document.querySelectorAll(".scroll-hint .char")
    if (scrollHintChars.length > 0) {
      gsap.set(scrollHintChars, { opacity: 0, filter: "blur(3px)" })
      gsap.to(scrollHintChars, {
        opacity: 1,
        filter: "blur(0px)",
        duration: 0.6,
        stagger: { each: 0.08, repeat: -1, yoyo: true },
        ease: "sine.inOut",
        delay: 1,
      })
    }

    // Scroll-triggered animations
    const tl = gsap.timeline({
      scrollTrigger: {
        trigger: ".animation-section",
        start: "top bottom",
        end: "bottom bottom",
        scrub: 1,
      },
    })

    const wavelengthLabels = document.querySelectorAll(".wavelength-label")
    const mainTitle = document.querySelector(".main-title")

    gsap.set([...wavelengthLabels, mainTitle], { opacity: 0, y: 30, filter: "blur(8px)" })

    tl.to(".svg-container", { opacity: 1, duration: 0.01 }, 0)
      .to(".text-grid", { opacity: 1, duration: 0.01 }, 0)
      .to(".main-title", { opacity: 1, duration: 0.01 }, 0)
      .to(
        ".svg-container",
        {
          transform: "scaleY(0.05) translateY(-30px)",
          duration: 0.3,
          ease: "power2.out",
        },
        0,
      )
      .to(
        ".svg-container",
        {
          transform: "scaleY(1) translateY(0px)",
          duration: 1.2,
          ease: "power2.out",
        },
        0.3,
      )
      .to(
        ".nav-bottom-left, .nav-bottom-right, .nav-bottom-center",
        {
          opacity: 0,
          duration: 0.6,
          ease: "power2.out",
        },
        0.2,
      )
      .to(
        [...wavelengthLabels, mainTitle],
        {
          duration: 0.8,
          y: 0,
          opacity: 1,
          filter: "blur(0px)",
          stagger: 0.08,
          ease: "power2.out",
        },
        0.9,
      )
      .to(".level-5", { y: "-25vh", duration: 0.8, ease: "power2.out" }, 0.9)
      .to(".level-4", { y: "-20vh", duration: 0.8, ease: "power2.out" }, 0.9)
      .to(".level-3", { y: "-15vh", duration: 0.8, ease: "power2.out" }, 0.9)
      .to(".level-2", { y: "-10vh", duration: 0.8, ease: "power2.out" }, 0.9)
      .to(".level-1", { y: "-5vh", duration: 0.8, ease: "power2.out" }, 0.9)

    // Refresh on resize
    window.addEventListener("resize", () => ScrollTrigger.refresh())
  }

  const splitText = (text: string, className = "") => {
    return text.split("").map((char, index) => (
      <span key={index} className={`char ${className}`}>
        {char === " " ? "\u00A0" : char}
      </span>
    ))
  }

  const currentColors = colorThemes[color]

  return (
    <div ref={containerRef} className="relative min-h-screen overflow-x-hidden">
      {/* Gradient Overlay */}
      <div
        className="gradient-overlay fixed top-20 left-0 w-screen h-screen pointer-events-none z-[5] opacity-0 transition-opacity duration-600"
        style={{ filter: "blur(60px)" }}
      />
 

      {/* Hero Section */}
      <section className="h-screen w-full p-8 flex flex-col justify-center relative">
           <h1 className="text-center text-7xl font-bold tracking-tighter transition-colors duration-300">
          {splitText("Cosmos Spectrum")}
        </h1>
      </section>

       <div className="nav-bottom-center fixed bottom-8 left-1/2 transform -translate-x-1/2 z-[1000] pointer-events-auto text-xs uppercase tracking-wide transition-colors duration-300 scroll-hint">
            {splitText("Scroll to explore")}
          </div>
      <div className="h-[50vh]" />

      {/* Animation Section */}
      <div className="animation-section h-screen relative">
        <div className="fixed bottom-0 left-0 right-0 h-screen pointer-events-none z-10">
          {/* SVG Container */}
          <div
            className="svg-container absolute bottom-0 left-0 right-0 h-screen opacity-0 z-[15]"
            style={{
              transformOrigin: "bottom",
              transform: "scaleY(0.05) translateY(100vh)",
              willChange: "transform, opacity, filter",
            }}
          >
            <svg className="w-full h-full" viewBox="0 0 1567 584" preserveAspectRatio="none" fill="none">
              <g clipPath="url(#clip)" filter={blur ? "url(#blur)" : undefined}>
                <path d="M1219 584H1393V184H1219V584Z" fill="url(#grad0)" />
                <path d="M1045 584H1219V104H1045V584Z" fill="url(#grad1)" />
                <path d="M348 584H174L174 184H348L348 584Z" fill="url(#grad2)" />
                <path d="M522 584H348L348 104H522L522 584Z" fill="url(#grad3)" />
                <path d="M697 584H522L522 54H697L697 584Z" fill="url(#grad4)" />
                <path d="M870 584H1045V54H870V584Z" fill="url(#grad5)" />
                <path d="M870 584H697L697 0H870L870 584Z" fill="url(#grad6)" />
                <path d="M174 585H0.000183105L-3.75875e-06 295H174L174 585Z" fill="url(#grad7)" />
                <path d="M1393 584H1567V294H1393V584Z" fill="url(#grad8)" />
              </g>
              <defs>
                <filter
                  id="blur"
                  x="-30"
                  y="-30"
                  width="1627"
                  height="644"
                  filterUnits="userSpaceOnUse"
                  colorInterpolationFilters="sRGB"
                >
                  <feFlood floodOpacity="0" result="BackgroundImageFix" />
                  <feBlend mode="normal" in="SourceGraphic" in2="BackgroundImageFix" result="shape" />
                  <feGaussianBlur stdDeviation="15" result="effect1_foregroundBlur" />
                </filter>
                {Array.from({ length: 9 }, (_, i) => (
                  <linearGradient
                    key={i}
                    id={`grad${i}`}
                    x1="50%"
                    y1="100%"
                    x2="50%"
                    y2="0%"
                    gradientUnits="userSpaceOnUse"
                  >
                    <stop stopColor={currentColors[0]} />
                    <stop offset="0.182709" stopColor={currentColors[1]} />
                    <stop offset="0.283673" stopColor={currentColors[2]} />
                    <stop offset="0.413484" stopColor={currentColors[3]} />
                    <stop offset="0.586565" stopColor={currentColors[4]} />
                    <stop offset="0.682722" stopColor={currentColors[5]} />
                    <stop offset="0.802892" stopColor={currentColors[6]} />
                    <stop offset="1" stopColor={currentColors[7]} stopOpacity="0" />
                  </linearGradient>
                ))}
                <clipPath id="clip">
                  <rect width="1567" height="584" fill="white" />
                </clipPath>
              </defs>
            </svg>
          </div>

          {/* Main Title */}
          <div
            className="main-title absolute bottom-1/2 left-1/2 transform translate-x-[-50%] translate-y-1/2 text-center text-xs leading-relaxed z-20 opacity-0 transition-colors duration-300"
            style={{ color: isDarkTheme ? "#ffffff" : "#333" }}
          >
            Where Design Becomes Communication
            <br />
            Across the World
          </div>
        </div>
      </div>

      {/* Mobile Styles */}
      <style jsx>{`
        @media (max-width: 768px) {
          .hero-title {
            font-size: 12vw !important;
            margin-top: 2rem !important;
          }
          .hero-content {
            flex-direction: column !important;
            gap: 1.5rem !important;
            margin-top: 2rem !important;
          }
          .hero-text-content {
            flex-direction: column !important;
            gap: 1.5rem !important;
          }
          .hero-text {
            width: 100% !important;
            font-size: 10px !important;
          }
        }
      `}</style>
    </div>
  )
}


demo.tsx
import { CosmicSpectrum } from "@/components/ui/cosmos-spectrum";

export default function DemoOne() {
  return (
    <div className="">
     <CosmicSpectrum color="original" blur />
    </div>
  )
} 
```

bar chart: You are given a task to integrate an existing React component in the codebase

The codebase should support:
- shadcn project structure  
- Tailwind CSS
- Typescript

If it doesn't, provide instructions on how to setup project via shadcn CLI, install Tailwind or Typescript.

Determine the default path for components and styles. 
If default path for components is not /components/ui, provide instructions on why it's important to create this folder
Copy-paste this component to /components/ui folder:
```tsx
hover-trace-bar-chart.tsx
"use client";

import {
  Bar,
  BarChart,
  Rectangle,
  ReferenceLine,
  Tooltip,
  XAxis,
  type BarShapeProps,
  type CartesianViewBox,
} from "recharts";
import {
  type ChartConfig,
  ChartContainer,
} from "@/components/ui/hover-trace-bar-chart-utils/recharts-chart";
import { useMotionValueEvent, useSpring } from "motion/react";
import NumberFlow from "@number-flow/react";
import * as React from "react";

const CHART_MARGIN = 38;

const chartData = [
  { month: "January", desktop: 342 },
  { month: "February", desktop: 676 },
  { month: "March", desktop: 512 },
  { month: "April", desktop: 629 },
  { month: "May", desktop: 458 },
  { month: "June", desktop: 781 },
  { month: "July", desktop: 394 },
  { month: "August", desktop: 924 },
  { month: "September", desktop: 647 },
  { month: "October", desktop: 532 },
  { month: "November", desktop: 803 },
  { month: "December", desktop: 271 },
  { month: "January", desktop: 342 },
  { month: "February", desktop: 876 },
  { month: "March", desktop: 512 },
  { month: "April", desktop: 629 },
];

const chartConfig = {
  desktop: {
    label: "Desktop",
    colors: {
      light: ["#18181b"],
      dark: ["#fafafa"],
    },
  },
} satisfies ChartConfig;

export function EvilHoverTraceBarChart() {
  const [activeIndex, setActiveIndex] = React.useState<number | null>(null);

  const maxData = React.useMemo(
    () =>
      chartData.reduce(
        (max, item, index) =>
          item.desktop > max.value
            ? { index, month: item.month, value: item.desktop }
            : max,
        { index: 0, month: chartData[0].month, value: chartData[0].desktop },
      ),
    [],
  );

  const selectedData =
    activeIndex != null && chartData[activeIndex]
      ? {
          index: activeIndex,
          month: chartData[activeIndex].month,
          value: chartData[activeIndex].desktop,
        }
      : maxData;

  const valueSpring = useSpring(selectedData.value, {
    stiffness: 110,
    damping: 20,
  });
  const [springValue, setSpringValue] = React.useState(selectedData.value);

  const handleBarHover = React.useCallback(
    (index: number) => {
      setActiveIndex(index);
      valueSpring.set(chartData[index]?.desktop ?? maxData.value);
    },
    [maxData.value, valueSpring],
  );

  useMotionValueEvent(valueSpring, "change", (latest) => {
    setSpringValue(Math.round(latest));
  });

  return (
    <div className="flex h-full flex-col p-4">
      <div className="mb-4 flex items-end justify-between">
        <div className="space-y-1">
          <p className="text-muted-foreground font-mono text-xs">
            {"[desktop] Value"}
          </p>
          <p className="text-primary font-mono text-3xl tracking-tighter">
            <NumberFlow
              value={selectedData.value}
              format={{
                style: "currency",
                currency: "USD",
                currencyDisplay: "narrowSymbol",
              }}
            />
          </p>
        </div>

        <div className="space-y-1 text-right">
          <p className="text-muted-foreground font-mono text-[10px]">
            {"[month]"}
          </p>
          <p className="text-primary font-mono text-xs">{selectedData.month}</p>
        </div>
      </div>

      <ChartContainer config={chartConfig}>
        <BarChart
          accessibilityLayer
          data={chartData}
          margin={{ left: CHART_MARGIN }}
          onMouseMove={(state) => {
            if (state?.activeTooltipIndex != null) {
              handleBarHover(Number(state.activeTooltipIndex));
            }
          }}
          onMouseLeave={() => {
            setActiveIndex(null);
            valueSpring.set(maxData.value);
          }}
        >
          <XAxis
            dataKey="month"
            tickLine={false}
            tickMargin={10}
            axisLine={false}
            tickFormatter={(value: string) => value.slice(0, 3)}
          />

          <Tooltip cursor={false} content={() => null} />

          <Bar
            dataKey="desktop"
            fill="var(--color-desktop-0)"
            radius={4}
            shape={(props: BarShapeProps) => (
              <HoverTraceBarShape
                {...props}
                highlightedIndex={selectedData.index}
              />
            )}
            activeBar={(props: BarShapeProps) => (
              <HoverTraceBarShape
                {...props}
                highlightedIndex={selectedData.index}
              />
            )}
          />

          <ReferenceLine
            y={springValue}
            stroke="var(--foreground)"
            strokeDasharray="3 3"
            label={<HoverTraceLabel value={selectedData.value} />}
          />
        </BarChart>
      </ChartContainer>
    </div>
  );
}

interface HoverTraceLabelProps {
  viewBox?: CartesianViewBox;
  value: number;
}

const HoverTraceLabel = ({ viewBox, value }: HoverTraceLabelProps) => {
  const x = viewBox?.x ?? 0;
  const y = viewBox?.y ?? 0;
  const formattedValue = value.toLocaleString();
  const width = formattedValue.length * 8 + 12;

  return (
    <>
      <rect
        x={x - CHART_MARGIN}
        y={y - 9}
        width={width}
        height={18}
        fill="var(--foreground)"
        rx={4}
      />
      <text
        className="font-mono text-[11px]"
        fontWeight={600}
        x={x - CHART_MARGIN + 7}
        y={y + 4}
        fill="var(--background)"
      >
        {formattedValue}
      </text>
      <ellipse cx={"99.5%"} cy={y} rx={3} ry={3} fill="var(--foreground)" />
    </>
  );
};

type HoverTraceBarShapeProps = BarShapeProps & {
  highlightedIndex: number;
};

const HoverTraceBarShape = (props: HoverTraceBarShapeProps) => {
  const { x, y, width, height, fill, index, isActive, highlightedIndex } =
    props;

  const fillOpacity = isActive || index === highlightedIndex ? 1 : 0.2;

  return (
    <g>
      <Rectangle {...props} fill="transparent" pointerEvents="all" />
      <Rectangle
        x={x}
        y={y}
        width={width}
        height={height}
        radius={4}
        fill={fill}
        fillOpacity={fillOpacity}
        stroke={isActive ? "var(--foreground)" : undefined}
        strokeOpacity={isActive ? 0.35 : undefined}
        strokeWidth={isActive ? 1 : undefined}
        className="transition-opacity duration-200"
      />
    </g>
  );
};

export default EvilHoverTraceBarChart;


demo.tsx
import EvilHoverTraceBarChart from "@/components/ui/hover-trace-bar-chart";

export default function HoverTraceBarChartDemo() {
  return (
    <div className="w-full h-screen flex items-center justify-center bg-background p-8">
      <div className="w-full max-w-xl h-96">
        <EvilHoverTraceBarChart />
      </div>
    </div>
  );
}

```

Install NPM dependencies:
```bash
motion, recharts, @number-flow/react
```

## How the React prompts were ported

The app is Streamlit (Python), so none of the prompts above was installed with `npx shadcn`: there is no React or Tailwind build in this project, and adding one would mean a separate frontend. Each component was rebuilt from its Kokonut UI source (or the prompt's code) as plain HTML, SVG or canvas plus a small inline script, in our palette and type. All of it lives in `app/components.py`; the shared CSS is injected by `apply_theme()` in `app/theme.py`. Streamlit's `st.html` strips inline `<svg>` and `<canvas>`, so the charts build those elements in their script.

| Prompt | Python function | Page | Port |
|---|---|---|---|
| Kokonut spending-ring | `spending_ring(rows, title, unit)` | Home, decision buckets | Full: drag or flick to spin, tap or arrow keys to select, centre readout, 44px legend buttons. Kept as a ring at the user's request, although parts of a whole read better as a bar |
| Kokonut metric-card | `metric_cards(cards)` | Every page, top row | Static: one panel with hairline dividers, rolling digits on arrival, optional sparkline or bucket bar. No hover readout on the sparkline |
| Kokonut activity-terrain | `activity_terrain(counts, end_date, title, unit)` | Trends and Ecology | Full: flat calendar and tilted terrain views, drag to turn, hover or arrow keys to read a day |
| Kokonut promise-toast | `queue_toast(title, body)` + `show_pending_toast()` | Investigate First (Confirm, Mark as new, Mark as noise) | Approximated: success state only, shown after the label is saved to `feedback.csv`; no loading or error state, no undo |
| CosmicSpectrum | `spectrum_svg()` | Home header accent | Approximated: still, stepped columns in our greens at low opacity that rise once on load; nothing moves under reduced motion |
| hover-trace-bar-chart | `hover_bar_chart(items, value_label, fmt, max_value, note)` | Home (evaluation scores), Acoustic Signals and Camera Traps (stress test) | Full: hovered or focused bar stays lit, a dashed line marks its value, arrow keys step through bars |

Colour and type follow the Look table (white Apple-like theme): one sans stack (SF Pro on Apple devices, Inter elsewhere), with mono kept for IDs and coordinates.
