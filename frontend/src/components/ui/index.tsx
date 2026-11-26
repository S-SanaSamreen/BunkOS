import { type ReactNode } from "react";
import { clsx } from "clsx";

/* ── Spinner ─────────────────────────────────────────────────────────────── */
export function Spinner({ className }: { className?: string }) {
  return (
    <div
      role="status"
      aria-label="Loading"
      className={clsx(
        "inline-block h-6 w-6 animate-spin rounded-full border-2 border-current border-t-transparent",
        className,
      )}
    />
  );
}

/* ── Loading page ────────────────────────────────────────────────────────── */
export function LoadingState({ message = "Loading…" }: { message?: string }) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-3 text-slate-500">
      <Spinner className="h-8 w-8" />
      <p className="text-sm">{message}</p>
    </div>
  );
}

/* ── Empty state ─────────────────────────────────────────────────────────── */
export function EmptyState({
  title = "Nothing here yet",
  description,
  action,
}: {
  title?: string;
  description?: string;
  action?: ReactNode;
}) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-2 rounded-lg border border-dashed border-slate-300 p-8 text-center">
      <p className="font-medium text-slate-700">{title}</p>
      {description && <p className="text-sm text-slate-500">{description}</p>}
      {action && <div className="mt-2">{action}</div>}
    </div>
  );
}

/* ── Error state ─────────────────────────────────────────────────────────── */
export function ErrorState({
  title = "Something went wrong",
  message,
  retry,
}: {
  title?: string;
  message?: string;
  retry?: () => void;
}) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-2 rounded-lg border border-red-200 bg-red-50 p-8 text-center">
      <p className="font-medium text-red-700">{title}</p>
      {message && <p className="text-sm text-red-600">{message}</p>}
      {retry && (
        <button
          onClick={retry}
          className="mt-2 rounded bg-red-600 px-3 py-1.5 text-sm text-white hover:bg-red-700"
        >
          Try again
        </button>
      )}
    </div>
  );
}

/* ── Unauthorized state ──────────────────────────────────────────────────── */
export function UnauthorizedState({
  message = "You do not have permission to access this area.",
}: {
  message?: string;
}) {
  return (
    <div className="flex min-h-[200px] flex-col items-center justify-center gap-2 rounded-lg border border-amber-200 bg-amber-50 p-8 text-center">
      <p className="font-medium text-amber-800">Access Denied</p>
      <p className="text-sm text-amber-700">{message}</p>
    </div>
  );
}

/* ── Card ────────────────────────────────────────────────────────────────── */
export function Card({
  children,
  className,
}: {
  children: ReactNode;
  className?: string;
}) {
  return (
    <div className={clsx("rounded-lg border border-slate-200 bg-white p-4 shadow-sm", className)}>
      {children}
    </div>
  );
}

/* ── Badge ───────────────────────────────────────────────────────────────── */
type BadgeVariant = "default" | "success" | "warning" | "danger" | "info";

const badgeStyles: Record<BadgeVariant, string> = {
  default: "bg-slate-100 text-slate-700",
  success: "bg-green-100 text-green-700",
  warning: "bg-amber-100 text-amber-700",
  danger: "bg-red-100 text-red-700",
  info: "bg-blue-100 text-blue-700",
};

export function Badge({
  children,
  variant = "default",
}: {
  children: ReactNode;
  variant?: BadgeVariant;
}) {
  return (
    <span
      className={clsx(
        "inline-flex items-center rounded-full px-2 py-0.5 text-xs font-medium",
        badgeStyles[variant],
      )}
    >
      {children}
    </span>
  );
}

/* ── StatCard (dashboard widget foundation) ──────────────────────────────── */
export function StatCard({
  label,
  value,
  unit,
  trend,
}: {
  label: string;
  value: string | number;
  unit?: string;
  trend?: "up" | "down" | "neutral";
}) {
  const trendColor =
    trend === "up" ? "text-green-600" : trend === "down" ? "text-red-600" : "text-slate-500";
  return (
    <Card className="flex flex-col gap-1">
      <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
      <p className="text-2xl font-semibold text-slate-800">
        {value}
        {unit && <span className="ml-1 text-sm font-normal text-slate-500">{unit}</span>}
      </p>
      {trend && (
        <p className={clsx("text-xs", trendColor)}>
          {trend === "up" ? "▲" : trend === "down" ? "▼" : "—"}
        </p>
      )}
    </Card>
  );
}
