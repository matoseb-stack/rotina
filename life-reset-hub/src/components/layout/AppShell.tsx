import { Suspense, useEffect, useState } from "react";
import { NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  BarChart3, BookOpen, CalendarCheck, ChevronDown, Dumbbell, ExternalLink, GraduationCap, Home, ListChecks, Menu, Moon,
  PanelLeftClose, PanelLeftOpen, Pause, Play, Sparkles, Sun, UserRound, Utensils, X, type LucideIcon,
} from "lucide-react";
import { cn } from "@/lib/utils";
import { useSettings } from "@/store/settings";
import { useProfile } from "@/store/profile";
import { focusRemaining, useFocus } from "@/store/focus";
import { useToggleTheme } from "@/theme/useTheme";
import { useLogicAcademy } from "@/components/LogicAcademyButton";
import { Toaster } from "@/components/Toaster";
import { useBackgroundServices } from "@/hooks/useBackgroundServices";

interface NavItem { to: string; label: string; icon: LucideIcon; end?: boolean }

/** Navegação em seções, no mesmo esquema do Logic Academy (lateral com grupos que abrem e fecham). */
export const NAV_GROUPS: Array<{ id: string; label: string; items: NavItem[] }> = [
  { id: "hoje", label: "Hoje", items: [
    { to: "/", label: "Início", icon: Home, end: true },
    { to: "/rotina", label: "Rotina do dia", icon: CalendarCheck },
    { to: "/habitos", label: "Hábitos", icon: ListChecks },
  ] },
  { id: "mente", label: "Mente", items: [
    { to: "/estudos", label: "Estudos e foco", icon: BookOpen },
    { to: "/bem-estar", label: "Sono e humor", icon: Sparkles },
  ] },
  { id: "corpo", label: "Corpo", items: [
    { to: "/treinos", label: "Treinos", icon: Dumbbell },
    { to: "/alimentacao", label: "Alimentação", icon: Utensils },
  ] },
  { id: "evolucao", label: "Evolução", items: [
    { to: "/progresso", label: "Progresso", icon: BarChart3 },
    { to: "/perfil", label: "Perfil e ajustes", icon: UserRound },
  ] },
];

const TABBAR: NavItem[] = [
  { to: "/", label: "Início", icon: Home, end: true },
  { to: "/rotina", label: "Rotina", icon: CalendarCheck },
  { to: "/estudos", label: "Estudos", icon: BookOpen },
  { to: "/treinos", label: "Treinos", icon: Dumbbell },
];

function Logo({ compact }: { compact?: boolean }) {
  return (
    <div className="flex items-center gap-2.5">
      <div className="grid size-8 shrink-0 place-items-center rounded-[9px] bg-gradient-to-br from-[#00e5ff] to-[#2f6bff] text-[#03141a] shadow-[0_0_18px_-2px_rgb(0_229_255/0.55)]">
        <svg viewBox="0 0 24 24" className="size-[18px]" fill="none" stroke="currentColor" strokeWidth="2.8" strokeLinecap="round" strokeLinejoin="round"><path d="M4 16 L9 9 L12 13 L17 6" /><path d="M17 6h3v3" /></svg>
      </div>
      {!compact && (
        <div className="leading-tight">
          <div className="text-[15px] font-bold tracking-tight">Life Reset</div>
          <div className="text-[11px] font-medium text-faint">Rotina e performance</div>
        </div>
      )}
    </div>
  );
}

function ThemeButton({ withLabel }: { withLabel?: boolean }) {
  const { isDark, toggle } = useToggleTheme();
  return (
    <button
      onClick={toggle}
      aria-label={isDark ? "Ativar tema claro" : "Ativar tema preto"}
      className={cn("flex h-9 cursor-pointer items-center gap-2 rounded-[9px] text-sm text-muted transition hover:bg-surface-2 hover:text-ink", withLabel ? "px-2.5" : "w-9 justify-center")}
    >
      {isDark ? <Sun className="size-[17px]" /> : <Moon className="size-[17px]" />}
      {withLabel && (isDark ? "Tema claro" : "Tema preto")}
    </button>
  );
}

