import { useEffect } from "react";
import { useSettings, type ThemePref } from "@/store/settings";

const prefersDark = () => window.matchMedia("(prefers-color-scheme: dark)").matches;

function apply(pref: ThemePref, animate: boolean) {
  const root = document.documentElement;
  const dark = pref === "dark" || (pref === "system" && prefersDark());
  if (animate) {
    root.classList.add("theme-transition");
    window.setTimeout(() => root.classList.remove("theme-transition"), 400);
  }
  root.classList.toggle("dark", dark);
  document.querySelector('meta[name="theme-color"]')?.setAttribute("content", dark ? "#09090b" : "#fafafa");
  try {
    localStorage.setItem("lrh-theme", pref);
  } catch {
    /* armazenamento indisponível */
  }
}

/** Sincroniza a preferência de tema com o <html> e acompanha mudanças do sistema. */
export function useThemeSync() {
  const theme = useSettings((s) => s.theme);
  useEffect(() => {
    apply(theme, false);
    if (theme !== "system") return;
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const onChange = () => apply("system", true);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, [theme]);
}

export function useToggleTheme() {
  const theme = useSettings((s) => s.theme);
  const set = useSettings((s) => s.set);
  const isDark = theme === "dark" || (theme === "system" && typeof window !== "undefined" && prefersDark());
  return {
    theme,
    isDark,
    setTheme: (t: ThemePref) => {
      apply(t, true);
      set({ theme: t });
    },
    toggle: () => {
      const next: ThemePref = isDark ? "light" : "dark";
      apply(next, true);
      set({ theme: next });
    },
  };
}
