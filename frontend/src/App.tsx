import { Clock, ExternalLink, Film, LayoutGrid, Layers, List, Play, Plus, RefreshCw, Search } from "lucide-react";
import { useCallback, useEffect, useRef, useState } from "react";
import { CreateEpisodeModal } from "./components/CreateEpisodeModal";
import { KpiRibbon } from "./components/KpiRibbon";
import { MediaGallery } from "./components/MediaGallery";
import { SidebarCompanion } from "./components/SidebarCompanion";
import { StoryboardEditor } from "./components/StoryboardEditor";
import { ThemeToggle } from "./components/ThemeToggle";
import { api, type EpisodeDetail, type EpisodeSummary, type JobDTO, type OutputMedia, type SystemStatus } from "./lib/api";

const STATUS_CHIPS = ["all", "draft", "ready", "rendered", "published", "failed"] as const;

function safeExternalUrl(raw: string): string | null {
  try {
    const parsed = new URL(raw);
    return parsed.protocol === "https:" || parsed.protocol === "http:" ? parsed.toString() : null;
  } catch {
    return null;
  }
}

export function App() {
  const [view, setView] = useState<"episodes" | "editor" | "gallery">("episodes");
  const [channelFilter, setChannelFilter] = useState<"all" | "tech" | "kids">("all");
  const [statusFilter, setStatusFilter] = useState<(typeof STATUS_CHIPS)[number]>("all");
  const [layoutMode, setLayoutMode] = useState<"list" | "grid">("list");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [episodes, setEpisodes] = useState<EpisodeSummary[]>([]);
  const [selected, setSelected] = useState<EpisodeDetail | null>(null);
  const [outputs, setOutputs] = useState<OutputMedia[]>([]);
  const [jobs, setJobs] = useState<JobDTO[]>([]);
  const [loading, setLoading] = useState(true);
  const [createOpen, setCreateOpen] = useState(false);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const searchRef = useRef<HTMLInputElement>(null);
  const prevActiveCountRef = useRef(0);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg((cur) => (cur === msg ? null : cur)), 3400);
  }, []);

  const refreshAll = useCallback(async (): Promise<boolean> => {
    try {
      const [st, eps, outs, jbs] = await Promise.all([
        api.status(),
        api.episodes({ channel_type: channelFilter, q: search }),
        api.outputs(),
        api.jobs(),
      ]);
      setStatus(st);
      setEpisodes(eps);
      setOutputs(outs.outputs);
      setJobs(jbs);
      return true;
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Lỗi tải dữ liệu");
      return false;
    } finally {
      setLoading(false);
    }
  }, [channelFilter, search, showToast]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  // Keyboard shortcut Ctrl+K / Cmd+K to focus search
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setView("episodes");
        setTimeout(() => searchRef.current?.focus(), 40);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  // Poll jobs (skip when tab is hidden) & auto-refresh when a running job finishes
  useEffect(() => {
    const id = setInterval(() => {
      if (document.hidden) return;
      api
        .jobs()
        .then((nextJobs) => {
          setJobs(nextJobs);
          const activeNow = nextJobs.filter((j) => j.status === "running" || j.status === "queued").length;
          if (prevActiveCountRef.current > 0 && activeNow < prevActiveCountRef.current) {
            refreshAll();
          }
          prevActiveCountRef.current = activeNow;
        })
        .catch(() => {});
    }, 3500);
    return () => clearInterval(id);
  }, [refreshAll]);

  const openEditor = async (slug: string) => {
    try {
      const detail = await api.episodeDetail(slug);
      setSelected(detail);
      setView("editor");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Không mở được tập");
    }
  };

  const handleCreateEpisode = async (payload: {
    slug: string;
    channel_type: "tech" | "kids";
    title: string;
    voice: string;
  }) => {
    const isKids = payload.channel_type === "kids";
    const created = await api.createEpisode({
      slug: payload.slug,
      channel_type: payload.channel_type,
      title: payload.title,
      description: "",
      channel_tag: isKids ? "KHÁM PHÁ NHÍ" : "AI & GAME LAB",
      voice: payload.voice,
      tempo: isKids ? 1.02 : 1.05,
      scenes: [
        {
          position: 0,
          scene_type: isKids ? "cartoon" : "intro",
          label: "MỞ ĐẦU",
          headline: "TIÊU ĐỀ NỔI BẬT",
          narration: "Lời thoại mở đầu thu hút trong 3 giây đầu tiên!",
          image_path: isKids ? `assets/${payload.slug}/scene_01.png` : "",
          extra_json: {},
        },
      ],
    });
    showToast(`Đã tạo tập ${created.slug}`);
    setSelected(created);
    setView("editor");
    await refreshAll();
  };

  const visibleEpisodes = episodes.filter((ep) => statusFilter === "all" || ep.status === statusFilter);

  return (
    <div className="min-h-screen studio-ambient">
      {/* Sticky Glass Topbar */}
      <header className="sticky top-0 z-30 border-b border-slate-200/70 dark:border-[#1E2F29]/90 bg-[#F6F8FA]/80 dark:bg-[#090F0D]/80 backdrop-blur-xl">
        <div className="max-w-[1400px] mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-3">
          <div className="flex items-center gap-3 min-w-0">
            <div className="w-9 h-9 rounded-xl bg-amber-400 text-slate-950 grid place-items-center shadow-[0_0_20px_rgba(245,158,11,0.35)] shrink-0">
              <Play className="w-4 h-4 fill-slate-950 ml-0.5" />
            </div>
            <div className="min-w-0">
              <h1 className="text-sm sm:text-base font-extrabold tracking-tight truncate">
                Shorts Automation Studio
              </h1>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 font-mono truncate hidden sm:block">
                v3 UI · VieNeu-TTS 48kHz · SQLite WAL
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2 shrink-0">
            <button
              type="button"
              onClick={() => setCreateOpen(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs sm:text-sm font-bold bg-amber-400 text-slate-950 hover:bg-amber-300 shadow-xs cursor-pointer"
            >
              <Plus className="w-4 h-4 shrink-0" />
              <span>Tập mới</span>
            </button>
            <button
              type="button"
              aria-label="Làm mới dữ liệu"
              title="Làm mới dữ liệu"
              onClick={() => refreshAll().then((ok) => { if (ok) showToast("Đã làm mới dữ liệu"); })}
              className="p-2 rounded-xl bg-white/90 dark:bg-[#101916] border border-slate-200 dark:border-[#1E2F29] hover:border-amber-400/70 transition cursor-pointer"
            >
              <RefreshCw className="w-4 h-4 shrink-0" />
            </button>
            <ThemeToggle />
          </div>
        </div>
      </header>

      <div className="max-w-[1400px] mx-auto px-4 sm:px-6 py-5 space-y-5">
        {/* Bento KPI Ribbon */}
        <KpiRibbon status={status} />

        {/* Segmented View Switcher */}
        <nav
          aria-label="Điều hướng chính"
          className="flex flex-wrap sm:flex-nowrap items-center gap-2 overflow-x-auto pb-1"
        >
          <button
            type="button"
            onClick={() => setView("episodes")}
            className={`shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap transition cursor-pointer ${
              view === "episodes"
                ? "bg-slate-900 text-white dark:bg-amber-400 dark:text-slate-950 shadow-xs"
                : "bg-white/90 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] hover:border-amber-400/60"
            }`}
          >
            <Layers className="w-4 h-4 shrink-0" /> Kịch bản ({episodes.length})
          </button>
          <button
            type="button"
            disabled={!selected}
            onClick={() => setView("editor")}
            className={`shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap disabled:opacity-40 transition cursor-pointer ${
              view === "editor"
                ? "bg-slate-900 text-white dark:bg-amber-400 dark:text-slate-950 shadow-xs"
                : "bg-white/90 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] hover:border-amber-400/60"
            }`}
          >
            <span className="max-w-[180px] truncate">
              Storyboard {selected ? `· ${selected.slug}` : ""}
            </span>
          </button>
          <button
            type="button"
            onClick={() => setView("gallery")}
            className={`shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap transition cursor-pointer ${
              view === "gallery"
                ? "bg-slate-900 text-white dark:bg-amber-400 dark:text-slate-950 shadow-xs"
                : "bg-white/90 dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] hover:border-amber-400/60"
            }`}
          >
            <Film className="w-4 h-4 shrink-0" /> Thư viện MP4 ({outputs.length})
          </button>
        </nav>

        {/* Balanced 2-Column Layout (68% Main / 32% Companion Sidebar) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <main className="lg:col-span-8 space-y-4">
            {view === "episodes" && (
              <div className="space-y-4 animate-fade-up">
                {/* Filter & Search Toolbar */}
                <div className="rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-4 shadow-[0_2px_16px_rgba(0,0,0,0.03)] space-y-3">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div className="inline-flex rounded-xl bg-slate-100 dark:bg-[#0A1310] p-1 gap-1">
                      {(["all", "kids", "tech"] as const).map((k) => (
                        <button
                          key={k}
                          type="button"
                          onClick={() => setChannelFilter(k)}
                          className={`px-3 py-1.5 rounded-lg text-xs font-semibold transition cursor-pointer ${
                            channelFilter === k
                              ? "bg-white dark:bg-amber-400 text-slate-950 shadow-xs"
                              : "text-slate-600 dark:text-slate-300"
                          }`}
                        >
                          {k === "all" ? "Tất cả" : k === "kids" ? "Hoạt hình (YT)" : "AI & Game (TikTok)"}
                        </button>
                      ))}
                    </div>

                    <div className="flex items-center gap-2 flex-1 min-w-[200px] justify-end">
                      <div className="relative flex-1 max-w-xs">
                        <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                        <input
                          ref={searchRef}
                          id="ep-search"
                          name="search"
                          aria-label="Tìm kiếm kịch bản"
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                          placeholder="Tìm tiêu đề / slug... (Ctrl+K)"
                          className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-50 dark:bg-[#0A1310] border border-slate-200 dark:border-[#1E2F29] text-sm focus:outline-none focus:ring-2 focus:ring-amber-400/70"
                        />
                      </div>

                      <div className="inline-flex rounded-xl bg-slate-100 dark:bg-[#0A1310] p-1">
                        <button
                          type="button"
                          onClick={() => setLayoutMode("list")}
                          aria-label="Xem dạng danh sách"
                          title="Dạng danh sách"
                          className={`p-1.5 rounded-lg cursor-pointer ${
                            layoutMode === "list"
                              ? "bg-white dark:bg-[#16231F] text-amber-600 dark:text-amber-300 shadow-xs"
                              : "text-slate-500"
                          }`}
                        >
                          <List className="w-4 h-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => setLayoutMode("grid")}
                          aria-label="Xem dạng lưới"
                          title="Dạng lưới"
                          className={`p-1.5 rounded-lg cursor-pointer ${
                            layoutMode === "grid"
                              ? "bg-white dark:bg-[#16231F] text-amber-600 dark:text-amber-300 shadow-xs"
                              : "text-slate-500"
                          }`}
                        >
                          <LayoutGrid className="w-4 h-4" />
                        </button>
                      </div>
                    </div>
                  </div>

                  {/* Status Filter Chips */}
                  <div className="flex flex-wrap items-center gap-1.5">
                    {STATUS_CHIPS.map((st) => (
                      <button
                        key={st}
                        type="button"
                        onClick={() => setStatusFilter(st)}
                        className={`px-2.5 py-1 rounded-full text-[11px] font-semibold transition cursor-pointer ${
                          statusFilter === st
                            ? "bg-slate-900 text-white dark:bg-emerald-500/25 dark:text-emerald-200 dark:border dark:border-emerald-500/40"
                            : "bg-slate-100 dark:bg-[#0A1310] text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-slate-200"
                        }`}
                      >
                        {st === "all" ? "Tất cả trạng thái" : st}
                      </button>
                    ))}
                  </div>
                </div>

                {loading ? (
                  <div className="rounded-3xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] p-10 text-center text-sm text-slate-400 animate-pulse">
                    Đang tải danh sách tập từ SQLite…
                  </div>
                ) : !visibleEpisodes.length ? (
                  <div className="rounded-3xl border border-dashed border-slate-300 dark:border-[#1E2F29] bg-white/50 dark:bg-[#101916]/60 p-10 text-center space-y-3">
                    <p className="text-sm text-slate-500 dark:text-slate-400">Không tìm thấy tập nào khớp bộ lọc.</p>
                    <button
                      type="button"
                      onClick={() => setCreateOpen(true)}
                      className="px-4 py-2 rounded-xl bg-amber-400 text-slate-950 font-bold text-sm cursor-pointer"
                    >
                      + Tạo tập đầu tiên
                    </button>
                  </div>
                ) : (
                  <div
                    className={
                      layoutMode === "grid"
                        ? "grid grid-cols-1 sm:grid-cols-2 gap-3.5"
                        : "space-y-3"
                    }
                  >
                    {visibleEpisodes.map((ep) => {
                      const ytPub = ep.publications.find((p) => p.platform === "youtube" && p.external_url);
                      const tkPub = ep.publications.find((p) => p.platform === "tiktok" && p.external_id);
                      const estSec = Math.max(3, Math.round(ep.word_count / (2.6 * Math.max(0.5, ep.tempo))));
                      return (
                        <div
                          key={ep.slug}
                          role="button"
                          tabIndex={0}
                          onClick={() => openEditor(ep.slug)}
                          onKeyDown={(e) => {
                            if (e.key === "Enter" || e.key === " ") {
                              e.preventDefault();
                              openEditor(ep.slug);
                            }
                          }}
                          className={`group rounded-2xl bg-white dark:bg-[#101916] border border-slate-200/80 dark:border-[#1E2F29] hover:border-amber-400/80 p-4 pl-5 shadow-[0_2px_14px_rgba(0,0,0,0.03)] transition cursor-pointer relative overflow-hidden flex ${
                            layoutMode === "grid"
                              ? "flex-col justify-between gap-3"
                              : "flex-col sm:flex-row sm:items-center justify-between gap-3"
                          }`}
                        >
                          {/* Subtle Channel Accent Rail */}
                          <span
                            className={`absolute left-0 top-3 bottom-3 w-1 rounded-r-full ${
                              ep.channel_type === "kids" ? "bg-sky-500" : "bg-amber-400"
                            }`}
                          />

                          <div className="space-y-1.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span
                                className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                                  ep.channel_type === "kids"
                                    ? "bg-sky-500/15 text-sky-600 dark:text-sky-300"
                                    : "bg-amber-500/15 text-amber-700 dark:text-amber-300"
                                }`}
                              >
                                {ep.channel_type === "kids" ? "Hoạt hình" : "AI & Game"}
                              </span>
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 dark:bg-[#16231F] text-slate-700 dark:text-slate-200">
                                {ep.status === "rendering" && (
                                  <span className="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse" />
                                )}
                                {ep.status}
                              </span>
                              <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[11px] font-mono bg-slate-100/80 dark:bg-[#0A1310] text-slate-500 dark:text-slate-400">
                                <Clock className="w-2.5 h-2.5" /> ~{estSec}s
                              </span>
                              {ep.missing_art > 0 && (
                                <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-rose-500/15 text-rose-600 dark:text-rose-300">
                                  Thiếu {ep.missing_art} ảnh
                                </span>
                              )}
                            </div>

                            <h3 className="font-bold text-sm sm:text-base leading-snug group-hover:text-amber-600 dark:group-hover:text-amber-300 transition">
                              {ep.title}
                            </h3>
                            <p className="text-xs text-slate-500 dark:text-slate-400">
                              <code className="font-mono text-[11px]">{ep.slug}</code> · {ep.scene_count} cảnh ·{" "}
                              {ep.word_count} từ · {ep.voice} ({ep.tempo}x)
                            </p>
                          </div>

                          <div
                            className="flex flex-wrap items-center gap-2 shrink-0"
                            onClick={(e) => e.stopPropagation()}
                          >
                            {ytPub && safeExternalUrl(ytPub.external_url) && (
                              <a
                                href={safeExternalUrl(ytPub.external_url)!}
                                target="_blank"
                                rel="noopener noreferrer"
                                className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-xs font-semibold bg-rose-500/15 text-rose-600 dark:text-rose-300 hover:bg-rose-500/25"
                              >
                                YouTube <ExternalLink className="w-3 h-3" />
                              </a>
                            )}
                            {tkPub && (
                              <span
                                title={tkPub.external_id}
                                className="px-2.5 py-1.5 rounded-xl text-xs font-semibold bg-sky-500/15 text-sky-600 dark:text-sky-300"
                              >
                                TikTok Nháp ✓
                              </span>
                            )}
                          </div>
                        </div>
                      );
                    })}
                  </div>
                )}
              </div>
            )}

            {view === "editor" && selected && (
              <StoryboardEditor
                episode={selected}
                voices={status?.voices || ["Hải Đăng", "Trúc Ly"]}
                onSave={async (payload) => {
                  try {
                    const updated = await api.updateEpisode(selected.slug, payload);
                    setSelected(updated);
                    showToast(`Đã lưu kịch bản ${updated.slug}`);
                    await refreshAll();
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Lưu kịch bản thất bại");
                  }
                }}
                onRender={async (engine) => {
                  try {
                    const job = await api.renderEpisode(selected.slug, engine);
                    showToast(`Đã đưa vào hàng đợi render (#${job.id})`);
                    await refreshAll();
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Không thể bắt đầu render");
                  }
                }}
                onPublish={async (platform, opts) => {
                  try {
                    const job = await api.publishEpisode(selected.slug, {
                      platform,
                      privacy: opts.privacy,
                      made_for_kids: opts.madeForKids,
                      dry_run: opts.dryRun,
                    });
                    showToast(`Đang đẩy lên ${platform} (#${job.id})`);
                    await refreshAll();
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Không thể đẩy video");
                  }
                }}
                onDelete={async () => {
                  try {
                    await api.deleteEpisode(selected.slug);
                    setSelected(null);
                    setView("episodes");
                    showToast(`Đã xóa ${selected.slug}`);
                    await refreshAll();
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Không thể xóa tập");
                  }
                }}
              />
            )}

            {view === "gallery" && (
              <MediaGallery
                outputs={outputs}
                onDelete={async (filename) => {
                  try {
                    await api.deleteOutput(filename);
                    showToast(`Đã xóa ${filename}`);
                    await refreshAll();
                  } catch (err) {
                    showToast(err instanceof Error ? err.message : "Không thể xóa file output");
                  }
                }}
              />
            )}
          </main>

          <div className="lg:col-span-4">
            <SidebarCompanion
              status={status}
              jobs={jobs}
              onCleanup={async (delPublished) => {
                try {
                  const res = await api.cleanup(delPublished);
                  showToast(`Đã dọn ${res.count} file/thư mục`);
                  await refreshAll();
                } catch (err) {
                  showToast(err instanceof Error ? err.message : "Dọn dẹp thất bại");
                }
              }}
            />
          </div>
        </div>
      </div>

      <CreateEpisodeModal
        open={createOpen}
        defaultChannel={channelFilter === "kids" ? "kids" : "tech"}
        voices={status?.voices || ["Hải Đăng", "Trúc Ly"]}
        onClose={() => setCreateOpen(false)}
        onCreate={handleCreateEpisode}
      />

      {toastMsg && (
        <div
          role="status"
          className="fixed right-5 bottom-5 z-50 px-4 py-2.5 rounded-2xl bg-slate-900 text-white border border-amber-400/70 shadow-xl text-sm font-medium animate-fade-up"
        >
          {toastMsg}
        </div>
      )}
    </div>
  );
}