/** Mini cronômetro de foco (aparece na lateral enquanto houver uma sessão em andamento). */
function MiniFocus({ compact }: { compact?: boolean }) {
  const { endAt, left, total, phase, start, pause } = useFocus();
  const [, force] = useState(0);
  const navigate = useNavigate();
  useEffect(() => {
    if (!endAt) return;
    const id = window.setInterval(() => force((n) => n + 1), 1000);
    return () => window.clearInterval(id);
  }, [endAt]);
  const rem = focusRemaining({ endAt, left });
  if (!endAt && rem === total) return null;
  const mm = String(Math.floor(rem / 60)).padStart(2, "0");
  const ss = String(rem % 60).padStart(2, "0");
  const pct = total ? ((total - rem) / total) * 100 : 0;
  if (compact) {
    return (
      <button onClick={() => navigate("/estudos")} title="Cronômetro de foco" className="mx-auto grid size-11 cursor-pointer place-items-center rounded-[10px] bg-primary-soft font-mono text-[10px] font-bold text-primary">
        {mm}:{ss}
      </button>
    );
  }
  return (
    <div className="rounded-[10px] border border-line bg-surface-2 p-2.5">
      <div className="flex items-center gap-2">
        <button onClick={() => navigate("/estudos")} className="min-w-0 flex-1 cursor-pointer text-left">
          <div className="text-[10px] font-semibold uppercase tracking-wider text-faint">{phase === "focus" ? "Foco" : "Pausa"}</div>
          <div className="font-mono text-lg font-bold tabular-nums">{mm}:{ss}</div>
        </button>
        <button onClick={endAt ? pause : start} className="grid size-8 cursor-pointer place-items-center rounded-[8px] bg-primary text-on-primary" aria-label={endAt ? "Pausar" : "Continuar"}>
          {endAt ? <Pause className="size-4" /> : <Play className="size-4" />}
        </button>
      </div>
      <div className="mt-2 h-1 overflow-hidden rounded-full bg-line"><div className="h-full bg-primary transition-[width] duration-1000" style={{ width: `${pct}%` }} /></div>
    </div>
  );
}

function SideNav({ collapsed, onNavigate }: { collapsed: boolean; onNavigate?: () => void }) {
  const closed = useSettings((s) => s.closedGroups);
  const set = useSettings((s) => s.set);
  const la = useLogicAcademy();
  const toggleGroup = (id: string) => set({ closedGroups: closed.includes(id) ? closed.filter((x) => x !== id) : [...closed, id] });
  return (
    <>
      <nav className="flex flex-1 flex-col gap-0.5 overflow-y-auto px-3">
        <button
          onClick={() => { la.open(); onNavigate?.(); }}
          title="Logic Academy"
          className={cn(
            "mb-3 flex h-10 cursor-pointer items-center gap-2.5 rounded-[10px] bg-primary px-3 text-sm font-semibold text-on-primary shadow-[0_0_20px_-6px_var(--c-primary)] transition hover:brightness-105",
            collapsed && "justify-center px-0",
          )}
        >
          <GraduationCap className="size-[18px] shrink-0" />
          {!collapsed && <>Logic Academy <ExternalLink className="ml-auto size-3.5 opacity-70" /></>}
        </button>
        {NAV_GROUPS.map((g) => {
          const isClosed = !collapsed && closed.includes(g.id);
          return (
            <div key={g.id} className="mb-1">
              {!collapsed ? (
                <button onClick={() => toggleGroup(g.id)} className="flex w-full cursor-pointer items-center justify-between px-2.5 pb-1 pt-2.5 text-[11px] font-semibold uppercase tracking-wider text-faint hover:text-muted">
                  {g.label}
                  <ChevronDown className={cn("size-3.5 transition-transform", isClosed && "-rotate-90")} />
                </button>
              ) : (
                <div className="mx-auto my-2 h-px w-6 bg-line" />
              )}
              <div className={cn("grid transition-all duration-200", isClosed ? "grid-rows-[0fr] opacity-0" : "grid-rows-[1fr] opacity-100")}>
                <div className="overflow-hidden">
                  {g.items.map(({ to, label, icon: Icon, end }) => (
                    <NavLink
                      key={to}
                      to={to}
                      end={end}
                      onClick={onNavigate}
                      title={collapsed ? label : undefined}
                      className={({ isActive }) =>
                        cn(
                          "flex h-9 items-center gap-2.5 rounded-[8px] px-2.5 text-[14px] font-medium transition-colors",
                          collapsed && "justify-center px-0",
                          isActive ? "bg-surface-2 text-ink" : "text-muted hover:bg-surface-2 hover:text-ink",
                        )
                      }
                    >
                      {({ isActive }) => (
                        <>
                          <Icon className={cn("size-[18px] shrink-0", isActive && "text-primary")} />
                          {!collapsed && label}
                        </>
                      )}
                    </NavLink>
                  ))}
                </div>
              </div>
            </div>
          );
        })}
      </nav>
      {la.modal}
    </>
  );
}

