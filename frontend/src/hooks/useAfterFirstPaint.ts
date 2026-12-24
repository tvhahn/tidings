import { startTransition, useEffect, useState } from "react";

/**
 * False on a component's first render, true right after, in a low-priority pass
 * that input can interrupt. Lets a page show its text and numbers at once and
 * bring in the costly parts (a chart, the tail of a long list) a moment later.
 * Reserve the late part's space so nothing moves when it arrives.
 */
export function useAfterFirstPaint(): boolean {
  const [painted, setPainted] = useState(false);
  useEffect(() => {
    startTransition(() => setPainted(true));
  }, []);
  return painted;
}
