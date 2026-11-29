import { lazy, Suspense } from "react";
import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { useThemeSync } from "@/theme/useTheme";
import { useProfile } from "@/store/profile";
import { DashboardPage } from "@/pages/Dashboard";

const OnboardingPage = lazy(() => import("@/pages/Onboarding").then((m) => ({ default: m.OnboardingPage })));
const StudyPage = lazy(() => import("@/pages/Study").then((m) => ({ default: m.StudyPage })));
const TrainingPage = lazy(() => import("@/pages/Training").then((m) => ({ default: m.TrainingPage })));
const NutritionPage = lazy(() => import("@/pages/Nutrition").then((m) => ({ default: m.NutritionPage })));
const ProfilePage = lazy(() => import("@/pages/Profile").then((m) => ({ default: m.ProfilePage })));
const RoutinePage = lazy(() => import("@/pages/Routine").then((m) => ({ default: m.RoutinePage })));
const HabitsPage = lazy(() => import("@/pages/Habits").then((m) => ({ default: m.HabitsPage })));
const WellbeingPage = lazy(() => import("@/pages/Wellbeing").then((m) => ({ default: m.WellbeingPage })));
const ProgressPage = lazy(() => import("@/pages/Progress").then((m) => ({ default: m.ProgressPage })));

const Loading = () => <div className="grid min-h-[40vh] place-items-center"><div className="size-6 animate-spin rounded-full border-2 border-line border-t-primary" /></div>;

function RequireOnboarding({ children }: { children: React.ReactNode }) {
  const done = useProfile((s) => Boolean(s.profile.completedAt));
  return done ? <>{children}</> : <Navigate to="/triagem" replace />;
}

export function App() {
  useThemeSync();
  return (
    // HashRouter: funciona em qualquer hospedagem estática (GitHub Pages) sem regras de rewrite.
    <HashRouter>
      <Suspense fallback={<Loading />}>
      <Routes>
        <Route path="/triagem" element={<OnboardingPage />} />
        <Route
          element={
            <RequireOnboarding>
              <AppShell />
            </RequireOnboarding>
          }
        >
          <Route index element={<DashboardPage />} />
          <Route path="rotina" element={<RoutinePage />} />
          <Route path="habitos" element={<HabitsPage />} />
          <Route path="estudos" element={<StudyPage />} />
          <Route path="bem-estar" element={<WellbeingPage />} />
          <Route path="progresso" element={<ProgressPage />} />
          <Route path="treinos" element={<TrainingPage />} />
          <Route path="alimentacao" element={<NutritionPage />} />
          <Route path="perfil" element={<ProfilePage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
      </Suspense>
    </HashRouter>
  );
}
