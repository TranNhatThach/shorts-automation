import { ExternalLink, Film, Layers, Play, Plus, RefreshCw, Search } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { MediaGallery } from "./components/MediaGallery";
import { SidebarCompanion } from "./components/SidebarCompanion";
import { StoryboardEditor } from "./components/StoryboardEditor";
import { ThemeToggle } from "./components/ThemeToggle";
import { api, type EpisodeDetail, type EpisodeSummary, type JobDTO, type OutputMedia, type SystemStatus } from "./lib/api";

export function App() {
  const [view, setView] = useState<"episodes" | "editor" | "gallery">("episodes");
  const [channelFilter, setChannelFilter] = useState<"all" | "tech" | "kids">("all");
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState<SystemStatus | null>(null);
  const [episodes, setEpisodes] = useState<EpisodeSummary[]>([]);
  const [selected, setSelected] = useState<EpisodeDetail | null>(null);
  const [outputs, setOutputs] = useState<OutputMedia[]>([]);
  const [jobs, setJobs] = useState<JobDTO[]>([]);
  const [loading, setLoading] = useState(true);
  const [toastMsg, setToastMsg] = useState<string | null>(null);

  const showToast = useCallback((msg: string) => {
    setToastMsg(msg);
    setTimeout(() => setToastMsg((cur) => (cur === msg ? null : cur)), 3400);
  }, []);

  const refreshAll = useCallback(async () => {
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
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Lỗi tải dữ liệu");
    } finally {
      setLoading(false);
    }
  }, [channelFilter, search, showToast]);

  useEffect(() => {
    refreshAll();
  }, [refreshAll]);

  useEffect(() => {
    const id = setInterval(() => {
      api.jobs().then(setJobs).catch(() => {});
    }, 3500);
    return () => clearInterval(id);
  }, []);

  const openEditor = async (slug: string) => {
    try {
      const detail = await api.episodeDetail(slug);
      setSelected(detail);
      setView("editor");
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Không mở được tập");
    }
  };

  const handleCreateEpisode = async () => {
    const slug = prompt("Nhập mã tập mới (chỉ chữ, số, _ hoặc -, vd: kids_ep08_ca_voi):");
    if (!slug) return;
    const isKids = channelFilter === "kids" || slug.startsWith("kids_");
    try {
      const created = await api.createEpisode({
        slug: slug.trim(),
        channel_type: isKids ? "kids" : "tech",
        title: isKids ? "Khám phá động vật mới #hoathinh #khampha" : "Chủ đề AI & Game mới #ai #github",
        description: "",
        channel_tag: isKids ? "KHÁM PHÁ NHÍ" : "AI & GAME LAB",
        voice: isKids ? "Trúc Ly" : "Hải Đăng",
        tempo: isKids ? 1.02 : 1.05,
        scenes: [
          {
            position: 0,
            scene_type: isKids ? "cartoon" : "intro",
            label: "MỞ ĐẦU",
            headline: "TIÊU ĐỀ NỔI BẬT",
            narration: "Lời thoại mở đầu thu hút trong 3 giây đầu tiên!",
            image_path: isKids ? `assets/${slug.trim()}/scene_01.png` : "",
            extra_json: {},
          },
        ],
      });
      showToast(`Đã tạo tập ${created.slug}`);
      setSelected(created);
      setView("editor");
      await refreshAll();
    } catch (err) {
      showToast(err instanceof Error ? err.message : "Tạo tập thất bại");
    }
  };

  return (
    <div className="min-h-screen">
      <div className="max-w-[1380px] mx-auto px-4 sm:px-6 py-5 space-y-5">
        {/* Topbar */}
        <header className="flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3.5">
            <div className="w-11 h-11 rounded-2xl bg-amber-400 text-slate-950 grid place-items-center shadow-sm shrink-0">
              <Play className="w-5 h-5 fill-slate-950" />
            </div>
            <div>
              <h1 className="text-lg sm:text-xl font-extrabold tracking-tight">Shorts Automation Studio</h1>
              <p className="text-xs sm:text-sm text-slate-500 dark:text-emerald-200/75">
                v2 · SQLite + FastAPI + React · VieNeu-TTS 48kHz
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={handleCreateEpisode}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-bold bg-amber-400 text-slate-950 hover:opacity-90 cursor-pointer"
            >
              <Plus className="w-4 h-4" /> Tập mới
            </button>
            <button
              type="button"
              aria-label="Làm mới dữ liệu"
              title="Làm mới dữ liệu"
              onClick={() => refreshAll().then(() => showToast("Đã làm mới dữ liệu"))}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-sm font-medium bg-white/80 dark:bg-[#113129] border border-slate-200/80 dark:border-emerald-800/70 hover:bg-slate-100 dark:hover:bg-[#174137] cursor-pointer"
            >
              <RefreshCw className="w-4 h-4 shrink-0" />
            </button>
            <ThemeToggle />
          </div>
        </header>

        {/* Primary View Switcher */}
        <nav className="flex flex-wrap sm:flex-nowrap items-center gap-2 overflow-x-auto pb-1">
          <button
            type="button"
            onClick={() => setView("episodes")}
            className={`shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap cursor-pointer ${
              view === "episodes"
                ? "bg-slate-900 text-white dark:bg-amber-400 dark:text-slate-950"
                : "bg-white/70 dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70"
            }`}
          >
            <Layers className="w-4 h-4 shrink-0" /> Kịch bản ({episodes.length})
          </button>
          <button
            type="button"
            disabled={!selected}
            onClick={() => setView("editor")}
            className={`shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap disabled:opacity-40 cursor-pointer ${
              view === "editor"
                ? "bg-slate-900 text-white dark:bg-amber-400 dark:text-slate-950"
                : "bg-white/70 dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70"
            }`}
          >
            <span className="max-w-[180px] truncate">
              Storyboard {selected ? `· ${selected.slug}` : ""}
            </span>
          </button>
          <button
            type="button"
            onClick={() => setView("gallery")}
            className={`shrink-0 inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold whitespace-nowrap cursor-pointer ${
              view === "gallery"
                ? "bg-slate-900 text-white dark:bg-amber-400 dark:text-slate-950"
                : "bg-white/70 dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70"
            }`}
          >
            <Film className="w-4 h-4 shrink-0" /> Thư viện MP4 ({outputs.length})
          </button>
        </nav>

        {/* Balanced 2-Column Layout (68% Main / 32% Companion Sidebar) */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
          <main className="lg:col-span-8 space-y-4">
            {view === "episodes" && (
              <>
                <div className="rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 p-4 shadow-[0_4px_24px_rgba(0,0,0,0.04)] flex flex-wrap items-center justify-between gap-3">
                  <div className="inline-flex rounded-xl bg-slate-100 dark:bg-[#081d18] p-1 gap-1">
                    {(["all", "kids", "tech"] as const).map((k) => (
                      <button
                        key={k}
                        type="button"
                        onClick={() => setChannelFilter(k)}
                        className={`px-3 py-1.5 rounded-lg text-xs font-semibold cursor-pointer ${
                          channelFilter === k
                            ? "bg-white dark:bg-amber-400 text-slate-950 shadow-xs"
                            : "text-slate-600 dark:text-emerald-200/70"
                        }`}
                      >
                        {k === "all" ? "Tất cả" : k === "kids" ? "Hoạt hình (YT)" : "AI & Game (TikTok)"}
                      </button>
                    ))}
                  </div>
                  <div className="relative flex-1 min-w-[200px] max-w-xs">
                    <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
                    <input
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Tìm theo tiêu đề hoặc slug..."
                      className="w-full pl-9 pr-3 py-2 rounded-xl bg-slate-50 dark:bg-[#081d18] border border-slate-200/80 dark:border-emerald-800/70 text-sm"
                    />
                  </div>
                </div>

                {loading ? (
                  <div className="rounded-3xl bg-white dark:bg-[#0e2a23] p-8 text-center text-sm text-slate-400 animate-pulse">
                    Đang tải danh sách tập từ SQLite…
                  </div>
                ) : !episodes.length ? (
                  <div className="rounded-3xl border border-dashed border-slate-300 dark:border-emerald-800 p-10 text-center space-y-3">
                    <p className="text-sm text-slate-500 dark:text-emerald-200/75">Không tìm thấy tập nào khớp bộ lọc.</p>
                    <button
                      type="button"
                      onClick={handleCreateEpisode}
                      className="px-4 py-2 rounded-xl bg-amber-400 text-slate-950 font-bold text-sm cursor-pointer"
                    >
                      + Tạo tập đầu tiên
                    </button>
                  </div>
                ) : (
                  <div className="space-y-3">
                    {episodes.map((ep) => {
                      const ytPub = ep.publications.find((p) => p.platform === "youtube" && p.external_url);
                      const tkPub = ep.publications.find((p) => p.platform === "tiktok" && p.external_id);
                      return (
                        <div
                          key={ep.slug}
                          onClick={() => openEditor(ep.slug)}
                          className="rounded-3xl bg-white dark:bg-[#0e2a23] border border-slate-200/80 dark:border-emerald-900/70 hover:border-amber-400 p-4 shadow-[0_2px_16px_rgba(0,0,0,0.03)] transition cursor-pointer flex flex-col sm:flex-row sm:items-center justify-between gap-3"
                        >
                          <div className="space-y-1.5">
                            <div className="flex flex-wrap items-center gap-2">
                              <span
                                className={`px-2 py-0.5 rounded-full text-[11px] font-bold ${
                                  ep.channel_type === "kids"
                                    ? "bg-sky-500/15 text-sky-600 dark:text-sky-300"
                                    : "bg-emerald-500/15 text-emerald-700 dark:text-emerald-300"
                                }`}
                              >
                                {ep.channel_type === "kids" ? "Hoạt hình" : "AI & Game"}
                              </span>
                              <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-slate-100 dark:bg-[#163f35] text-slate-700 dark:text-emerald-200">
                                {ep.status}
                              </span>
                              {ep.missing_art > 0 && (
                                <span className="px-2 py-0.5 rounded-full text-[11px] font-bold bg-amber-400/20 text-amber-700 dark:text-amber-300">
                                  Thiếu {ep.missing_art} ảnh
                                </span>
                              )}
                            </div>
                            <h3 className="font-bold text-sm sm:text-base leading-snug">{ep.title}</h3>
                            <p className="text-xs text-slate-500 dark:text-emerald-200/70">
                              <code>{ep.slug}</code> · {ep.scene_count} cảnh · {ep.word_count} từ · Giọng {ep.voice} ({ep.tempo}x)
                            </p>
                          </div>

                          <div className="flex flex-wrap items-center gap-2 shrink-0" onClick={(e) => e.stopPropagation()}>
                            {ytPub && (
                              <a
                                href={ytPub.external_url}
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
              </>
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
                  if (!confirm(`Xóa hoàn toàn tập ${selected.slug} khỏi cơ sở dữ liệu?`)) return;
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
                  if (!confirm(`Xóa file ${filename} khỏi thư mục output/?`)) return;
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
                if (delPublished && !confirm("Xóa các file MP4 đã đăng để giải phóng dung lượng?")) return;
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

      {toastMsg && (
        <div
          role="status"
          className="fixed right-5 bottom-5 z-50 px-4 py-2.5 rounded-2xl bg-slate-900 text-white border border-amber-400/70 shadow-lg text-sm font-medium"
        >
          {toastMsg}
        </div>
      )}
    </div>
  );
}
