 "use client";
import { useQuery } from "@tanstack/react-query";
import { RefreshCw } from "lucide-react";
import { AppShell } from "@/components/app-shell";
import { api } from "@/lib/api";
import { formatDate, formatMoney } from "@/lib/utils";
import { Badge, Button, Card } from "@/components/ui";

const tones: Record<string, "green" | "yellow" | "red" | "slate"> = {
  approved: "green", needs_review: "yellow", rejected: "red", failed: "red", cancelled: "slate",
};
export default function AdminOrdersPage() {
  const query = useQuery({ queryKey: ["admin-dashboard"], queryFn: api.adminOrders, retry: false });
  const data = query.data;
  return <AppShell>
    <div className="mb-8 flex justify-between gap-4">
      <div><p className="text-sm font-medium text-blue-600">ADMINISTRATION</p>
        <h1 className="mt-1 text-3xl font-bold text-slate-900">Admin dashboard</h1>
        <p className="mt-2 text-sm text-slate-500">Organization-wide orders and operator activity.</p></div>
      <Button variant="outline" onClick={() => query.refetch()}><RefreshCw size={16}/> Refresh</Button>
    </div>
    {query.isLoading && <p>Loading dashboard...</p>}
    {query.isError && <Card className="p-5 text-red-600">{(query.error as Error).message}</Card>}
    {data && <>
      <div className="mb-6 grid gap-4 sm:grid-cols-2 xl:grid-cols-5">
        {[
          ["All orders", data.totals.total], ["Needs review", data.totals.pending],
          ["Approved", data.totals.approved], ["Rejected", data.totals.rejected], ["Failed", data.totals.failed],
        ].map(([label, count]) => <Card key={String(label)} className="p-5">
          <p className="text-sm text-slate-500">{label}</p><p className="mt-2 text-3xl font-bold">{count}</p>
        </Card>)}
      </div>
      <Card className="mb-6 overflow-hidden"><div className="border-b p-5">
        <h2 className="font-semibold">Operator activity</h2><p className="text-xs text-slate-500">Order-based totals; cancelled orders count only toward total.</p></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[750px] text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase"><tr>{["Operator","Email","Role","Total","Pending","Approved","Rejected","Failed","Last activity"].map(x=><th className="px-4 py-3" key={x}>{x}</th>)}</tr></thead>
          <tbody className="divide-y">{data.operators.map(op=><tr key={op.id}>
            <td className="px-4 py-3">{op.full_name}</td><td className="px-4 py-3">{op.email}</td><td className="px-4 py-3">{op.role}</td>
            <td className="px-4 py-3">{op.total}</td><td className="px-4 py-3">{op.pending}</td><td className="px-4 py-3">{op.approved}</td>
            <td className="px-4 py-3">{op.rejected}</td><td className="px-4 py-3">{op.failed}</td>
            <td className="px-4 py-3">{op.last_activity ? formatDate(op.last_activity) : "â€”"}</td>
          </tr>)}</tbody></table></div>
      </Card>
      <Card className="overflow-hidden"><div className="border-b p-5"><h2 className="font-semibold">All purchase orders</h2></div>
        <div className="overflow-x-auto"><table className="w-full min-w-[950px] text-left text-sm">
          <thead className="bg-slate-50 text-xs uppercase"><tr>{["PO number","Customer","Amount","Operator","Received","Status","ERPNext Sales Order"].map(x=><th className="px-4 py-3" key={x}>{x}</th>)}</tr></thead>
          <tbody className="divide-y">{data.orders.map(o=><tr key={o.id}>
            <td className="px-4 py-3 font-medium">{o.customer_po_number || `Order #${o.id}`}</td><td className="px-4 py-3">{o.customer_name || "Awaiting extraction"}</td>
            <td className="px-4 py-3">{o.total_amount != null ? formatMoney(o.total_amount,o.currency) : "â€”"}</td>
            <td className="px-4 py-3">{o.operator?.full_name || "Unknown"}<p className="text-xs text-slate-500">{o.operator?.email}</p></td>
            <td className="px-4 py-3">{o.created_at ? formatDate(o.created_at) : "â€”"}</td>
            <td className="px-4 py-3"><Badge tone={tones[o.derived_status] || "slate"}>{o.derived_status.replace("_"," ")}</Badge></td>
            <td className="px-4 py-3">{o.erpnext_sales_order_id || "â€”"}</td>
          </tr>)}</tbody></table></div>
        <p className="border-t px-4 py-3 text-xs text-slate-500">{data.orders.length} purchase orders</p>
      </Card>
    </>}
  </AppShell>;
}
