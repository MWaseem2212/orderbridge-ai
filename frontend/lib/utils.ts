import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]) {
  return twMerge(clsx(inputs));
}

export function formatDate(value?: string | null) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString();
}

export function formatMoney(value?: number | string | null, currency = "USD") {
  if (value === null || value === undefined || value === "") return "—";
  const amount = Number(value);
  if (!Number.isFinite(amount)) return String(value);
  return new Intl.NumberFormat(undefined, { style: "currency", currency }).format(amount);
}

export function statusTone(status?: string): "slate" | "green" | "yellow" | "red" | "blue" {
  const value = (status || "").toLowerCase();
  if (["passed", "completed", "created", "approved", "extracted"].includes(value)) return "green";
  if (["review_required", "needs_review", "pending", "uploaded", "not_started"].includes(value)) return "yellow";
  if (["failed", "rejected", "unknown"].includes(value)) return "red";
  return "slate";
}

export function statusLabel(status?: string) {
  if (!status) return "Not started";
  return status.replaceAll("_", " ").replace(/\b\w/g, (c) => c.toUpperCase());
}