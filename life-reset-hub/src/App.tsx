import { HashRouter, Navigate, Route, Routes } from "react-router-dom";
import { AppShell } from "@/components/layout/AppShell";
import { useThemeSync } from "@/theme/useTheme";
import { useProfile } from "@/store/profile";
import { DashboardPage } from "@/pages/Dashboard";
import { OnboardingPage } from "@/pages/Onboarding";
import { StudyPage } from "@/pages/Study";
import { TrainingPage } from "@/pages/Training";
import { NutritionPage } from "@/pages/Nutrition";
import { ProfilePage } from "@/pages/Profile";

function RequireOnboarding({ children }: { children: React.ReactNode }) {
  const done = useProfile((s) => Boolean(s.profile.completedAt));
  return done ? <>{children}</> : <Navigate to="/triagem" replace />;
}

export function App() {
  useThemeSync();
  return (
    // HashRouter: funciona em qualquer hospedagem estática (GitHub Pages) sem regras de rewrite.
    <HashRouter>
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
          <Route path="estudos" element={<StudyPage />} />
          <Route path="treinos" element={<TrainingPage />} />
          <Route path="alimentacao" element={<NutritionPage />} />
          <Route path="perfil" element={<ProfilePage />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </HashRouter>
  );
}
