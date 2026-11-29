import { NavLink, Outlet, useLocation } from "react-router-dom";
import { BookOpen, Dumbbell, ExternalLink, GraduationCap, Home, Moon, PanelLeftClose, PanelLeftOpen, Sun, UserRound, Utensils } from "lucide-react";
import { cn } from "@/lib/utils";
import { useSettings } from "@/store/settings";
import { useProfile } from "@/store/profile";
import { useToggleTheme } from "@/theme/useTheme";
import { useLogicAcademy } from "@/components/LogicAcademyButton";

export const NAV = [
  { to: "/", label: "Início", icon: Home, end: true },
  { to: "/estudos", label: "Estudos", icon: BookOpen },
  { to: "/treinos", label: "Treinos", icon: Dumbbell },
  { to: "/alimentacao", label: "Alimentação", icon: Utensils },
  { to: "/perfil", label: "Perfil", icon: UserRound },
];

function Logo({ compact }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid size-9 shrink-0 place-items-center rounded-xl bg-gradient-to-br from-primary to-secondary text-white shadow-md shadow-primary/30">
        <svg viewBox="0 0 24 24" className="size-5" fill="none" stroke="currentColor" strokeWidth="2.6" strokeLinecap="round" strokeLinejoin="round"><path d="M4 16 L9 9 L12 13 L17 6" /><path d="M17 6h3v3" /></svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight">Life Reset</div>
          <div className="text-[11px] font-medium text-faint">Hub de performance</div>
        </div>
      )}
    </div>
  );
}

function ThemeButton({ className }: { className?: string }) {
  const { isDark, toggle } = useToggleTheme();
  return (
    <button
      onClick={toggle}
      aria-label={isDark ? "Ativar modo claro" : "Ativar modo escuro"}
      className={cn("grid size-9 cursor-pointer place-items-center rounded-xl text-muted transition hover:bg-surface-2 hover:text-ink", className)}
    >
      {isDark ? <Sun className="size-[18px]" /> : <Moon className="size-[18px]" />}
    </button>
  );
}

export function AppShell() {
  const collapsed = useSettings((s) => s.sidebarCollapsed);
  const set = useSettings((s) => s.set);
  const name = useProfile((s) => s.profile.body.name);
  const location = useLocation();
  const la = useLogicAcademy();

  return (
    <div className="min-h-dvh">
      {/* ---------- Sidebar (tablet/desktop) ---------- */}
      <aside
        className={cn(
          "fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-surface transition-[width] duration-300 md:flex",
          collapsed ? "w-[76px]" : "w-64",
        )}
      >
        <div className={cn("flex h-16 items-center", collapsed ? "justify-center" : "justify-between px-4")}>
          <Logo compact={collapsed} />
          {!collapsed && (
            <button className="grid size-8 cursor-pointer place-items-center rounded-lg text-faint hover:bg-surface-2 hover:text-ink" onClick={() => set({ sidebarCollapsed: true })} aria-label="Recolher menu">
              <PanelLeftClose className="size-4" />
            </button>
          )}
        </div>
        <nav className="mt-2 flex flex-1 flex-col gap-1 px-3">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink
              key={to}
              to={to}
              end={end}
              title={collapsed ? label : undefined}
              className={({ isActive }) =>
                cn(
                  "group relative flex h-11 items-center gap-3 rounded-xl px-3 text-sm font-medium transition-all",
                  collapsed && "justify-center px-0",
                  isActive ? "bg-primary-soft text-primary" : "text-muted hover:bg-surface-2 hover:text-ink",
                )
              }
            >
              {({ isActive }) => (
                <>
                  {isActive && <span className="absolute left-0 top-1/2 h-5 w-1 -translate-y-1/2 rounded-r-full bg-primary" />}
                  <Icon className="size-[19px] shrink-0" />
                  {!collapsed && label}
                </>
              )}
            </NavLink>
          ))}
          <div className="my-3 h-px bg-line" />
          <button
            onClick={la.open}
            title="Logic Academy"
            className={cn(
              "flex h-11 cursor-pointer items-center gap-3 rounded-xl bg-gradient-to-r from-primary to-secondary px-3 text-sm font-semibold text-white shadow-md shadow-primary/25 transition hover:brightness-110",
              collapsed && "justify-center px-0",
            )}
          >
            <GraduationCap className="size-[19px] shrink-0" />
            {!collapsed && (
              <>
                Logic Academy <ExternalLink className="ml-auto size-3.5 opacity-80" />
              </>
            )}
          </button>
        </nav>
        <div className={cn("flex items-center gap-2 border-t border-line p-3", collapsed ? "flex-col" : "justify-between")}>
          {collapsed ? (
            <button className="grid size-9 cursor-pointer place-items-center rounded-xl text-faint hover:bg-surface-2 hover:text-ink" onClick={() => set({ sidebarCollapsed: false })} aria-label="Expandir menu">
              <PanelLeftOpen className="size-4" />
            </button>
          ) : (
            <div className="min-w-0 px-1 text-xs">
              <div className="truncate font-semibold">{name || "Você"}</div>
              <div className="text-faint">Foco no processo ✦</div>
            </div>
          )}
          <ThemeButton />
        </div>
      </aside>

      {/* ---------- Top bar (celular) ---------- */}
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-line bg-surface/85 px-4 backdrop-blur-lg md:hidden">
        <Logo />
        <div className="flex items-center gap-1">
          <button onClick={la.open} className="flex h-9 cursor-pointer items-center gap-1.5 rounded-xl bg-primary-soft px-3 text-xs font-semibold text-primary" aria-label="Abrir Logic Academy">
            <GraduationCap className="size-4" /> Logic
          </button>
          <ThemeButton />
        </div>
      </header>

      {/* ---------- Conteúdo ---------- */}
      <main className={cn("transition-[padding] duration-300", collapsed ? "md:pl-[76px]" : "md:pl-64")}>
        <div key={location.pathname} className="page-in mx-auto max-w-6xl px-4 pb-28 pt-5 sm:px-6 md:pb-12 md:pt-8 lg:px-8">
          <Outlet />
        </div>
      </main>

      {/* ---------- Bottom nav (celular) ---------- */}
      <nav className="pb-safe fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface/92 backdrop-blur-lg md:hidden">
        <div className="mx-auto grid max-w-md grid-cols-5">
          {NAV.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className="group flex flex-col items-center gap-1 py-2.5 text-[10.5px] font-medium">
              {({ isActive }) => (
                <>
                  <span className={cn("grid h-7 w-12 place-items-center rounded-full transition-all", isActive ? "bg-primary-soft text-primary" : "text-faint")}>
                    <Icon className="size-[19px]" />
                  </span>
                  <span className={isActive ? "text-primary" : "text-muted"}>{label}</span>
                </>
              )}
            </NavLink>
          ))}
        </div>
      </nav>
      {la.modal}
    </div>
  );
}
