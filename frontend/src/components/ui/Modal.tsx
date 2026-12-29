import { X } from "lucide-react";
import { useEffect, type ReactNode } from "react";

export default function Modal({
  title,
  onClose,
  children,
  size = "max-w-lg"
}: {
  title: string;
  onClose: () => void;
  children: ReactNode;
  size?: string;
}) {
  useEffect(() => {
    const handleKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-[70] flex items-center justify-center bg-black/70 p-4 backdrop-blur-sm"
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) onClose();
      }}
    >
      <section
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`max-h-[90vh] w-full ${size} overflow-y-auto rounded-2xl border border-line bg-[#0d1527] shadow-2xl`}
      >
        <header className="sticky top-0 z-10 flex items-center justify-between border-b border-line bg-[#0d1527] px-5 py-4">
          <h2 className="text-sm font-semibold text-slate-100">{title}</h2>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close dialog"
            className="rounded-md p-1 text-slate-500 hover:bg-white/5 hover:text-white"
          >
            <X size={17} />
          </button>
        </header>
        <div className="p-5">{children}</div>
      </section>
    </div>
  );
}
