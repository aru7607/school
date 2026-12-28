export type Role =
  | "SUPER_ADMIN"
  | "PRINCIPAL"
  | "ADMIN"
  | "ACCOUNTANT"
  | "TEACHER"
  | "PARENT"
  | "STUDENT"
  | "DRIVER";

export interface User {
  id: string;
  email: string;
  first_name: string;
  last_name: string;
  full_name: string;
  phone: string;
  role: Role;
  school: string | null;
  school_name: string | null;
  school_slug: string | null;
  is_demo_school?: boolean;
  bio?: string;
  notification_prefs?: Record<string, boolean>;
  teacher_profile_id?: string | null;
  parent_profile_id?: string | null;
  student_id?: string | null;
  driver_profile_id?: string | null;
}

export interface Paginated<T> {
  count: number;
  next: string | null;
  previous: string | null;
  results: T[];
}

export const ROLE_LABELS: Record<Role, string> = {
  SUPER_ADMIN: "Super Admin",
  PRINCIPAL: "School Principal",
  ADMIN: "Administrator",
  ACCOUNTANT: "Accountant",
  TEACHER: "Teacher",
  PARENT: "Parent",
  STUDENT: "Student",
  DRIVER: "Transport Driver",
};

export function formatCurrency(amount: number | string, currency = "INR"): string {
  const num = typeof amount === "string" ? parseFloat(amount) || 0 : amount || 0;
  try {
    return new Intl.NumberFormat(currency === "INR" ? "en-IN" : "en-US", {
      style: "currency",
      currency,
      maximumFractionDigits: 0,
    }).format(num);
  } catch {
    return `${currency} ${num.toLocaleString()}`;
  }
}

export function formatDate(iso?: string | null): string {
  if (!iso) return "—";
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return iso;
  return d.toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}
