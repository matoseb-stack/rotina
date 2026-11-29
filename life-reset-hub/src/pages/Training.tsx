import { useState } from "react";
import { CalendarDays, Dumbbell, HeartPulse, LayoutTemplate, Library } from "lucide-react";
import { PageHeader, Segmented } from "@/components/ui";
import { WeekView } from "./training/WeekView";
import { WorkoutsView } from "./training/WorkoutsView";
import { ExerciseCatalog } from "./training/ExerciseCatalog";
import { CardioView } from "./training/CardioView";
import { TemplatesView } from "./training/TemplatesView";

type Tab = "week" | "workouts" | "catalog" | "cardio" | "templates";

export function TrainingPage() {
  const [tab, setTab] = useState<Tab>("week");
  return (
    <>
      <PageHeader title="Treinos" subtitle="Monte sua semana, escolha exercícios, encaixe cardio e use modelos prontos." />
      <Segmented
        className="mb-5"
        value={tab}
        onChange={setTab}
        options={[
          { value: "week", label: <><CalendarDays className="size-4" /> Semana</> },
          { value: "workouts", label: <><Dumbbell className="size-4" /> Meus treinos</> },
          { value: "catalog", label: <><Library className="size-4" /> Exercícios</> },
          { value: "cardio", label: <><HeartPulse className="size-4" /> Corrida e cardio</> },
          { value: "templates", label: <><LayoutTemplate className="size-4" /> Modelos</> },
        ]}
      />
      <div key={tab} className="page-in">
        {tab === "week" && <WeekView onGoTemplates={() => setTab("templates")} />}
        {tab === "workouts" && <WorkoutsView onGoTemplates={() => setTab("templates")} />}
        {tab === "catalog" && <ExerciseCatalog />}
        {tab === "cardio" && <CardioView />}
        {tab === "templates" && <TemplatesView onApplied={() => setTab("week")} />}
      </div>
    </>
  );
}
