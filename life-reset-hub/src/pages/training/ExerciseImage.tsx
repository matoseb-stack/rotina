import { useEffect, useState } from "react";
import { Dumbbell } from "lucide-react";
import { exerciseImages } from "@/data/exercises";
import { cn } from "@/lib/utils";

/** Foto demonstrativa: alterna entre a posição inicial e final para mostrar o movimento. */
export function ExerciseImage({ imageId, alt, className, animate = false }: { imageId?: string; alt: string; className?: string; animate?: boolean }) {
  const [frame, setFrame] = useState(0);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    if (!animate || !imageId) return;
    const id = window.setInterval(() => setFrame((f) => 1 - f), 1100);
    return () => window.clearInterval(id);
  }, [animate, imageId]);

  if (!imageId || failed) {
    return (
      <div className={cn("grid place-items-center bg-gradient-to-br from-primary-soft to-secondary-soft text-primary", className)}>
        <Dumbbell className="size-8 opacity-60" />
      </div>
    );
  }
  const [a, b] = exerciseImages(imageId);
  return (
    <div className={cn("relative overflow-hidden bg-white", className)}>
      <img src={a} alt={alt} loading="lazy" onError={() => setFailed(true)} className={cn("absolute inset-0 size-full object-cover transition-opacity duration-500", animate && frame === 1 ? "opacity-0" : "opacity-100")} />
      {animate && <img src={b} alt="" loading="lazy" className={cn("absolute inset-0 size-full object-cover transition-opacity duration-500", frame === 1 ? "opacity-100" : "opacity-0")} />}
    </div>
  );
}
