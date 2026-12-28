"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  AlertTriangle,
  ArrowUpRight,
  Bell,
  BookOpen,
  Building2,
  Bus,
  Calendar,
  CalendarCheck,
  GraduationCap,
  Users,
  Wallet,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, PageHeader, StatCard, StatusBadge } from "@/components/ui";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDate } from "@/lib/types";

const PIE_COLORS = ["#059669", "#2563EB", "#D97706", "#E11D48"];

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<any>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!user) return;
    apiFetch("/analytics/dashboard/")
      .then(setData)
      .catch((e) => setError(e.message));
  }, [user]);

  return (
    <AppShell>
      {error && (
        <div className="card p-4 mb-4 border-rose-200 bg-rose-50 text-sm text-rose-700">{error}</div>
      )}
      {!data ? (
        <LoadingBlock label="Aggregating live metrics from PostgreSQL..." />
      ) : data.role === "SUPER_ADMIN" ? (
        <SuperAdminSummary data={data} />
      ) : ["PRINCIPAL", "ADMIN", "ACCOUNTANT"].includes(data.role) ? (
        <ManagementDashboard data={data} />
      ) : data.role === "TEACHER" ? (
        <TeacherDashboard data={data} />
      ) : data.role === "PARENT" ? (
        <ParentDashboard data={data} />
      ) : data.role === "STUDENT" ? (
        <StudentDashboard data={data} />
      ) : (
        <DriverDashboard data={data} />
      )}
    </AppShell>
  );
}

