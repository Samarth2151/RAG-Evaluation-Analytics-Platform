import { Menu } from "lucide-react";
import { useLocation } from "react-router-dom";

import { navigation } from "../services/navigation";

interface HeaderProps {
  onMenuClick: () => void;
}

export default function Header({ onMenuClick }: HeaderProps) {
  const { pathname } = useLocation();
  const currentPage = navigation.find((item) => item.path === pathname);

  return (
    <header className="flex h-[72px] shrink-0 items-center justify-between border-b border-line px-5 sm:px-8">
      <div className="flex items-center gap-3">
        <button
          type="button"
          aria-label="Open navigation"
          onClick={onMenuClick}
          className="rounded-lg p-2 text-slate-400 transition hover:bg-white/[0.06] hover:text-white lg:hidden"
        >
          <Menu size={19} aria-hidden="true" />
        </button>
        <div>
          <p className="text-sm font-semibold text-slate-100">
            {currentPage?.label ?? "Dashboard"}
          </p>
          <p className="mt-0.5 hidden text-[11px] text-slate-500 sm:block">
            RAG Evaluation &amp; Analytics
          </p>
        </div>
      </div>
      <div className="rounded-full border border-line bg-white/[0.025] px-3 py-1.5">
        <span className="text-[11px] font-medium text-slate-500">RAG quality workspace</span>
      </div>
    </header>
  );
}
