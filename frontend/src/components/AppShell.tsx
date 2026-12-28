"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  BarChart3,
  Bell,
  BookOpen,
  Building2,
  Bus,
  CalendarCheck,
  Compass,
  FileSpreadsheet,
  Globe,
  GraduationCap,
  LayoutDashboard,
  LogOut,
  Menu,
  MessageSquareWarning,
  MessagesSquare,
  Settings,
  ShieldCheck,
  Sparkles,
  UserCircle,
  Users,
  Vote,
  Wallet,
  X,
} from "lucide-react";
import { apiFetch, buildWsUrl } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { ROLE_LABELS, type Role } from "@/lib/types";

interface NavItem {
  label: string;
  href: string;
  icon: React.ComponentType<{ className?: string }>;
  roles: Role[];
  group: string;
}

const NAV_ITEMS: NavItem[] = [
  { label: "Dashboard", href: "/dashboard", icon: LayoutDashboard, group: "Overview", roles: ["SUPER_ADMIN", "PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT", "DRIVER"] },
  { label: "Super Admin", href: "/super-admin", icon: Building2, group: "Platform", roles: ["SUPER_ADMIN"] },
  { label: "Students", href: "/students", icon: GraduationCap, group: "Campus", roles: ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT"] },
  { label: "Staff & Teachers", href: "/staff", icon: Users, group: "Campus", roles: ["PRINCIPAL", "ADMIN"] },
  { label: "Attendance", href: "/attendance", icon: CalendarCheck, group: "Academics", roles: ["PRINCIPAL", "ADMIN", "TEACHER", "PARENT", "STUDENT"] },
  { label: "Academics", href: "/academics", icon: BookOpen, group: "Academics", roles: ["PRINCIPAL", "ADMIN", "TEACHER", "PARENT", "STUDENT"] },
  { label: "Fees & Payments", href: "/fees", icon: Wallet, group: "Operations", roles: ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "PARENT", "STUDENT"] },
  { label: "Transport & GPS", href: "/transport", icon: Bus, group: "Operations", roles: ["PRINCIPAL", "ADMIN", "TEACHER", "PARENT", "STUDENT", "DRIVER"] },
  { label: "Trips & Events", href: "/trips", icon: Compass, group: "Operations", roles: ["PRINCIPAL", "ADMIN", "TEACHER", "PARENT", "STUDENT"] },
  { label: "Notices", href: "/notices", icon: Bell, group: "Communication", roles: ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT", "DRIVER"] },
  { label: "Complaints", href: "/complaints", icon: MessageSquareWarning, group: "Communication", roles: ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT", "DRIVER"] },
  { label: "Polls", href: "/polls", icon: Vote, group: "Communication", roles: ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT"] },
  { label: "Class Community", href: "/community", icon: MessagesSquare, group: "Communication", roles: ["PRINCIPAL", "ADMIN", "TEACHER", "STUDENT"] },
  { label: "AI Assistant", href: "/ai-assistant", icon: Sparkles, group: "Intelligence", roles: ["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT"] },
  { label: "Import / Export", href: "/import-export", icon: FileSpreadsheet, group: "Administration", roles: ["PRINCIPAL", "ADMIN"] },
  { label: "Website CMS", href: "/website-cms", icon: Globe, group: "Administration", roles: ["PRINCIPAL", "ADMIN"] },
  { label: "Settings & Privacy", href: "/settings", icon: Settings, group: "Administration", roles: ["SUPER_ADMIN", "PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT", "DRIVER"] },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [toast, setToast] = useState<string | null>(null);

  useEffect(() => {
    if (!loading && !user) {
      router.replace("/login");
    }
  }, [loading, user, router]);

  useEffect(() => {
    if (!user) return;
    apiFetch("/comms/notifications/?page_size=10")
      .then((d) => setNotifications(d?.results || []))
      .catch(() => {});

    // Live WebSocket notifications (falls back gracefully if unavailable)
    let ws: WebSocket | null = null;
    try {
      ws = new WebSocket(buildWsUrl("/notifications/"));
      ws.onmessage = (evt) => {
        try {
          const payload = JSON.parse(evt.data);
          setToast(`${payload.title || "Update"}`);
          setTimeout(() => setToast(null), 5000);
          apiFetch("/comms/notifications/?page_size=10").then((d) => setNotifications(d?.results || [])).catch(() => {});
        } catch {}
      };
    } catch {}
    return () => {
      try { ws?.close(); } catch {}
    };
  }, [user]);

  if (loading || !user) {
    return (
      <div className="min-h-screen flex items-center justify-center bg-surface">
        <div className="flex flex-col items-center gap-3 text-slate-600">
          <div className="h-8 w-8 rounded-full border-2 border-brand-600 border-t-transparent animate-spin" />
          <p className="text-sm font-medium">Loading SchoolOS workspace...</p>
        </div>
      </div>
    );
  }

  const visibleNav = NAV_ITEMS.filter((i) => i.roles.includes(user.role));
  const groups = Array.from(new Set(visibleNav.map((n) => n.group)));
  const unreadCount = notifications.filter((n) => !n.is_read).length;
  const mobileBottomNav = visibleNav.slice(0, 5);

  const markAllRead = async () => {
    await apiFetch("/comms/notifications/mark-all-read/", { method: "POST" }).catch(() => {});
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  const sidebarContent = (
    <div className="flex h-full flex-col bg-navy-900 text-slate-200">
      <div className="flex items-center justify-between px-5 py-4 border-b border-white/10">
        <Link href="/dashboard" className="flex items-center gap-2.5">
          <div className="h-8 w-8 rounded-lg bg-brand-600 flex items-center justify-center text-white font-bold text-sm">
            S
          </div>
          <div>
            <p className="text-sm font-semibold text-white leading-tight">SchoolOS</p>
            <p className="text-[11px] text-slate-400 truncate max-w-[140px]">
              {user.school_name || "Platform Console"}
            </p>
          </div>
        </Link>
        <button className="lg:hidden text-slate-400 hover:text-white" onClick={() => setSidebarOpen(false)}>
          <X className="h-5 w-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-5">
        {groups.map((grp) => (
          <div key={grp}>
            <p className="px-3 mb-1.5 text-[10px] font-semibold uppercase tracking-widest text-slate-500">
              {grp}
            </p>
            <div className="space-y-0.5">
              {visibleNav
                .filter((n) => n.group === grp)
                .map((item) => {
                  const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(item.href));
                  const Icon = item.icon;
                  return (
                    <Link
                      key={item.href}
                      href={item.href}
                      onClick={() => setSidebarOpen(false)}
                      className={`flex items-center gap-2.5 rounded-lg px-3 py-2 text-[13px] font-medium transition ${
                        active
                          ? "bg-brand-600 text-white shadow-sm"
                          : "text-slate-300 hover:bg-white/5 hover:text-white"
                      }`}
                    >
                      <Icon className="h-4 w-4 shrink-0 opacity-90" />
                      <span className="truncate">{item.label}</span>
                    </Link>
                  );
                })}
            </div>
          </div>
        ))}
      </nav>

      <div className="border-t border-white/10 p-3 space-y-2">
        {user.school_slug && (
          <Link
            href={`/site/${user.school_slug}`}
            target="_blank"
            className="flex items-center gap-2 rounded-lg px-3 py-2 text-xs text-slate-300 hover:bg-white/5 hover:text-white"
          >
            <Globe className="h-3.5 w-3.5" />
            <span>Public School Website</span>
          </Link>
        )}
        <div className="flex items-center justify-between px-3 py-2 rounded-lg bg-white/5">
          <div className="min-w-0">
            <p className="text-xs font-medium text-white truncate">{user.full_name}</p>
            <p className="text-[10px] text-slate-400 truncate">{ROLE_LABELS[user.role]}</p>
          </div>
          <button
            onClick={logout}
            title="Sign out"
            className="p-1.5 rounded-md text-slate-400 hover:text-white hover:bg-white/10"
          >
            <LogOut className="h-4 w-4" />
          </button>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-surface">
      {/* Desktop sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 fixed inset-y-0 left-0 z-30">
        {sidebarContent}
      </aside>

      {/* Mobile drawer */}
      {sidebarOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="w-64 shrink-0">{sidebarContent}</div>
          <div className="flex-1 bg-navy-950/50" onClick={() => setSidebarOpen(false)} />
        </div>
      )}

      {/* Main area */}
      <div className="flex-1 lg:pl-64 flex flex-col min-w-0">
        <header className="sticky top-0 z-20 h-16 bg-white/95 backdrop-blur border-b border-slate-200 px-4 lg:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              className="lg:hidden p-2 rounded-lg text-slate-600 hover:bg-slate-100"
              onClick={() => setSidebarOpen(true)}
            >
              <Menu className="h-5 w-5" />
            </button>
            <div className="hidden sm:flex items-center gap-2 text-xs text-slate-500">
              <ShieldCheck className="h-4 w-4 text-brand-600" />
              <span className="font-medium text-slate-700">{ROLE_LABELS[user.role]}</span>
              {user.school_name && (
                <>
                  <span className="text-slate-300">/</span>
                  <span className="truncate max-w-[200px]">{user.school_name}</span>
                </>
              )}
            </div>
            {user.is_demo_school && (
              <span className="hidden md:inline-flex badge bg-amber-50 text-amber-800 border border-amber-200">
                Fictional Demo Data
              </span>
            )}
          </div>

          <div className="flex items-center gap-2">
            {["PRINCIPAL", "ADMIN", "ACCOUNTANT", "TEACHER", "PARENT", "STUDENT"].includes(user.role) && (
              <Link href="/ai-assistant" className="btn-secondary !py-1.5 !px-3 text-xs">
                <Sparkles className="h-3.5 w-3.5 text-brand-600" />
                <span className="hidden sm:inline">AI Assistant</span>
              </Link>
            )}

            <div className="relative">
              <button
                onClick={() => setNotifOpen((o) => !o)}
                className="relative p-2 rounded-lg text-slate-600 hover:bg-slate-100"
                aria-label="Notifications"
              >
                <Bell className="h-4 w-4" />
                {unreadCount > 0 && (
                  <span className="absolute top-1.5 right-1.5 h-2 w-2 rounded-full bg-rose-500" />
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 card shadow-elevated z-40">
                  <div className="flex items-center justify-between px-4 py-3 border-b border-slate-100">
                    <span className="text-xs font-semibold text-slate-800">Notifications ({unreadCount} unread)</span>
                    <button onClick={markAllRead} className="text-[11px] font-medium text-brand-600 hover:underline">
                      Mark all read
                    </button>
                  </div>
                  <div className="max-h-72 overflow-y-auto divide-y divide-slate-100">
                    {notifications.length === 0 ? (
                      <p className="p-4 text-xs text-slate-500 text-center">No notifications yet.</p>
                    ) : (
                      notifications.map((n) => (
                        <div key={n.id} className={`p-3 text-xs ${n.is_read ? "bg-white" : "bg-brand-50/40"}`}>
                          <p className="font-medium text-slate-900">{n.title}</p>
                          <p className="text-slate-500 mt-0.5">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <Link href="/settings" className="p-2 rounded-lg text-slate-600 hover:bg-slate-100" title="Profile & Settings">
              <UserCircle className="h-4 w-4" />
            </Link>
          </div>
        </header>

        {toast && (
          <div className="fixed bottom-20 lg:bottom-6 right-6 z-50 rounded-lg bg-navy-900 text-white px-4 py-3 text-sm shadow-elevated flex items-center gap-2">
            <Bell className="h-4 w-4 text-brand-200" />
            <span>{toast}</span>
          </div>
        )}

        <main className="flex-1 p-4 lg:p-6 pb-24 lg:pb-8 max-w-[1440px] w-full mx-auto">
          {children}
        </main>

        {/* Mobile bottom navigation */}
        <nav className="lg:hidden fixed bottom-0 inset-x-0 z-30 bg-white border-t border-slate-200 px-2 py-1.5 flex items-center justify-around">
          {mobileBottomNav.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href || (item.href !== "/dashboard" && pathname.startsWith(item.href));
            return (
              <Link
                key={item.href}
                href={item.href}
                className={`flex flex-col items-center gap-0.5 px-2 py-1 rounded-lg text-[10px] font-medium ${
                  active ? "text-brand-600" : "text-slate-500"
                }`}
              >
                <Icon className="h-4 w-4" />
                <span className="truncate max-w-[60px]">{item.label.split(" ")[0]}</span>
              </Link>
            );
          })}
        </nav>
      </div>
    </div>
  );
}
