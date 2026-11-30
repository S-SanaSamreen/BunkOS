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
  { workspace: "logistics", label: "Logistics", href: "/logistics", icon: "🚚" },
  { workspace: "refinery",  label: "Refinery & Trade", href: "/refinery",  icon: "🏭" },
  { workspace: "intelligence", label: "Intelligence", href: "/intelligence", icon: "📊" },
];

export function Sidebar() {
  const pathname = usePathname();
  const { user } = useAuth();
  const permissions = user?.permissions ?? [];

  // Filter navigation items to only those the user can access
  const accessibleItems = NAV_ITEMS.filter(({ workspace }) =>
    canAccessWorkspace(permissions, workspace)
  );

  return (
    <aside className="flex h-full w-56 flex-col border-r border-slate-200 bg-slate-900">
      {/* Logo */}
      <div className="flex h-14 items-center px-4">
        <span className="text-lg font-bold tracking-tight text-white">BunkOS</span>
      </div>

      {/* Workspace nav */}
      <nav className="flex-1 overflow-y-auto px-2 py-2" aria-label="Workspace navigation">
        {accessibleItems.map(({ workspace, label, href, icon }) => {
          const active = pathname.startsWith(href);
          return (
            <Link
              key={workspace}
              href={href}
              aria-current={active ? "page" : undefined}
              className={clsx(
                "mb-1 flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors",
                active
                  ? "bg-slate-700 text-white"
                  : "text-slate-300 hover:bg-slate-800 hover:text-white"
              )}
            >
              <span aria-hidden="true">{icon}</span>
              {label}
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