export function AppShell() {
  useBackgroundServices();
  const collapsed = useSettings((s) => s.sidebarCollapsed);
  const set = useSettings((s) => s.set);
  const name = useProfile((s) => s.profile.body.name);
  const location = useLocation();
  const navigate = useNavigate();
  const la = useLogicAcademy();
  const [drawer, setDrawer] = useState(false);

  useEffect(() => setDrawer(false), [location.pathname]);
  useEffect(() => {
    document.body.style.overflow = drawer ? "hidden" : "";
  }, [drawer]);

  const footer = (compact: boolean) => (
    <div className={cn("space-y-2 border-t border-line p-3", compact && "flex flex-col items-center")}>
      <MiniFocus compact={compact} />
      <div className={cn("flex items-center gap-1", compact ? "flex-col" : "justify-between")}>
        {compact ? (
          <button className="grid size-9 cursor-pointer place-items-center rounded-[9px] text-faint hover:bg-surface-2 hover:text-ink" onClick={() => set({ sidebarCollapsed: false })} aria-label="Expandir menu">
            <PanelLeftOpen className="size-4" />
          </button>
        ) : (
          <button onClick={() => navigate("/perfil")} className="flex min-w-0 cursor-pointer items-center gap-2 rounded-[9px] px-1.5 py-1 text-left hover:bg-surface-2">
            <span className="grid size-7 shrink-0 place-items-center rounded-full bg-surface-2 text-xs font-bold">{(name || "V").slice(0, 1).toUpperCase()}</span>
            <span className="truncate text-xs font-semibold">{name || "Você"}</span>
          </button>
        )}
        <ThemeButton />
      </div>
    </div>
  );

  return (
    <div className="min-h-dvh">
      <Toaster />
      {/* ---------- Lateral (tablet/desktop) ---------- */}
      <aside className={cn("fixed inset-y-0 left-0 z-30 hidden flex-col border-r border-line bg-surface transition-[width] duration-300 md:flex", collapsed ? "w-[72px]" : "w-[252px]")}>
        <div className={cn("flex h-16 items-center", collapsed ? "justify-center" : "justify-between px-4")}>
          <Logo compact={collapsed} />
          {!collapsed && (
            <button className="grid size-8 cursor-pointer place-items-center rounded-[8px] text-faint hover:bg-surface-2 hover:text-ink" onClick={() => set({ sidebarCollapsed: true })} aria-label="Recolher menu">
              <PanelLeftClose className="size-4" />
            </button>
          )}
        </div>
        <SideNav collapsed={collapsed} />
        {footer(collapsed)}
      </aside>

      {/* ---------- Gaveta (celular) ---------- */}
      <div className={cn("fixed inset-0 z-40 md:hidden", drawer ? "pointer-events-auto" : "pointer-events-none")} aria-hidden={!drawer}>
        <div className={cn("absolute inset-0 bg-black/40 backdrop-blur-[2px] transition-opacity", drawer ? "opacity-100" : "opacity-0")} onClick={() => setDrawer(false)} />
        <aside className={cn("absolute inset-y-0 left-0 flex w-[min(290px,86vw)] flex-col bg-surface pt-[env(safe-area-inset-top)] shadow-2xl transition-transform duration-200", drawer ? "translate-x-0" : "-translate-x-full")}>
          <div className="flex h-16 items-center justify-between px-4">
            <Logo />
            <button className="grid size-9 cursor-pointer place-items-center rounded-[9px] text-muted hover:bg-surface-2" onClick={() => setDrawer(false)} aria-label="Fechar menu"><X className="size-5" /></button>
          </div>
          <SideNav collapsed={false} onNavigate={() => setDrawer(false)} />
          <div className="pb-safe">{footer(false)}</div>
        </aside>
      </div>

      {/* ---------- Topo (celular) ---------- */}
      <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-line bg-surface/90 px-3 backdrop-blur-lg md:hidden">
        <div className="flex items-center gap-1">
          <button onClick={() => setDrawer(true)} className="grid size-9 cursor-pointer place-items-center rounded-[9px] text-muted hover:bg-surface-2" aria-label="Abrir menu"><Menu className="size-5" /></button>
          <Logo />
        </div>
        <div className="flex items-center gap-1">
          <button onClick={la.open} className="flex h-8 cursor-pointer items-center gap-1.5 rounded-[9px] bg-primary px-2.5 text-xs font-semibold text-on-primary" aria-label="Abrir Logic Academy">
            <GraduationCap className="size-4" /> Logic
          </button>
          <ThemeButton />
        </div>
      </header>

      {/* ---------- Conteúdo ---------- */}
      <main className={cn("transition-[padding] duration-300", collapsed ? "md:pl-[72px]" : "md:pl-[252px]")}>
        <div key={location.pathname} className="page-in mx-auto max-w-6xl px-4 pb-28 pt-5 sm:px-6 md:pb-12 md:pt-8 lg:px-8">
          <Suspense fallback={<div className="grid min-h-[40vh] place-items-center"><div className="size-6 animate-spin rounded-full border-2 border-line border-t-primary" /></div>}>
            <Outlet />
          </Suspense>
        </div>
      </main>

      {/* ---------- Barra inferior (celular): 4 atalhos + "Mais", como no Logic ---------- */}
      <nav className="pb-safe fixed inset-x-0 bottom-0 z-30 border-t border-line bg-surface/92 backdrop-blur-lg md:hidden" aria-label="Navegação rápida">
        <div className="mx-auto grid max-w-md grid-cols-5 px-1 pt-1">
          {TABBAR.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end} className="flex flex-col items-center gap-0.5 rounded-[10px] py-1.5 text-[10.5px] font-medium">
              {({ isActive }) => (
                <>
                  <Icon className={cn("size-[20px]", isActive ? "text-primary" : "text-faint")} />
                  <span className={isActive ? "text-ink" : "text-muted"}>{label}</span>
                </>
              )}
            </NavLink>
          ))}
          <button onClick={() => setDrawer(true)} className="flex cursor-pointer flex-col items-center gap-0.5 rounded-[10px] py-1.5 text-[10.5px] font-medium text-muted">
            <Menu className="size-[20px] text-faint" />
            Mais
          </button>
        </div>
      </nav>
      {la.modal}
    </div>
  );
}