function SuperAdminSummary({ data }: { data: any }) {
  const k = data.kpis;
  return (
    <>
      <PageHeader
        title="Platform Overview"
        subtitle="Multi-tenant health and registered schools across SchoolOS."
        actions={
          <Link href="/super-admin" className="btn-navy">
            Manage Schools <ArrowUpRight className="h-4 w-4" />
          </Link>
        }
      />
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard label="Registered Schools" value={k.total_schools} sublabel={`${k.active_schools} active`} icon={<Building2 className="h-5 w-5" />} tone="navy" />
        <StatCard label="Total Enrolled Students" value={k.total_students.toLocaleString()} icon={<GraduationCap className="h-5 w-5" />} tone="blue" />
        <StatCard label="Platform Users" value={k.total_users.toLocaleString()} icon={<Users className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Subscription Plans" value={k.total_plans} icon={<Wallet className="h-5 w-5" />} tone="amber" />
      </div>
      <div className="card overflow-hidden">
        <div className="px-5 py-4 border-b border-slate-100">
          <h2 className="text-sm font-semibold text-slate-900">Tenant Schools</h2>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr>
                <th className="th">School</th>
                <th className="th">Code</th>
                <th className="th">Plan</th>
                <th className="th">Students</th>
                <th className="th">Users</th>
                <th className="th">Status</th>
              </tr>
            </thead>
            <tbody>
              {data.schools.map((s: any) => (
                <tr key={s.id} className="hover:bg-slate-50">
                  <td className="td font-medium text-slate-900">
                    {s.name} {s.is_demo && <span className="ml-1 badge bg-amber-50 text-amber-700">DEMO</span>}
                  </td>
                  <td className="td font-mono text-xs">{s.code}</td>
                  <td className="td">{s.plan}</td>
                  <td className="td tabular-nums">{s.students.toLocaleString()}</td>
                  <td className="td tabular-nums">{s.users.toLocaleString()}</td>
                  <td className="td"><StatusBadge value={s.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </>
  );
}

function ManagementDashboard({ data }: { data: any }) {
  const k = data.kpis;
  const c = data.charts;
  const cur = data.school?.currency || "INR";

  return (
    <>
      <PageHeader
        title={`${data.role === "ACCOUNTANT" ? "Finance" : data.role === "ADMIN" ? "Operations" : "Principal"} Dashboard`}
        subtitle={`Live metrics computed from ${data.school?.name || "campus"} PostgreSQL records${data.school?.is_demo ? " (fictional demo data)" : ""}.`}
        actions={
          <>
            <Link href="/attendance" className="btn-secondary">Attendance</Link>
            <Link href="/students" className="btn-navy">Manage Students</Link>
          </>
        }
      />

      {k.open_emergencies > 0 && (
        <div className="mb-5 rounded-xl bg-rose-600 text-white px-5 py-3.5 flex items-center justify-between gap-3">
          <div className="flex items-center gap-2.5 text-sm font-medium">
            <AlertTriangle className="h-5 w-5" />
            <span>{k.open_emergencies} unresolved transport emergency alert(s) active.</span>
          </div>
          <Link href="/transport" className="rounded-lg bg-white/20 px-3 py-1.5 text-xs font-semibold hover:bg-white/30">
            Inspect Buses
          </Link>
        </div>
      )}

      {/* Primary KPIs */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard label="Total Students" value={k.total_students.toLocaleString()} sublabel={`${k.total_teachers} teachers · ${k.total_staff} staff`} icon={<GraduationCap className="h-5 w-5" />} tone="navy" />
        <StatCard label="Daily Attendance" value={`${k.daily_attendance_pct}%`} sublabel={`${k.daily_present}/${k.daily_total} on ${k.daily_attendance_date || "latest"}`} icon={<CalendarCheck className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Fee Collected" value={formatCurrency(k.fee_collected, cur)} sublabel={`${k.fee_collection_rate}% of ${formatCurrency(k.fee_billed, cur)}`} icon={<Wallet className="h-5 w-5" />} tone="blue" />
        <StatCard label="Pending Fees" value={formatCurrency(k.fee_pending, cur)} sublabel={`${k.active_buses}/${k.total_buses} buses active · ${k.open_complaints} complaints`} icon={<Bus className="h-5 w-5" />} tone="amber" />
      </div>

      {/* Charts Grid */}
      <div className="grid lg:grid-cols-2 gap-5 mb-6">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Attendance Trend (14 Days)</h2>
            <span className="text-xs text-slate-500">Present + Late %</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={c.attendance_trend}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="date" tickFormatter={(d) => String(d).slice(5)} fontSize={11} stroke="#64748B" />
                <YAxis domain={[70, 100]} unit="%" fontSize={11} stroke="#64748B" />
                <Tooltip formatter={(val: any) => [`${val}%`, "Attendance"]} />
                <Line type="monotone" dataKey="percentage" stroke="#2563EB" strokeWidth={2.5} dot={{ r: 3 }} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Fee Collection by Month</h2>
            <span className="text-xs text-slate-500">Sandbox & offline receipts</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.fee_collection_monthly}>
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis dataKey="month" fontSize={11} stroke="#64748B" />
                <YAxis fontSize={11} stroke="#64748B" tickFormatter={(v) => `${Math.round(v / 1000)}k`} />
                <Tooltip formatter={(val: any) => [formatCurrency(val, cur), "Collected"]} />
                <Bar dataKey="collected" fill="#0B1628" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Academic Performance by Subject</h2>
            <span className="text-xs text-slate-500">School Avg: {k.avg_exam_score}/100</span>
          </div>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={c.academic_performance} layout="vertical">
                <CartesianGrid strokeDasharray="3 3" stroke="#E2E8F0" />
                <XAxis type="number" domain={[0, 100]} fontSize={11} stroke="#64748B" />
                <YAxis dataKey="subject" type="category" width={115} fontSize={11} stroke="#64748B" />
                <Tooltip />
                <Bar dataKey="average" fill="#2563EB" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-4">
            <h2 className="text-sm font-semibold text-slate-900">Fee Status Breakdown & Class Comparison</h2>
            <span className="text-xs text-slate-500">Student ledgers</span>
          </div>
          <div className="grid sm:grid-cols-2 gap-2 h-64 items-center">
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={c.fee_status_breakdown} dataKey="value" nameKey="name" innerRadius={48} outerRadius={78} paddingAngle={3}>
                  {c.fee_status_breakdown.map((_: any, i: number) => (
                    <Cell key={i} fill={PIE_COLORS[i % PIE_COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
            <div className="space-y-2.5 text-xs">
              {c.fee_status_breakdown.map((item: any, i: number) => (
                <div key={item.name} className="flex items-center justify-between px-2">
                  <span className="flex items-center gap-2 text-slate-600">
                    <span className="h-2.5 w-2.5 rounded-sm" style={{ background: PIE_COLORS[i % PIE_COLORS.length] }} />
                    {item.name}
                  </span>
                  <span className="font-semibold text-slate-900 tabular-nums">{item.value}</span>
                </div>
              ))}
              <div className="border-t border-slate-100 pt-2 mt-2 px-2">
                <p className="text-[11px] font-medium text-slate-500 mb-1">Top class attendance</p>
                {c.class_attendance.slice(0, 3).map((cl: any) => (
                  <div key={cl.class_name} className="flex justify-between text-[11px] text-slate-700 py-0.5">
                    <span>{cl.class_name}</span>
                    <span className="font-medium tabular-nums">{cl.percentage}%</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Lists */}
      <div className="grid lg:grid-cols-3 gap-5">
        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Recent Complaints</h3>
            <Link href="/complaints" className="text-xs text-brand-600 hover:underline">View all</Link>
          </div>
          <div className="space-y-3">
            {data.recent_complaints.length === 0 ? (
              <p className="text-xs text-slate-500">No complaints submitted.</p>
            ) : (
              data.recent_complaints.map((cp: any) => (
                <div key={cp.id} className="border-b border-slate-100 pb-2.5 last:border-0 last:pb-0">
                  <div className="flex items-start justify-between gap-2">
                    <p className="text-xs font-medium text-slate-900 line-clamp-1">{cp.title}</p>
                    <StatusBadge value={cp.status} />
                  </div>
                  <p className="text-[11px] text-slate-500 mt-0.5">
                    {cp.category} · {cp.submitted_by__first_name} {cp.submitted_by__last_name}
                  </p>
                </div>
              ))
            )}
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Upcoming Events</h3>
            <Link href="/trips" className="text-xs text-brand-600 hover:underline">Calendar</Link>
          </div>
          <div className="space-y-3">
            {data.upcoming_events.map((ev: any) => (
              <div key={ev.id} className="flex items-start gap-3 border-b border-slate-100 pb-2.5 last:border-0 last:pb-0">
                <div className="h-8 w-8 rounded-lg bg-brand-50 text-brand-700 flex items-center justify-center shrink-0">
                  <Calendar className="h-4 w-4" />
                </div>
                <div className="min-w-0">
                  <p className="text-xs font-medium text-slate-900 truncate">{ev.title}</p>
                  <p className="text-[11px] text-slate-500">{formatDate(ev.start_date)} · {ev.location}</p>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="card p-5">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-900">Latest Notices</h3>
            <Link href="/notices" className="text-xs text-brand-600 hover:underline">Manage</Link>
          </div>
          <div className="space-y-3">
            {data.recent_notices.map((n: any) => (
              <div key={n.id} className="flex items-start gap-3 border-b border-slate-100 pb-2.5 last:border-0 last:pb-0">
                <div className="h-8 w-8 rounded-lg bg-slate-100 text-navy-900 flex items-center justify-center shrink-0">
                  <Bell className="h-4 w-4" />
                </div>
                <div className="min-w-0 flex-1">
                  <p className="text-xs font-medium text-slate-900 truncate">{n.title}</p>
                  <p className="text-[11px] text-slate-500">{n.audience} · {formatDate(n.created_at)}</p>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

function TeacherDashboard({ data }: { data: any }) {
  const k = data.kpis;
  return (
    <>
      <PageHeader title="Teacher Workspace" subtitle="Your assigned classes, attendance status, homework, and polls."
        actions={<Link href="/attendance" className="btn-navy">Mark Attendance</Link>}
      />
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard label="Assigned Sections" value={k.assigned_sections} icon={<BookOpen className="h-5 w-5" />} tone="navy" />
        <StatCard label="Assigned Students" value={k.assigned_students} icon={<GraduationCap className="h-5 w-5" />} tone="blue" />
        <StatCard label="Latest Attendance" value={`${k.attendance_pct}%`} icon={<CalendarCheck className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Active Homework" value={k.active_homework} icon={<Bell className="h-5 w-5" />} tone="amber" />
      </div>
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">My Assigned Classes</h2>
          <div className="space-y-2">
            {data.sections.map((s: any) => (
              <div key={s.id} className="flex items-center justify-between p-3 rounded-lg bg-slate-50 border border-slate-100">
                <div>
                  <p className="text-sm font-medium text-slate-900">{s.label}</p>
                  <p className="text-xs text-slate-500">{s.students} active students</p>
                </div>
                <Link href="/attendance" className="btn-secondary !py-1.5 !text-xs">Attendance</Link>
              </div>
            ))}
          </div>
        </div>
        <div className="card p-5">
          <h2 className="text-sm font-semibold text-slate-900 mb-3">Recent Notices</h2>
          <div className="space-y-3">
            {data.recent_notices.map((n: any) => (
              <div key={n.id} className="border-b border-slate-100 pb-2 last:border-0">
                <p className="text-xs font-medium text-slate-900">{n.title}</p>
                <p className="text-[11px] text-slate-500">{n.audience} · {formatDate(n.created_at)}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

function ParentDashboard({ data }: { data: any }) {
  return (
    <>
      <PageHeader title="Parent Portal" subtitle="Linked children, attendance, academic progress, fees, and bus tracking."
        actions={<Link href="/transport" className="btn-navy">Track School Bus</Link>}
      />
      <div className="grid md:grid-cols-2 gap-5 mb-6">
        {data.children.map((ch: any) => (
          <div key={ch.id} className="card p-5 space-y-4">
            <div className="flex items-start justify-between">
              <div>
                <h2 className="text-base font-semibold text-slate-900">{ch.full_name}</h2>
                <p className="text-xs text-slate-500">{ch.section} · {ch.student_code}</p>
              </div>
              {ch.bus_number && <StatusBadge value={ch.bus_number} />}
            </div>
            <div className="grid grid-cols-3 gap-3 text-center">
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-[11px] text-slate-500">Attendance</p>
                <p className="text-lg font-semibold text-emerald-700 tabular-nums">{ch.attendance_pct}%</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-[11px] text-slate-500">Avg Marks</p>
                <p className="text-lg font-semibold text-brand-700 tabular-nums">{ch.avg_marks ?? "—"}</p>
              </div>
              <div className="rounded-lg bg-slate-50 p-3">
                <p className="text-[11px] text-slate-500">Pending Fee</p>
                <p className="text-base font-semibold text-amber-700 tabular-nums">{formatCurrency(ch.pending_fees, data.currency)}</p>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link href="/attendance" className="btn-secondary !text-xs !py-1.5">Attendance</Link>
              <Link href="/academics" className="btn-secondary !text-xs !py-1.5">Report Card</Link>
              <Link href="/fees" className="btn-secondary !text-xs !py-1.5">Fee Ledger</Link>
              <Link href="/transport" className="btn-secondary !text-xs !py-1.5">Bus Map</Link>
            </div>
          </div>
        ))}
      </div>
      <div className="card p-5">
        <h3 className="text-sm font-semibold text-slate-900 mb-3">School Notices</h3>
        <div className="space-y-2.5">
          {data.recent_notices.map((n: any) => (
            <div key={n.id} className="flex items-center justify-between border-b border-slate-100 pb-2 last:border-0">
              <span className="text-sm text-slate-800">{n.title}</span>
              <StatusBadge value={n.priority} />
            </div>
          ))}
        </div>
      </div>
    </>
  );
}

function StudentDashboard({ data }: { data: any }) {
  const k = data.kpis || {};
  return (
    <>
      <PageHeader title={`Welcome, ${data.student?.full_name || "Student"}`} subtitle={`${data.student?.section || ""} · Roll #${data.student?.roll_number || "—"}`}
        actions={<Link href="/community" className="btn-navy">Class Community</Link>}
      />
      <div className="grid sm:grid-cols-2 lg:grid-cols-4 gap-4 mb-6">
        <StatCard label="My Attendance" value={`${k.attendance_pct || 0}%`} icon={<CalendarCheck className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Average Score" value={k.avg_marks || 0} icon={<GraduationCap className="h-5 w-5" />} tone="blue" />
        <StatCard label="Homework Items" value={k.homework_count || 0} icon={<BookOpen className="h-5 w-5" />} tone="navy" />
        <StatCard label="Active Polls" value={k.active_polls || 0} icon={<Bell className="h-5 w-5" />} tone="amber" />
      </div>
      <div className="grid lg:grid-cols-2 gap-5">
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Upcoming Homework</h3>
          <div className="space-y-2.5">
            {(data.upcoming_homework || []).map((hw: any) => (
              <div key={hw.id} className="flex items-center justify-between p-3 rounded-lg bg-slate-50">
                <div>
                  <p className="text-xs font-semibold text-slate-900">{hw.title}</p>
                  <p className="text-[11px] text-slate-500">{hw.subject__name} · {hw.kind}</p>
                </div>
                <span className="text-xs text-slate-600">{formatDate(hw.due_date)}</span>
              </div>
            ))}
          </div>
        </div>
        <div className="card p-5">
          <h3 className="text-sm font-semibold text-slate-900 mb-3">Announcements</h3>
          <div className="space-y-2.5">
            {(data.recent_notices || []).map((n: any) => (
              <div key={n.id} className="border-b border-slate-100 pb-2 last:border-0">
                <p className="text-xs font-medium text-slate-900">{n.title}</p>
                <p className="text-[11px] text-slate-500">{formatDate(n.created_at)}</p>
              </div>
            ))}
          </div>
        </div>
      </div>
    </>
  );
}

function DriverDashboard({ data }: { data: any }) {
  const k = data.kpis || {};
  return (
    <>
      <PageHeader title="Driver Duty Console" subtitle="Manage your assigned bus, start/end trips, and share duty-only GPS location."
        actions={<Link href="/transport" className="btn-navy">Open GPS Trip Controls</Link>}
      />
      <div className="grid sm:grid-cols-3 gap-4 mb-6">
        <StatCard label="Assigned Buses" value={k.assigned_buses || 0} icon={<Bus className="h-5 w-5" />} tone="navy" />
        <StatCard label="Active Trips" value={k.active_trips || 0} icon={<AlertTriangle className="h-5 w-5" />} tone="emerald" />
        <StatCard label="Completed Trips" value={k.completed_trips || 0} icon={<CalendarCheck className="h-5 w-5" />} tone="blue" />
      </div>
      <div className="card p-5 space-y-3">
        <h3 className="text-sm font-semibold text-slate-900">Your Assigned Vehicles</h3>
        {(data.buses || []).map((b: any) => (
          <div key={b.id} className="flex items-center justify-between p-4 rounded-lg border border-slate-200">
            <div>
              <p className="font-semibold text-slate-900">{b.bus_number}</p>
              <p className="text-xs text-slate-500">Plate: {b.plate}</p>
            </div>
            <Link href="/transport" className="btn-primary !text-xs">Manage Duty Trip</Link>
          </div>
        ))}
      </div>
    </>
  );
}
