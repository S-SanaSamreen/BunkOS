"use client";

import { useEffect, type ReactNode } from "react";
import { useRouter } from "next/navigation";
import { useAuth } from "@/contexts/AuthContext";
import { canAccessWorkspace, type WorkspaceKey } from "@/lib/permissions";
import { LoadingState, UnauthorizedState } from "@/components/ui";

interface ProtectedRouteProps {
  children: ReactNode;
  workspace?: WorkspaceKey;
}

/**
 * Wraps workspace pages. Redirects to /login if unauthenticated.
 * Renders UnauthorizedState if the user lacks workspace-level permissions.
 * Backend authorization is always the authoritative check — this is UX only.
 */
export function ProtectedRoute({ children, workspace }: ProtectedRouteProps) {
  const { isAuthenticated, isLoading, user } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!isLoading && !isAuthenticated) {
      router.replace("/login");
    }
  }, [isLoading, isAuthenticated, router]);

  if (isLoading) return <LoadingState message="Verifying session…" />;
  if (!isAuthenticated) return <LoadingState message="Redirecting to login…" />;

  if (workspace) {
    const permissions = user?.permissions ?? [];
    if (!canAccessWorkspace(permissions, workspace)) {
      return (
        <UnauthorizedState message="You do not have a role assignment that grants access to this workspace." />
      );
    }
  }

  return <>{children}</>;
}
