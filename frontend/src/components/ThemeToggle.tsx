import { Moon, Sun } from "lucide-react";
import { useEffect, useState } from "react";

export function ThemeToggle() {
  const [dark, setDark] = useState<boolean>(() => {
    const saved = localStorage.getItem("studio_theme");
    return saved ? saved === "dark" : true;
  });

  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
    localStorage.setItem("studio_theme", dark ? "dark" : "light");
  }, [dark]);

  return (
    <button
      type="button"
      onClick={() => setDark((d) => !d)}
      aria-label="Chuyển giao diện Sáng/Tối"
      title={dark ? "Chuyển sang chế độ Sáng" : "Chuyển sang chế độ Tối"}
      className="inline-flex items-center gap-2 px-3 py-2 rounded-xl text-sm font-medium bg-white/90 dark:bg-[#101916] border border-slate-200 dark:border-[#1E2F29] hover:border-amber-400/70 transition cursor-pointer"
    >
      {dark ? <Sun className="w-4 h-4 text-amber-400 shrink-0" /> : <Moon className="w-4 h-4 text-slate-700 shrink-0" />}
      <span className="hidden sm:inline text-xs font-semibold">{dark ? "Sáng" : "Tối"}</span>
    </button>
  );
}
