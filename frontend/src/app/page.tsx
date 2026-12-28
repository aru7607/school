"use client";

import { useEffect } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { ArrowRight, Bus, CalendarCheck, ShieldCheck, Sparkles, Wallet } from "lucide-react";
import { useAuth } from "@/lib/auth";

export default function HomePage() {
  const { user, loading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!loading && user) {
      router.replace("/dashboard");
    }
  }, [user, loading, router]);

  return (
    <div className="min-h-screen bg-white text-slate-900 flex flex-col">
      <header className="border-b border-slate-200 bg-white sticky top-0 z-20">
        <div className="max-w-6xl mx-auto px-6 h-16 flex items-center justify-between">
          <div className="flex items-center gap-2.5">
            <div className="h-8 w-8 rounded-lg bg-navy-900 text-white font-bold text-sm flex items-center justify-center">S</div>
            <span className="font-semibold text-base tracking-tight text-navy-900">SchoolOS</span>
          </div>
          <div className="flex items-center gap-3">
            <Link href="/site/greenfield" className="text-sm font-medium text-slate-600 hover:text-navy-900">
              Demo School Website
            </Link>
            <Link href="/login" className="btn-navy">
              Sign in <ArrowRight className="h-4 w-4" />
            </Link>
          </div>
        </div>
      </header>

      <main className="flex-1">
        <section className="max-w-6xl mx-auto px-6 py-16 lg:py-24 grid lg:grid-cols-2 gap-12 items-center">
          <div>
            <p className="text-xs font-semibold uppercase tracking-widest text-brand-600 mb-3">
              Multi-Tenant School Management SaaS
            </p>
            <h1 className="text-4xl lg:text-5xl font-semibold tracking-tight text-navy-900 leading-[1.12]">
              One operating system for every school role.
            </h1>
            <p className="mt-5 text-base text-slate-600 leading-relaxed max-w-lg">
              Connect principals, administrators, accountants, teachers, students, parents, and transport
              drivers on a single tenant-isolated PostgreSQL backend with role-enforced APIs, real-time
              WebSocket updates, and full audit trails.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link href="/login" className="btn-primary !px-5 !py-2.5">
                Launch Demo Workspace <ArrowRight className="h-4 w-4" />
              </Link>
              <Link href="/site/greenfield" className="btn-secondary !px-5 !py-2.5">
                Explore Greenfield Website
              </Link>
            </div>
            <p className="mt-4 text-xs text-slate-500">
              Seeded demo school includes 900 fictional students, 50 teachers, 20 staff, 8 routes, and a second isolated tenant.
            </p>
          </div>

          <div className="rounded-2xl overflow-hidden border border-slate-200 shadow-elevated bg-navy-900">
            <img
              src="/images/campus-hero.jpg"
              alt="Greenfield Public Academy fictional demo campus"
              className="w-full h-[360px] object-cover"
            />
          </div>
        </section>

        <section className="bg-surface border-t border-slate-200 py-16">
          <div className="max-w-6xl mx-auto px-6 grid sm:grid-cols-2 lg:grid-cols-4 gap-5">
            {[
              { icon: ShieldCheck, title: "Strict Tenant Isolation", desc: "Every API query and WebSocket channel enforces school_id and backend RBAC." },
              { icon: CalendarCheck, title: "Attendance & Academics", desc: "Duplicate-proof attendance, offline draft conflict sync, exams, marks, and report cards." },
              { icon: Wallet, title: "Fees & Sandbox Billing", desc: "Installments, concessions, receipts, and clear sandbox-mode payment adapters." },
              { icon: Bus, title: "Live Transport & AI RAG", desc: "Duty-gated GPS bus tracking, 3-stage trip attendance, and grounded school AI." },
            ].map(({ icon: Icon, title, desc }) => (
              <div key={title} className="card p-5">
                <div className="h-9 w-9 rounded-lg bg-brand-50 text-brand-700 flex items-center justify-center mb-3">
                  <Icon className="h-4 w-4" />
                </div>
                <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
                <p className="text-xs text-slate-600 mt-1.5 leading-relaxed">{desc}</p>
              </div>
            ))}
          </div>
        </section>
      </main>

      <footer className="border-t border-slate-200 bg-white py-6">
        <div className="max-w-6xl mx-auto px-6 flex flex-wrap items-center justify-between gap-4 text-xs text-slate-500">
          <span>SchoolOS MVP — Django REST + PostgreSQL 16 + Channels + Next.js</span>
          <span className="flex items-center gap-1.5">
            <Sparkles className="h-3.5 w-3.5 text-brand-600" /> All seeded school data is fictional.
          </span>
        </div>
      </footer>
    </div>
  );
}
