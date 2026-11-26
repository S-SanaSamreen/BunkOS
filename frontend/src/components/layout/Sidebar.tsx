"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { clsx } from "clsx";
import { useAuth } from "@/contexts/AuthContext";
import { canAccessWorkspace, type WorkspaceKey } from "@/lib/permissions";

interface NavItem {
  workspace: WorkspaceKey;
  label: string;
  href: string;
  icon: string;
}

const NAV_ITEMS: NavItem[] = [
  { workspace: "control",    label: "Control",    href: "/control",    icon: "⚙" },
  { workspace: "enterprise", label: "Enterprise", href: "/enterprise", icon: "🏢" },
  { workspace: "network",    label: "Network",    href: "/network",    icon: "🔗" },
  { workspace: "station",    label: "Station",    href: "/station",    icon: "⛽" },
  { workspace: "customer",   label: "Customer",   href: "/customer",   icon: "👤" },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user } = useAuth();
  const permissions = user?.permissions ?? [];

  return (
    <aside className="flex h-full w-56 flex-col border-r border-slate-200 bg-slate-900">
      {/* Logo */}
      <div className="flex h-14 items-center px-4">
        <span className="text-lg font-bold tracking-tight text-white">BunkOS</span>
      </div>

      {/* Workspace nav */}
      <nav className="flex-1 overflow-y-auto px-2 py-2" aria-label="Workspace navigation">
        {NAV_ITEMS.map(({ workspace, label, href, icon }) => {
          const allowed = canAccessWorkspace(permissions, workspace);
          const active = pathname.startsWith(href);
          return (
            <Link
              key={workspace}
              href={allowed ? href : "#"}
              aria-disabled={!allowed}
              aria-current={active ? "page" : undefined}
              className={clsx(
                "mb-1 flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-slate-700 text-white"
                  : allowed
                    ? "text-slate-300 hover:bg-slate-800 hover:text-white"
                    : "cursor-not-allowed text-slate-600",
              )}
            >
              <span aria-hidden="true">{icon}</span>
              {label}
              {!allowed && (
                <span className="ml-auto text-xs text-slate-600" aria-label="No access">
                  🔒
                </span>
              )}
            </Link>
          );
        })}
      </nav>

      {/* User info */}
      {user && (
        <div className="border-t border-slate-700 px-4 py-3">
          <p className="truncate text-xs font-medium text-slate-300">{user.full_name}</p>
          <p className="truncate text-xs text-slate-500">{user.email}</p>
        </div>
      )}
    </aside>
  );
}
