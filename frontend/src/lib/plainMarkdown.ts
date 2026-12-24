/**
 * The sliver of markdown that short AI summaries actually use: paragraphs,
 * **bold** and *italic*. Parsing just that keeps the full markdown library
 * (~115 KB) out of the first load; anything richer returns null and the caller
 * falls back to the real thing.
 */

export type Span = { text: string; mark: "strong" | "em" | null };

const TOKEN = /\*\*([^*\n]+)\*\*|\*([^*\s][^*\n]*)\*/g;
// Anything left over that markdown (or GFM autolinking) would treat specially.
const RICHER =
  /[*_`~[\]<>\\|]|&[a-z#\d]+;|https?:|www\.|\S@\S|^\s*(?:#|[-+]\s|\d+[.)]\s|=+\s*$|-{3,})|^ {4}| {2}$/im;

/** Paragraphs of spans, or null when the text needs a full markdown parser. */
export function parsePlainMarkdown(source: string): Span[][] | null {
  if (RICHER.test(source.replace(TOKEN, "x"))) return null;
  return source
    .split(/\n\s*\n/)
    .map((paragraph) => paragraph.trim())
    .filter(Boolean)
    .map((paragraph) => {
      const spans: Span[] = [];
      let end = 0;
      for (const match of paragraph.matchAll(TOKEN)) {
        if (match.index > end) spans.push({ text: paragraph.slice(end, match.index), mark: null });
        spans.push(
          match[1] !== undefined
            ? { text: match[1], mark: "strong" }
            : { text: match[2] ?? "", mark: "em" }
        );
        end = match.index + match[0].length;
      }
      if (end < paragraph.length) spans.push({ text: paragraph.slice(end), mark: null });
      return spans;
    });
}
