import Markdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";

// 1-3 sentence summaries shouldn't produce headers or lists, but coerce them
// to inline text as a safety net so a stray `## header` or `- bullet` from the
// model never blows up the card layout.
const heading: Components["h1"] = ({ children }) => <span className="font-medium">{children}</span>;
const INLINE_COMPONENTS: Components = {
  h1: heading,
  h2: heading,
  h3: heading,
  h4: heading,
  h5: heading,
  h6: heading,
  ul: ({ children }) => <span>{children}</span>,
  ol: ({ children }) => <span>{children}</span>,
  li: ({ children }) => <span>{children} </span>,
};

export default function FullMarkdown({ children }: { children: string }) {
  return (
    <Markdown remarkPlugins={[remarkGfm]} components={INLINE_COMPONENTS}>
      {children}
    </Markdown>
  );
}
