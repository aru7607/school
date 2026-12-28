"use client";

import React, { useEffect, useState } from "react";
import { Download, Printer, Receipt, ShieldAlert, Wallet } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { LoadingBlock, Modal, PageHeader, StatCard, StatusBadge } from "@/components/ui";
import { apiDownload, apiFetch } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { formatCurrency, formatDate } from "@/lib/types";

export default function FeesPage() {
  const { user } = useAuth();
  const isAccountant = user && ["PRINCIPAL", "ACCOUNTANT", "SUPER_ADMIN"].includes(user.role);
  const [fees, setFees] = useState<any[]>([]);
  const [report, setReport] = useState<any>(null);
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [payFee, setPayFee] = useState<any>(null);
  const [payAmount, setPayAmount] = useState("");
  const [payMode, setPayMode] = useState("CARD_SANDBOX");
  const [receipt, setReceipt] = useState<any>(null);
  const [msg, setMsg] = useState<string | null>(null);

  const load = async () => {
    setLoading(true);
    try {
      const qs = statusFilter ? `?status=${statusFilter}&page_size=50` : "?page_size=50";
      const [f, rep] = await Promise.all([
        apiFetch(`/fees/student-fees/${qs}`),
        isAccountant ? apiFetch("/fees/student-fees/report/").catch(() => null) : Promise.resolve(null),
      ]);
      setFees(f.results || []);
      setReport(rep);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    if (user) load();
  }, [user, statusFilter]);

  const submitPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!payFee) return;
    try {
      const res = await apiFetch(`/fees/student-fees/${payFee.id}/record-payment/`, {
        method: "POST",
        body: JSON.stringify({
          amount: payAmount,
          mode: payMode,
          sandbox_checkout: payMode.includes("SANDBOX"),
        }),
      });
      setPayFee(null);
      setMsg(res.sandbox_notice || `Payment recorded. Receipt: ${res.payment.receipt_number}`);
      const rcp = await apiFetch(`/fees/payments/${res.payment.id}/receipt/`);
      setReceipt(rcp);
      load();
    } catch (err: any) {
      setMsg(`Error: ${err.message}`);
    }
  };

  const viewReceipt = async (paymentId: string) => {
    const rcp = await apiFetch(`/fees/payments/${paymentId}/receipt/`);
    setReceipt(rcp);
  };

  return (
    <AppShell>
      <PageHeader
        title="Fees & Payments"
        subtitle="Student fee ledgers, concessions, installments, receipts, and pending balances."
        actions={
          isAccountant && (
            <button onClick={() => apiDownload("/fees/student-fees/export/", "fee_report.xlsx")} className="btn-secondary">
              <Download className="h-4 w-4" /> Export Excel
            </button>
          )
        }
      />

      <div className="mb-5 rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs text-amber-900 flex items-center gap-2.5">
        <ShieldAlert className="h-4 w-4 shrink-0" />
        <span>
          <strong>Sandbox Payment Mode:</strong> No real payment gateway credentials are configured. Online payments simulate checkout cleanly without charging cards or storing card numbers.
        </span>
      </div>

      {report && (
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-4 mb-5">
          <StatCard label="Total Billed" value={formatCurrency(report.total_billed)} icon={<Wallet className="h-5 w-5" />} tone="navy" />
          <StatCard label="Collected" value={formatCurrency(report.total_collected)} sublabel={`${report.collection_rate}% rate`} tone="emerald" />
          <StatCard label="Pending Balance" value={formatCurrency(report.total_pending)} tone="amber" />
          <StatCard label="Discounts Granted" value={formatCurrency(report.total_discount)} tone="blue" />
        </div>
      )}

      {msg && <div className="mb-4 card p-3 text-xs bg-emerald-50 border-emerald-200 text-emerald-800">{msg}</div>}

      <div className="flex items-center gap-2 mb-4">
        <select className="input w-48" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All Fee Statuses</option>
          <option value="PAID">Paid</option>
          <option value="PARTIAL">Partial</option>
          <option value="PENDING">Pending</option>
          <option value="OVERDUE">Overdue</option>
        </select>
      </div>

      {loading ? (
        <LoadingBlock />
      ) : (
        <div className="card overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead>
                <tr>
                  <th className="th">Student</th><th className="th">Fee Item</th><th className="th">Net</th>
                  <th className="th">Paid</th><th className="th">Balance</th><th className="th">Due</th>
                  <th className="th">Status</th><th className="th">Actions</th>
                </tr>
              </thead>
              <tbody>
                {fees.map((f) => (
                  <tr key={f.id} className="hover:bg-slate-50">
                    <td className="td">
                      <p className="font-medium text-slate-900">{f.student_name}</p>
                      <p className="text-[11px] text-slate-500">{f.section_label} · {f.student_code}</p>
                    </td>
                    <td className="td">
                      <p className="text-sm">{f.title}</p>
                      {f.discount_name && <p className="text-[11px] text-emerald-700">Concession: {f.discount_name}</p>}
                    </td>
                    <td className="td tabular-nums">{formatCurrency(f.net_amount)}</td>
                    <td className="td tabular-nums text-emerald-700">{formatCurrency(f.paid_amount)}</td>
                    <td className="td tabular-nums font-semibold">{formatCurrency(f.balance)}</td>
                    <td className="td text-xs">{formatDate(f.due_date)}</td>
                    <td className="td"><StatusBadge value={f.status} /></td>
                    <td className="td">
                      <div className="flex items-center gap-1.5">
                        {parseFloat(f.balance) > 0 && (
                          <button
                            onClick={() => { setPayFee(f); setPayAmount(String(f.balance)); setPayMode(isAccountant ? "CASH" : "CARD_SANDBOX"); }}
                            className="btn-primary !py-1 !px-2.5 !text-xs"
                          >
                            {isAccountant ? "Record" : "Sandbox Pay"}
                          </button>
                        )}
                        {f.payments?.length > 0 && (
                          <button onClick={() => viewReceipt(f.payments[0].id)} className="btn-secondary !py-1 !px-2 !text-xs" title="View Receipt">
                            <Receipt className="h-3.5 w-3.5" />
                          </button>
                        )}
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={!!payFee} title={`Record Payment — ${payFee?.student_name || ""}`} onClose={() => setPayFee(null)}>
        <form onSubmit={submitPayment} className="space-y-4">
          <div className="p-3 rounded-lg bg-slate-50 text-xs flex justify-between">
            <span>Pending Balance</span>
            <strong className="text-slate-900">{formatCurrency(payFee?.balance || 0)}</strong>
          </div>
          <div>
            <label className="label">Amount</label>
            <input className="input" type="number" step="0.01" min="1" max={payFee?.balance} required value={payAmount} onChange={(e) => setPayAmount(e.target.value)} />
          </div>
          <div>
            <label className="label">Payment Mode</label>
            <select className="input" value={payMode} onChange={(e) => setPayMode(e.target.value)}>
              <option value="CARD_SANDBOX">Card (Sandbox — No Real Charge)</option>
              <option value="UPI_SANDBOX">UPI (Sandbox — Simulated)</option>
              {isAccountant && <option value="CASH">Cash (Offline Ledger)</option>}
              {isAccountant && <option value="BANK_TRANSFER">Bank Transfer</option>}
              {isAccountant && <option value="CHEQUE">Cheque</option>}
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" onClick={() => setPayFee(null)} className="btn-secondary">Cancel</button>
            <button type="submit" className="btn-navy">Confirm {payMode.includes("SANDBOX") ? "Sandbox " : ""}Payment</button>
          </div>
        </form>
      </Modal>

      <Modal open={!!receipt} title="Official Fee Receipt" onClose={() => setReceipt(null)}>
        {receipt && (
          <div className="space-y-4 text-sm">
            <div className="border-b border-slate-200 pb-3 flex justify-between">
              <div>
                <h3 className="font-semibold text-navy-900">{receipt.school.name}</h3>
                <p className="text-xs text-slate-500">{receipt.school.address}</p>
              </div>
              <div className="text-right text-xs">
                <p className="font-mono font-semibold">{receipt.receipt_number}</p>
                <p className="text-slate-500">{formatDate(receipt.paid_at)}</p>
              </div>
            </div>
            <div className="grid grid-cols-2 gap-3 text-xs">
              <div><span className="text-slate-500">Student</span><p className="font-semibold">{receipt.student.name}</p></div>
              <div><span className="text-slate-500">Class</span><p className="font-semibold">{receipt.student.section}</p></div>
              <div><span className="text-slate-500">Fee Item</span><p className="font-semibold">{receipt.fee_title}</p></div>
              <div><span className="text-slate-500">Mode</span><p className="font-semibold">{receipt.mode} ({receipt.gateway_mode})</p></div>
            </div>
            <div className="rounded-lg bg-slate-50 p-4 flex items-center justify-between">
              <span className="text-sm font-medium text-slate-700">Amount Paid</span>
              <span className="text-xl font-bold text-emerald-700 tabular-nums">{formatCurrency(receipt.amount_paid, receipt.school.currency)}</span>
            </div>
            <p className="text-xs text-slate-500">Remaining balance: {formatCurrency(receipt.remaining_balance, receipt.school.currency)}</p>
            {receipt.disclaimer && <p className="text-[11px] text-amber-800 bg-amber-50 border border-amber-200 rounded p-2">{receipt.disclaimer}</p>}
            <button onClick={() => window.print()} className="btn-secondary w-full"><Printer className="h-4 w-4" /> Print Receipt</button>
          </div>
        )}
      </Modal>
    </AppShell>
  );
}
