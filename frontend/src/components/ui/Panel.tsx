import type { HTMLAttributes, ReactNode } from "react";

interface PanelProps extends HTMLAttributes<HTMLElement> {
  children: ReactNode;
  title?: string;
  description?: string;
  action?: ReactNode;
}

export default function Panel({
  children,
  title,
  description,
  action,
  className = "",
  ...props
}: PanelProps) {
  return (
    <section
      {...props}
      className={`overflow-hidden rounded-xl border border-line bg-panel/80 ${className}`}
    >
      {(title || description || action) && (
        <div className="flex flex-wrap items-start justify-between gap-3 border-b border-line px-4 py-4 sm:px-5">
          <div>
            {title && <h2 className="text-[13px] font-semibold text-slate-200">{title}</h2>}
            {description && <p className="mt-1 text-xs text-slate-500">{description}</p>}
          </div>
          {action}
        </div>
      )}
      {children}
    </section>
  );
}
