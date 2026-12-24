import { useEffect, useRef } from "react";
import { bindShortcut } from "@/lib/shortcuts";

/** Binds a set of shortcuts (see `lib/shortcuts`) while the component is mounted. */
export function useShortcuts(bindings: Record<string, () => void>): void {
  const latest = useRef(bindings);
  useEffect(() => {
    latest.current = bindings;
  });
  const keys = Object.keys(bindings).join("|");
  useEffect(() => {
    if (!keys) return;
    const unbind = keys
      .split("|")
      .map((combo) => bindShortcut(combo, () => latest.current[combo]?.()));
    return () => unbind.forEach((off) => off());
  }, [keys]);
}
