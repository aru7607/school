"use client";

import React from "react";
import { ChevronLeft, ChevronRight, X } from "lucide-react";

export function PageHeader({
  title,
  subtitle,
  actions,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between mb-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {subtitle && <p className="text-sm text-slate-500 mt-0.5">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function StatCard({
  label,
  value,
  sublabel,
  icon,
  tone = "blue",
}: {
  label: string;
  value: string | number;
  sublabel?: string;
  icon?: React.ReactNode;
  tone?: "blue" | "navy" | "emerald" | "amber" | "rose";
}) {
  const tones = {
    blue: "bg-brand-50 text-brand-700",
    navy: "bg-slate-100 text-navy-900",
    emerald: "bg-emerald-50 text-emerald-700",
    amber: "bg-amber-50 text-amber-700",
    rose: "bg-rose-50 text-rose-700",
  };
  return (
    <div className="card p-5 transition hover:shadow-elevated/40">
      <div className="flex items-start justify-between gap-3">
        <div>
          <p className="text-xs font-medium uppercase tracking-wide text-slate-500">{label}</p>
          <p className="mt-2 text-2xl font-semibold text-slate-900 tabular-nums">{value}</p>
          {sublabel && <p className="mt-1 text-xs text-slate-500">{sublabel}</p>}
        </div>
        {icon && (
          <div className={`h-10 w-10 rounded-lg flex items-center justify-center shrink-0 ${tones[tone]}`}>
            {icon}
          </div>
        )}
      </div>
    </div>
  );
}

export function StatusBadge({ value }: { value: string }) {
  const v = (value || "").toUpperCase();
  let cls = "bg-slate-100 text-slate-700";
  if (["ACTIVE", "PAID", "PRESENT", "APPROVED", "COMPLETED", "RESOLVED", "SUCCESS", "HEALTHY", "LIVE"].some((k) => v.includes(k))) {
    cls = "bg-emerald-50 text-emerald-700 border border-emerald-200/70";
  } else if (["PARTIAL", "LATE", "PENDING", "UNDER_REVIEW", "ASSIGNED", "DELAYED", "SANDBOX", "MOCK"].some((k) => v.includes(k))) {
    cls = "bg-amber-50 text-amber-700 border border-amber-200/70";
  } else if (["ABSENT", "OVERDUE", "EMERGENCY", "REJECTED", "FAILED", "SUSPENDED", "URGENT", "HIGH"].some((k) => v.includes(k))) {
    cls = "bg-rose-50 text-rose-700 border border-rose-200/70";
  } else if (["SCHOOL", "IN_PROGRESS", "NORMAL", "CLASS", "DEVICE_GPS"].some((k) => v.includes(k))) {
    cls = "bg-brand-50 text-brand-700 border border-brand-200/70";
  }
  return <span className={`badge whitespace-nowrap shrink-0 ${cls}`}>{value.replace(/_/g, " ")}</span>;
}

export function LoadingBlock({ label = "Loading records..." }: { label?: string }) {
  return (
    <div className="card p-10 flex flex-col items-center justify-center gap-3 text-slate-500">
      <div className="h-6 w-6 rounded-full border-2 border-brand-600 border-t-transparent animate-spin" />
      <p className="text-sm">{label}</p>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="card p-10 text-center">
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      <p className="text-sm text-slate-500 mt-1 max-w-md mx-auto">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Modal({
  open,
  title,
  onClose,
  children,
  maxWidth = "max-w-xl",
}: {
  open: boolean;
  title: string;
  onClose: () => void;
  children: React.ReactNode;
  maxWidth?: string;
}) {
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-navy-950/50 backdrop-blur-[2px] p-4">
      <div className={`card w-full ${maxWidth} max-h-[90vh] flex flex-col shadow-elevated`}>
        <div className="flex items-center justify-between px-5 py-4 border-b border-slate-100">
          <h2 className="text-base font-semibold text-slate-900">{title}</h2>
          <button onClick={onClose} className="p-1.5 rounded-lg text-slate-400 hover:text-slate-700 hover:bg-slate-100">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-5 overflow-y-auto">{children}</div>
      </div>
    </div>
  );
}

export function PaginationBar({
  count,
  page,
  pageSize = 25,
  onPageChange,
}: {
  count: number;
  page: number;
  pageSize?: number;
  onPageChange: (p: number) => void;
}) {
  const totalPages = Math.max(1, Math.ceil(count / pageSize));
  if (count <= pageSize) return null;
  return (
    <div className="flex items-center justify-between px-4 py-3 border-t border-slate-100 text-xs text-slate-600">
      <span>
        Showing {(page - 1) * pageSize + 1}–{Math.min(page * pageSize, count)} of {count.toLocaleString()}
      </span>
      <div className="flex items-center gap-1.5">
        <button
          className="btn-secondary !px-2 !py-1"
          disabled={page <= 1}
          onClick={() => onPageChange(page - 1)}
        >
          <ChevronLeft className="h-3.5 w-3.5" />
        </button>
        <span className="px-2 font-medium">
          Page {page} / {totalPages}
        </span>
        <button
          className="btn-secondary !px-2 !py-1"
          disabled={page >= totalPages}
          onClick={() => onPageChange(page + 1)}
        >
          <ChevronRight className="h-3.5 w-3.5" />
        </button>
      </div>
    </div>
  );
}
