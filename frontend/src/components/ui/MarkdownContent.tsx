import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

export default function MarkdownContent({ content }: { content: string }) {
  return (
    <div className="break-words text-sm leading-relaxed text-slate-300">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          h1: ({ children }) => <h1 className="mb-2 mt-4 text-lg font-semibold text-slate-100">{children}</h1>,
          h2: ({ children }) => <h2 className="mb-2 mt-4 text-base font-semibold text-slate-100">{children}</h2>,
          h3: ({ children }) => <h3 className="mb-2 mt-3 text-sm font-semibold text-slate-100">{children}</h3>,
          p: ({ children }) => <p className="my-2 leading-relaxed">{children}</p>,
          a: ({ href, children }) => (
            <a href={href} target="_blank" rel="noreferrer" className="text-indigo-300 underline decoration-indigo-300/30 underline-offset-2">
              {children}
            </a>
          ),
          ul: ({ children }) => <ul className="my-2 list-disc space-y-1 pl-5 marker:text-slate-500">{children}</ul>,
          ol: ({ children }) => <ol className="my-2 list-decimal space-y-1 pl-5 marker:text-slate-500">{children}</ol>,
          blockquote: ({ children }) => (
            <blockquote className="my-3 border-l-2 border-indigo-400/40 pl-3 text-slate-400">{children}</blockquote>
          ),
          pre: ({ children }) => (
            <pre className="my-3 overflow-x-auto rounded-lg border border-line bg-[#080e1b] p-3 text-xs leading-relaxed">
              {children}
            </pre>
          ),
          code: ({ className, children }) => (
            <code className={`${className ?? ""} rounded bg-white/[0.06] px-1 py-0.5 font-mono text-[0.9em] text-indigo-100`}>
              {children}
            </code>
          ),
          table: ({ children }) => (
            <div className="my-3 overflow-x-auto">
              <table className="w-full border-collapse text-xs">{children}</table>
            </div>
          ),
          th: ({ children }) => <th className="border border-line bg-white/[0.03] px-2 py-1.5 text-left text-slate-200">{children}</th>,
          td: ({ children }) => <td className="border border-line px-2 py-1.5 text-slate-400">{children}</td>,
          hr: () => <hr className="my-4 border-line" />
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}
