import { lazy, Suspense } from "react";
import { parsePlainMarkdown } from "@/lib/plainMarkdown";

const FullMarkdown = lazy(() => import("@/components/FullMarkdown"));

/** A short AI summary. Loads the full markdown parser only if the text needs it. */
export function SummaryText({ children }: { children: string }) {
  const paragraphs = parsePlainMarkdown(children);
  if (!paragraphs) {
    return (
      <Suspense fallback={<p>{children}</p>}>
        <FullMarkdown>{children}</FullMarkdown>
      </Suspense>
    );
  }
  return paragraphs.map((spans, i) => (
    <p key={i}>
      {spans.map(({ text, mark: Mark }, j) => (Mark ? <Mark key={j}>{text}</Mark> : text))}
    </p>
  ));
}
