import { useEffect, useState } from "react";
import { NavLink, Outlet, useLocation } from "react-router-dom";
import { Cpu, History, LayoutDashboard, Menu, ScanSearch, Settings, X } from "lucide-react";
import { ErrorBoundary } from "../components/ErrorBoundary";
import { connectionLevel, useConnection } from "../hooks/useModelStatus";
import { shortName } from "../utils/format";

const NAV = [
  { to: "/", label: "Overview", icon: LayoutDashboard, end: true },
  { to: "/analyze", label: "Analyze image", icon: ScanSearch },
  { to: "/history", label: "History", icon: History },
  { to: "/model", label: "Model", icon: Cpu },
  { to: "/settings", label: "Settings", icon: Settings },
];

const LEVEL_UI = {
  checking: { dot: "bg-faint", label: "Checking connection" },
  connected: { dot: "bg-ok", label: "Model connected" },
  degraded: { dot: "bg-warn", label: "Model unavailable" },
  offline: { dot: "bg-bad", label: "Backend offline" },
} as const;

function Logo() {
  return (
    <div className="flex items-center gap-2.5">
      <svg viewBox="0 0 32 32" className="size-7" aria-hidden>
        <rect width="32" height="32" rx="7" fill="#16181D" />
        <path d="M9 11.5 13 8h6l4 3.5-2.5 3-1.5-1.2V24h-6V13.3L11.5 14.5z" fill="none" stroke="#F7F6F3" strokeWidth="1.8" strokeLinejoin="round" />
      </svg>
      <span className="text-[15px] font-semibold tracking-[0.06em] text-ink">SLEEVE<span className="text-muted"> AI</span></span>
    </div>
  );
}

function NavItems({ onNavigate }: { onNavigate?: () => void }) {
  return (
    <nav className="flex flex-col gap-0.5" aria-label="Main">
      {NAV.map(({ to, label, icon: Icon, end }) => (
        <NavLink
          key={to}
          to={to}
          end={end}
          onClick={onNavigate}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-md px-3 py-2 text-sm transition-colors ${
              isActive ? "bg-surface font-medium text-ink shadow-[0_0_0_1px_var(--color-line)]" : "text-ink-2 hover:bg-sunken hover:text-ink"
            }`}
        >
          <Icon className="size-4" aria-hidden />
          {label}
        </NavLink>
      ))}
    </nav>
  );
}

function SidebarNote() {
  const { status } = useConnection();
  const how = status?.provider === "local" ? "local ONNX inference" : status?.provider === "roboflow" ? "Roboflow hosted inference" : "trained classifier";
  return <p className="px-1 text-[11px] leading-relaxed text-faint">Garment sleeve classification · {how}</p>;
}

function ConnectionBadge() {
  const conn = useConnection();
  const level = connectionLevel(conn);
  const ui = LEVEL_UI[level];
  return (
    <NavLink to="/model" className="block rounded-md border border-line bg-surface px-3 py-2.5 hover:border-line-strong">
      <span className="flex items-center gap-2 text-xs font-medium text-ink">
        <span className={`size-2 rounded-full ${ui.dot} ${level === "checking" ? "animate-pulse" : ""}`} aria-hidden />
        {ui.label}
      </span>
      {conn.status?.provider === "local" ? (
        <span className="mt-1 block truncate font-mono text-[11px] text-muted">
          Local model · {shortName(conn.status.backbone)}
        </span>
      ) : conn.status?.project && (
        <span className="mt-1 block truncate font-mono text-[11px] text-muted">
          {conn.status.project} · v{conn.status.model_version}
        </span>
      )}
    </NavLink>
  );
}

export function AppLayout() {
  const [open, setOpen] = useState(false);
  const location = useLocation();
  useEffect(() => { window.scrollTo(0, 0); }, [location.pathname]);

  return (
    <div className="min-h-screen lg:grid lg:grid-cols-[240px_1fr]">
      {/* Desktop sidebar */}
      <aside className="sticky top-0 hidden h-screen flex-col justify-between border-r border-line px-4 py-5 lg:flex">
        <div>
          <div className="mb-8 px-2"><Logo /></div>
          <NavItems />
        </div>
        <div className="space-y-3">
          <ConnectionBadge />
          <SidebarNote />
        </div>
      </aside>

      {/* Mobile header */}
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-paper/95 px-4 py-3 backdrop-blur lg:hidden">
        <Logo />
        <button className="btn-ghost h-9 w-9 px-0" aria-label={open ? "Close menu" : "Open menu"} aria-expanded={open} onClick={() => setOpen((o) => !o)}>
          {open ? <X className="size-5" /> : <Menu className="size-5" />}
        </button>
      </header>
      {open && (
        <div className="fixed inset-x-0 top-[57px] z-10 space-y-4 border-b border-line bg-paper px-4 pb-5 pt-3 shadow-lg lg:hidden">
          <NavItems onNavigate={() => setOpen(false)} />
          <ConnectionBadge />
        </div>
      )}

      <main className="min-w-0 px-4 py-6 sm:px-8 sm:py-8 lg:px-10">
        <div className="mx-auto max-w-[1180px]">
          <ErrorBoundary resetKey={location.pathname}>
            <Outlet />
          </ErrorBoundary>
        </div>
      </main>
    </div>
  );
}
