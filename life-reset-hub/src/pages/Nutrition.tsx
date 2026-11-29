import { useState } from "react";
import { Camera, Database, Droplets, PieChart } from "lucide-react";
import { PageHeader, Segmented } from "@/components/ui";
import { WaterView } from "./nutrition/WaterView";
import { MacrosView } from "./nutrition/MacrosView";
import { PhotoAIView } from "./nutrition/PhotoAIView";
import { DatabaseSearch } from "./nutrition/DatabaseSearch";

type Tab = "water" | "macros" | "photo" | "db";

export function NutritionPage() {
  const [tab, setTab] = useState<Tab>("water");
  return (
    <>
      <PageHeader title="Alimentação" subtitle="Hidratação, estrutura de macros e estimativa de calorias por foto com IA." />
      <Segmented
        className="mb-5"
        value={tab}
        onChange={setTab}
        options={[
          { value: "water", label: <><Droplets className="size-4" /> Água</> },
          { value: "macros", label: <><PieChart className="size-4" /> Macros e refeições</> },
          { value: "photo", label: <><Camera className="size-4" /> Foto com IA</> },
          { value: "db", label: <><Database className="size-4" /> Bases nutricionais</> },
        ]}
      />
      <div key={tab} className="page-in">
        {tab === "water" && <WaterView />}
        {tab === "macros" && <MacrosView onGoPhoto={() => setTab("photo")} onGoSearch={() => setTab("db")} />}
        {tab === "photo" && <PhotoAIView />}
        {tab === "db" && <div className="mx-auto max-w-2xl"><DatabaseSearch /></div>}
      </div>
    </>
  );
}
