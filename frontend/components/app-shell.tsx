"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { Boxes, ClipboardList, LayoutDashboard, LogOut, PanelLeft, Users } from "lucide-react";
import { api, clearToken } from "@/lib/api";
import { Button } from "@/components/ui";

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const user = useQuery({
    queryKey: ["current-user"],
    queryFn: api.me,
    retry: false,
  });

  function logout() {
    clearToken();
    router.replace("/");
  }

  const linkClass = (active: boolean) =>
    `flex items-center gap-3 rounded-lg px-3 py-2.5 text-sm font-medium ${
      active
        ? "bg-blue-50 text-blue-700"
        : "text-slate-600 hover:bg-slate-50"
    }`;

  return (
    <div className="min-h-screen bg-slate-50 lg:flex">
      <aside className="hidden w-64 shrink-0 border-r border-slate-200 bg-white lg:flex lg:flex-col">
        <div className="flex h-16 items-center gap-3 border-b border-slate-100 px-6">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-blue-600 text-white">
            <Boxes size={20} />
          </div>
          <div>
            <p className="font-bold tracking-tight text-slate-900">OrderBridge</p>
            <p className="text-[11px] text-slate-400">AI ORDER MANAGEMENT</p>
          </div>
        </div>
        <div className="space-y-1 px-4 py-6">
          <p className="mb-3 px-3 text-[11px] font-semibold uppercase tracking-wider text-slate-400">
            Workspace
          </p>
          <Link href="/orders" className={linkClass(pathname.startsWith("/orders"))}>
            <ClipboardList size={18} /> Orders
          </Link>
          {user.data?.role === "admin" && (
            <>
              <Link href="/admin/orders" className={linkClass(pathname === "/admin/orders")}>
                <LayoutDashboard size={18} /> Admin dashboard
              </Link>
              <Link href="/admin/users" className={linkClass(pathname.startsWith("/admin/users"))}>
                <Users size={18} /> User management
              </Link>
            </>
          )}
        </div>
        <div className="mt-auto border-t border-slate-100 p-4">
          <div className="mb-3 px-3">
            <p className="text-sm font-medium text-slate-800">
              {user.data?.full_name ?? "OrderBridge user"}
            </p>
            <p className="text-xs capitalize text-slate-500">
              {user.data?.role ?? "Account"}
            </p>
          </div>
          <Button variant="ghost" className="w-full justify-start" onClick={logout}>
            <LogOut size={16} /> Sign out
          </Button>
        </div>
      </aside>
      <div className="min-w-0 flex-1">
        <header className="flex h-16 items-center justify-between border-b border-slate-200 bg-white px-5 lg:px-8">
          <div className="flex items-center gap-2 text-sm text-slate-500">
            <PanelLeft size={17} />
            <span>Workspace</span>
            <span>/</span>
            <span className="font-medium text-slate-900">
              {pathname === "/admin/orders" ? "Admin dashboard" : pathname.startsWith("/admin/users") ? "User management" : "Orders"}
            </span>
          </div>
          <span className="text-xs text-slate-400 lg:hidden">
            OrderBridge AI
          </span>
        </header>

        <nav
          aria-label="Mobile workspace navigation"
          className="flex items-center gap-2 overflow-x-auto border-b border-slate-200 bg-white px-4 py-2 lg:hidden"
        >
          <Link
            href="/orders"
            className={linkClass(pathname.startsWith("/orders"))}
          >
            <ClipboardList size={17} /> Orders
          </Link>

          {user.data?.role === "admin" && (
            <>
              <Link href="/admin/orders" className={linkClass(pathname === "/admin/orders")}>
                <LayoutDashboard size={17} /> Admin dashboard
              </Link>
              <Link href="/admin/users" className={linkClass(pathname.startsWith("/admin/users"))}>
                <Users size={17} /> User management
              </Link>
            </>
          )}

          <button
            type="button"
            onClick={logout}
            className="ml-auto inline-flex shrink-0 items-center gap-2 rounded-lg px-3 py-2.5 text-sm font-medium text-slate-600 hover:bg-slate-50"
          >
            <LogOut size={16} /> Sign out
          </button>
        </nav>

        <main className="mx-auto w-full max-w-[1500px] p-5 lg:p-8">
          {children}
        </main>
      </div>
    </div>
  );
}
