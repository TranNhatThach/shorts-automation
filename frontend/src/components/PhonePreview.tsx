import { Film, Play } from "lucide-react";
import { useState } from "react";
import type { SceneDTO } from "../lib/api";

interface Props {
  slug: string;
  channelType: "tech" | "kids";
  channelTag: string;
  scene: SceneDTO | undefined;
  sceneIndex: number;
  totalScenes: number;
  hasRenderedVideo: boolean;
}

export function PhonePreview({
  slug,
  channelType,
  channelTag,
  scene,
  sceneIndex,
  totalScenes,
  hasRenderedVideo,
}: Props) {
  const [mode, setMode] = useState<"scene" | "video">("scene");
  const isKids = channelType === "kids";
  const words = scene?.narration?.trim().split(/\s+/).filter(Boolean) || [];
  const subtitleSnippet = words.slice(0, 7).join(" ");
  const progressPct = totalScenes > 0 ? Math.round(((sceneIndex + 1) / totalScenes) * 100) : 0;

  return (
    <div className="space-y-2.5">
      <div className="flex items-center justify-between gap-2">
        <span className="text-[11px] font-medium uppercase tracking-wider text-zinc-500">
          Monitor 9:16
        </span>

        {hasRenderedVideo && (
          <div className="inline-flex rounded-md bg-zinc-100 dark:bg-white/[0.06] p-0.5 text-[11px] font-medium">
            <button
              type="button"
              onClick={() => setMode("scene")}
              className={`px-2 py-0.5 rounded transition cursor-pointer ${
                mode === "scene"
                  ? "bg-white dark:bg-zinc-800 text-zinc-950 dark:text-zinc-100"
                  : "text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
              }`}
            >
              Cảnh
            </button>
            <button
              type="button"
              onClick={() => setMode("video")}
              className={`px-2 py-0.5 rounded transition cursor-pointer ${
                mode === "video"
                  ? "bg-white dark:bg-zinc-800 text-zinc-950 dark:text-zinc-100"
                  : "text-zinc-500 hover:text-zinc-800 dark:hover:text-zinc-200"
              }`}
            >
              MP4
            </button>
          </div>
        )}
      </div>

      {/* Flat Precision Monitor Frame */}
      <div className="mx-auto w-full max-w-[232px] rounded-lg border border-zinc-200 dark:border-white/[0.1] bg-zinc-950 overflow-hidden">
        <div className="relative aspect-[9/16] w-full flex flex-col justify-between bg-zinc-950">
          {mode === "video" && hasRenderedVideo ? (
            <video
              controls
              preload="metadata"
              src={`/media/${encodeURIComponent(slug)}.mp4`}
              className="w-full h-full object-cover bg-black"
            />
          ) : (
            <>
              <div
                className={`absolute inset-0 ${
                  isKids
                    ? "bg-gradient-to-b from-sky-900 via-indigo-950 to-zinc-950"
                    : "bg-gradient-to-b from-zinc-900 via-[#0d1117] to-zinc-950"
                }`}
              />
              {!isKids && (
                <div
                  className="absolute inset-0 opacity-[0.12]"
                  style={{
                    backgroundImage:
                      "linear-gradient(to right, rgba(255,255,255,0.4) 1px, transparent 1px), linear-gradient(to bottom, rgba(255,255,255,0.4) 1px, transparent 1px)",
                    backgroundSize: "20px 20px",
                  }}
                />
              )}

              <div className="relative z-10 p-2.5 space-y-2">
                <div className="h-[2px] w-full bg-white/20 overflow-hidden">
                  <div className="h-full bg-amber-500 transition-all duration-200" style={{ width: `${progressPct}%` }} />
                </div>
                <div className="flex items-center justify-between">
                  <span className="text-[9px] font-mono font-medium tracking-wider uppercase text-zinc-200 bg-black/50 px-1.5 py-0.5 rounded-sm border border-white/10">
                    {channelTag || (isKids ? "KHÁM PHÁ NHÍ" : "AI & GAME LAB")}
                  </span>
                  <span className="text-[9px] font-mono tabular-nums text-zinc-400">
                    {sceneIndex + 1}/{Math.max(1, totalScenes)}
                  </span>
                </div>
              </div>

              <div className="relative z-10 px-3 text-center space-y-2 my-auto">
                {scene?.label && (
                  <span className="inline-block px-2 py-0.5 rounded-sm bg-amber-500 text-zinc-950 text-[9px] font-bold uppercase tracking-wider">
                    {scene.label}
                  </span>
                )}
                {isKids ? (
                  <div className="rounded-md bg-white/[0.06] border border-white/10 p-2.5 text-zinc-200 space-y-1">
                    <Film className="w-5 h-5 mx-auto text-zinc-400" />
                    <div className="text-[9px] font-mono break-all text-zinc-400">
                      {scene?.image_path || "Chưa gắn ảnh"}
                    </div>
                  </div>
                ) : (
                  <p className="text-[13px] font-semibold text-white leading-snug tracking-tight">
                    {scene?.headline || "Tiêu đề slide"}
                  </p>
                )}
              </div>

              <div className="relative z-10 p-2.5 pb-3.5 text-center space-y-1.5">
                <div className="rounded bg-black/70 px-2 py-1.5 border border-white/10">
                  <p className="text-[10px] font-semibold text-amber-400 leading-snug">
                    {subtitleSnippet || "Phụ đề đồng bộ..."}
                    {words.length > 7 ? "…" : ""}
                  </p>
                </div>
                <div className="flex items-center justify-center gap-1 text-[9px] text-zinc-500 font-mono">
                  <Play className="w-2.5 h-2.5 fill-zinc-500" />
                  <span>1080×1920 · 30fps</span>
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      <p className="text-[11px] font-mono text-center text-zinc-500 tabular-nums">
        {hasRenderedVideo && mode === "video"
          ? `${slug}.mp4`
          : `Cảnh ${sceneIndex + 1} · ~${Math.max(2, Math.round(words.length / 2.6))}s`}
      </p>
    </div>
  );
}
