# DESIGN.md — Shorts Automation Studio (Precision Studio System)

Inspired by **Linear**, **Vercel**, **ElevenLabs Studio**, **Descript**, and **Runway**.

## Strict Rules
1. **Neutrals:** Pure `zinc` scale only (`#0A0A0B` canvas / `#111113` surface / `#18181B` hover in Dark; `#FAFAFA` / `#FFFFFF` / `#F4F4F5` in Light). Never use green/slate tinted dark backgrounds or decorative radial gradient blobs.
2. **Elevation:** Flat hairline design. Separate panes and rows with `1px` translucent borders (`border-zinc-200 dark:border-white/[0.08]`) and `divide-y`. Avoid heavy drop shadows.
3. **Border Radius:** Tight and sharp (`rounded-md` = 6px, `rounded-lg` = 8px). Never use `rounded-2xl` or `rounded-3xl` on layout containers.
4. **Color Restraint:** Monochrome primary buttons (`zinc-100`/`zinc-950` in Dark, `zinc-900`/`white` in Light). Single accent (`amber-500`) reserved exclusively for active indicators, focus rings, and live status dots.
5. **Typography:** `Inter` / `Plus Jakarta Sans` with `tracking-tight` for headings; `JetBrains Mono` + `tabular-nums` for slugs, counts, durations, sizes, and logs. Small metadata uses `text-[11px] uppercase tracking-wider`.
6. **Layout:** Full-viewport 3-pane App Shell (`228px` Left Sidebar + Flexible Center Workspace + `320px` Contextual Right Inspector).
