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
      title={dark ? "Chuyển sang Light Mode" : "Chuyển sang Dark Mode"}
      className="w-full flex items-center justify-between px-2.5 py-1.5 rounded-md text-xs font-medium text-zinc-600 dark:text-zinc-400 hover:bg-zinc-200/60 dark:hover:bg-white/[0.06] hover:text-zinc-900 dark:hover:text-zinc-100 transition cursor-pointer"
    >
      <span className="inline-flex items-center gap-2">
        {dark ? <Moon className="w-3.5 h-3.5 shrink-0" /> : <Sun className="w-3.5 h-3.5 shrink-0" />}
        <span>{dark ? "Giao diện tối" : "Giao diện sáng"}</span>
      </span>
      <span className="text-[10px] font-mono uppercase tracking-wider text-zinc-400 dark:text-zinc-500">
        {dark ? "Dark" : "Light"}
      </span>
    </button>
  );
}
