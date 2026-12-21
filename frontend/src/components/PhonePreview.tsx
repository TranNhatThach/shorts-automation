import { Film, Play, Smartphone } from "lucide-react";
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
    <div className="rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-4 shadow-[0_2px_16px_rgba(0,0,0,0.04)] space-y-3">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-bold flex items-center gap-1.5 text-slate-600 dark:text-slate-300">
          <Smartphone className="w-3.5 h-3.5 text-amber-500" /> Xem trước 9:16
        </span>

        {hasRenderedVideo && (
          <div className="inline-flex rounded-lg bg-slate-100 dark:bg-[#0A1310] p-0.5 text-[11px] font-semibold">
            <button
              type="button"
              onClick={() => setMode("scene")}
              className={`px-2 py-0.5 rounded-md cursor-pointer ${
                mode === "scene"
                  ? "bg-white dark:bg-[#16231F] text-slate-900 dark:text-amber-300 shadow-xs"
                  : "text-slate-500"
              }`}
            >
              Cảnh
            </button>
            <button
              type="button"
              onClick={() => setMode("video")}
              className={`px-2 py-0.5 rounded-md cursor-pointer ${
                mode === "video"
                  ? "bg-white dark:bg-[#16231F] text-slate-900 dark:text-amber-300 shadow-xs"
                  : "text-slate-500"
              }`}
            >
              MP4
            </button>
          </div>
        )}
      </div>

      {/* 9:16 Phone Bezel */}
      <div className="mx-auto w-full max-w-[240px] rounded-[28px] p-2 bg-slate-900 dark:bg-black shadow-xl ring-1 ring-slate-700/60">
        <div className="relative aspect-[9/16] w-full rounded-[20px] overflow-hidden bg-slate-950 flex flex-col justify-between">
          {mode === "video" && hasRenderedVideo ? (
            <video
              controls
              preload="metadata"
              src={`/media/${encodeURIComponent(slug)}.mp4`}
              className="w-full h-full object-cover bg-black"
            />
          ) : (
            <>
              {/* Dynamic Channel Background */}
              <div
                className={`absolute inset-0 ${
                  isKids
                    ? "bg-gradient-to-b from-sky-500 via-indigo-500 to-amber-400"
                    : "bg-gradient-to-b from-[#0a192f] via-[#0d2538] to-[#06121e]"
                }`}
              />
              {!isKids && (
                <div
                  className="absolute inset-0 opacity-20"
                  style={{
                    backgroundImage:
                      "linear-gradient(to right, rgba(56,189,248,0.35) 1px, transparent 1px), linear-gradient(to bottom, rgba(56,189,248,0.35) 1px, transparent 1px)",
                    backgroundSize: "22px 22px",
                  }}
                />
              )}

              {/* Top Story Progress + Channel Tag */}
              <div className="relative z-10 p-3 space-y-2">
                <div className="h-1 w-full rounded-full bg-white/25 overflow-hidden">
                  <div
                    className="h-full bg-amber-400 transition-all duration-300"
                    style={{ width: `${progressPct}%` }}
                  />
                </div>
                <div className="flex items-center justify-between">
                  <span className="px-2 py-0.5 rounded-full text-[9px] font-extrabold tracking-wider uppercase bg-black/45 text-amber-300 backdrop-blur-sm">
                    {channelTag || (isKids ? "KHÁM PHÁ NHÍ" : "AI & GAME LAB")}
                  </span>
                  <span className="text-[9px] font-mono font-bold text-white/80 bg-black/40 px-1.5 py-0.5 rounded-md">
                    {sceneIndex + 1}/{Math.max(1, totalScenes)}
                  </span>
                </div>
              </div>

              {/* Center Visual / Headline */}
              <div className="relative z-10 px-3 text-center space-y-2 my-auto">
                {scene?.label && (
                  <span className="inline-block px-2.5 py-0.5 rounded-full bg-amber-400 text-slate-950 text-[9px] font-extrabold uppercase tracking-wide shadow">
                    {scene.label}
                  </span>
                )}
                {isKids ? (
                  <div className="rounded-2xl bg-white/15 backdrop-blur-md border border-white/25 p-3 text-white space-y-1">
                    <Film className="w-6 h-6 mx-auto text-amber-300" />
                    <div className="text-[10px] font-mono break-all text-white/90">
                      {scene?.image_path || "Chưa gắn ảnh 9:16"}
                    </div>
                  </div>
                ) : (
                  <p className="text-sm font-extrabold text-white leading-snug drop-shadow">
                    {scene?.headline || "Tiêu đề slide"}
                  </p>
                )}
              </div>

              {/* Bottom Karaoke Subtitle Preview */}
              <div className="relative z-10 p-3 pb-4 text-center space-y-1.5">
                <div className="rounded-xl bg-black/55 backdrop-blur-sm px-2.5 py-1.5 border border-white/10">
                  <p className="text-[11px] font-extrabold text-amber-300 leading-snug">
                    {subtitleSnippet || "Phụ đề karaoke đồng bộ..."}
                    {words.length > 7 ? "…" : ""}
                  </p>
                </div>
                <div className="flex items-center justify-center gap-1 text-[9px] text-white/65">
                  <Play className="w-2.5 h-2.5 fill-white/65" /> Mô phỏng bố cục Shorts
                </div>
              </div>
            </>
          )}
        </div>
      </div>

      <p className="text-[11px] text-center text-slate-500 dark:text-slate-400">
        {hasRenderedVideo && mode === "video"
          ? `Đang phát ${slug}.mp4`
          : `Đang xem cảnh ${sceneIndex + 1} · ~${Math.max(2, Math.round(words.length / 2.6))}s`}
      </p>
    </div>
  );
}
