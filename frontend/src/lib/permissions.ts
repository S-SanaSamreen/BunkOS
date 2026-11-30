/** Permission utility — checks permission codes held in the active session. */

export function hasPermission(permissions: string[], code: string): boolean {
  return permissions.includes(code);
}

export function hasAnyPermission(permissions: string[], codes: string[]): boolean {
  return codes.some((c) => permissions.includes(c));
}

export function hasAllPermissions(permissions: string[], codes: string[]): boolean {
  return codes.every((c) => permissions.includes(c));
}

/** Workspace access guards derived from permission prefixes. */
export const WORKSPACE_PERMISSIONS = {
  control: "platform:",
  enterprise: "enterprise:",
  network: "network:",
  station: "station:",
  customer: "customer:",
  logistics: "logistics:",
  refinery: "refinery:",
  intelligence: "intelligence:",
} as const;

export type WorkspaceKey = keyof typeof WORKSPACE_PERMISSIONS;

export function canAccessWorkspace(permissions: string[], workspace: WorkspaceKey): boolean {
  const prefix = WORKSPACE_PERMISSIONS[workspace];
  return permissions.some((p) => p.startsWith(prefix));
}
