import { Settings2 } from "lucide-react";
import { NavLink } from "react-router-dom";

import Brand from "./Brand";
import { navigation } from "../services/navigation";

interface SidebarProps {
  onNavigate?: () => void;
}

export default function Sidebar({ onNavigate }: SidebarProps) {
  return (
    <aside className="flex h-full w-64 shrink-0 flex-col border-r border-line bg-[#0a1020] px-4 py-6">
      <Brand />
      <div className="mb-3 mt-10 px-3 text-[10px] font-semibold uppercase tracking-[0.18em] text-slate-600">
        Workspace
      </div>
      <nav aria-label="Main navigation" className="space-y-1">
        {navigation
          .filter(({ path }) => path !== "/settings")
          .map(({ label, path, icon: Icon }) => (
            <NavLink
              key={path}
              to={path}
              end={path === "/"}
              onClick={onNavigate}
              className={({ isActive }) =>
                `group flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors duration-150 ${
                  isActive
                    ? "bg-indigo-500/12 text-indigo-200 ring-1 ring-inset ring-indigo-400/10"
                    : "text-slate-400 hover:bg-white/[0.035] hover:text-slate-200"
                }`
              }
            >
              <Icon size={17} strokeWidth={1.8} aria-hidden="true" />
              <span>{label}</span>
            </NavLink>
          ))}
      </nav>
      <div className="mt-auto border-t border-line pt-4">
        <NavLink
          to="/settings"
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-lg px-3 py-2.5 text-[13px] font-medium transition-colors ${
              isActive
                ? "bg-indigo-500/12 text-indigo-200"
                : "text-slate-400 hover:bg-white/[0.035] hover:text-slate-200"
            }`
          }
        >
          <Settings2 size={17} strokeWidth={1.8} aria-hidden="true" />
          <span>Settings</span>
        </NavLink>
        <div className="mt-5 rounded-xl border border-line bg-white/[0.02] p-3.5">
          <p className="text-xs font-medium text-slate-300">Built for clarity</p>
          <p className="mt-1.5 text-[11px] leading-relaxed text-slate-500">
            A focused workspace for understanding RAG quality.
          </p>
        </div>
      </div>
    </aside>
  );
}
