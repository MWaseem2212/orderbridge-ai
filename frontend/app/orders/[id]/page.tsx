"use client";

import { Suspense, useEffect, useMemo, useState } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, CheckCircle2, CircleAlert, ExternalLink, RefreshCw, Save, ShieldCheck, WandSparkles, XCircle
} from "lucide-react";

import { api, getToken, type Document } from "@/lib/api";
import { formatDate, formatMoney, statusLabel, statusTone } from "@/lib/utils";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card } from "@/components/ui";

type ReviewLine = {
  source_product_name?: string;
  product_name?: string;
  quantity?: string | number;
  unit_price?: string | number;
  line_total?: string | number;
  status?: string;
  confidence?: number;
  reasoning?: string;
  matched_item?: { name?: string; item_name?: string; [key: string]: unknown } | null;
  candidates?: Array<{ name?: string; item_name?: string; [key: string]: unknown }>;
  selling_prices?: Array<{ price_list_rate?: number | string; price_list?: string }>;
  warehouse_stock?: Array<{ actual_qty?: number | string; warehouse?: string }>;
};

function ReviewContent() {
  const { id } = useParams<{ id: string }>();
  const router = useRouter();
  const authenticated = typeof window !== "undefined" && Boolean(getToken());
  const client = useQueryClient();
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [edits, setEdits] = useState<Record<number, {
    item_code: string; quantity: string; unit_price: string;
  }>>({});

  useEffect(() => {
    if (!getToken()) {
      router.replace("/");
    }
  }, [router]);

  const order = useQuery({
    queryKey: ["order", id],
    queryFn: () => api.order(id),
    enabled: authenticated && !!id,
  });

  const docs = useQuery({
    queryKey: ["documents", id],
    queryFn: () => api.documents(id),
    enabled: authenticated && !!id,
  });

  const document = useMemo(
    () => [...(docs.data ?? [])].sort((a, b) => b.id - a.id)[0] as Document | undefined,
    [docs.data]
  );

  const matching = (document?.matching_results ?? {}) as {
    customer?: { status?: string; matched_customer?: { name?: string } };
    line_items?: ReviewLine[];
  };

  const lines = matching.line_items ?? [];

  function refresh() {
    client.invalidateQueries({ queryKey: ["order", id] });
    client.invalidateQueries({ queryKey: ["documents", id] });
    client.invalidateQueries({ queryKey: ["orders"] });
  }

  function setLine(index: number, field: "item_code" | "quantity" | "unit_price", value: string) {
    const line = lines[index];
    const existing = edits[index] ?? {
      item_code: line.matched_item?.name ?? "",
      quantity: String(line.quantity ?? ""),
      unit_price: String(line.unit_price ?? ""),
    };
    setEdits(current => ({
      ...current,
      [index]: { ...existing, [field]: value },
    }));
  }

  const save = useMutation({
    mutationFn: () => {
      if (!document) throw new Error("Purchase order document not found.");
      const lineItems = lines.map((line, index) => {
        const value = edits[index] ?? {
          item_code: line.matched_item?.name ?? "",
          quantity: String(line.quantity ?? ""),
          unit_price: String(line.unit_price ?? ""),
        };
        if (!value.item_code || Number(value.quantity) <= 0 || Number(value.unit_price) <= 0) {
          throw new Error(`Line ${index + 1}: valid item, quantity and rate required.`);
        }
        return {
          line_index: index,
          item_code: value.item_code,
          quantity: Number(value.quantity),
          unit_price: Number(value.unit_price),
        };
      });
      return api.saveReview(id, document.id, lineItems);
    },
    onSuccess: () => {
      setEdits({});
      setError("");
      setSuccess("Review edits saved. Previous validation has been reset; run validation again.");
      refresh();
    },
    onError: (e: Error) => { setError(e.message); setSuccess(""); },
  });

  const validate = useMutation({
    mutationFn: () => {
      if (!document) throw new Error("Document not found.");
      return api.validate(id, document.id);
    },
    onSuccess: () => { setError(""); setSuccess("Validation completed."); refresh(); },
    onError: (e: Error) => { setError(e.message); setSuccess(""); },
  });

  const match = useMutation({
    mutationFn: () => {
      if (!document) throw new Error("Document not found.");
      return api.match(id, document.id);
    },
    onSuccess: () => { setError(""); setSuccess("Product matching completed."); refresh(); },
    onError: (e: Error) => { setError(e.message); setSuccess(""); },
  });

  const salesOrder = useMutation({
    mutationFn: () => {
      if (!document) throw new Error("Document not found.");
      if (!window.confirm("Approve this purchase order and create its ERPNext Sales Order?")) {
        throw new Error("Approval cancelled.");
      }
      return api.createSalesOrder(id, document.id);
    },
    onSuccess: result => {
      setError("");
      setSuccess(`Sales Order status: ${result.sales_order_creation_status}${result.erpnext_sales_order_id ? ` — ${result.erpnext_sales_order_id}` : ""}`);
      refresh();
    },
    onError: (e: Error) => { setError(e.message); setSuccess(""); },
  });

  const reject = useMutation({
    mutationFn: () => {
      if (!window.confirm("Reject this purchase order? This action cannot be undone.")) {
        throw new Error("Rejection cancelled.");
      }
      return api.updateOrderStatus(id, "rejected");
    },
    onSuccess: () => {
      setError("");
      setSuccess("Purchase order rejected.");
      refresh();
    },
    onError: (e: Error) => { setError(e.message); setSuccess(""); },
  });

  const busy = save.isPending || validate.isPending || match.isPending ||
    salesOrder.isPending || reject.isPending;

  const orderStatus = order.data?.status ?? "draft";
  const isDraft = orderStatus === "draft";
  const isMatched = document?.matching_status === "completed";
  const isValidated = document?.validation_status === "passed";
  const unmatched = lines.some(line => line.status !== "matched" || !line.matched_item?.name);
  const canApprove = isDraft && !!document && isMatched && isValidated && !unmatched && !busy;

  async function openPdf() {
    if (!document) return;
    try {
      const blob = await api.documentFile(id, document.id);
      const url = URL.createObjectURL(blob);
      const tab = window.open(url, "_blank", "noopener,noreferrer");
      if (!tab) {
        const link = window.document.createElement("a");
        link.href = url;
        link.download = document.original_filename;
        link.click();
      }
      window.setTimeout(() => URL.revokeObjectURL(url), 60000);
    } catch (e) {
      setError((e as Error).message);
    }
  }

  return (
    <AppShell>
      <div className="mb-5">
        <Button variant="ghost" size="sm" onClick={() => router.push("/orders")}>
          <ArrowLeft size={16} /> Back to orders
        </Button>
      </div>

      {order.isLoading && <p className="p-8 text-center text-sm text-slate-500">Loading order…</p>}
      {order.isError && <Card className="p-5 text-sm text-red-700">{(order.error as Error).message}</Card>}

      {order.data && (
        <>
          <header className="mb-6 flex flex-wrap items-end justify-between gap-4">
            <div>
              <p className="text-sm font-semibold text-blue-600">PURCHASE ORDER REVIEW</p>
              <h1 className="mt-1 text-3xl font-bold text-slate-900">
                {order.data.customer_po_number || `Order #${order.data.id}`}
              </h1>
              <p className="mt-2 text-sm text-slate-500">
                {order.data.customer_name} · Received {formatDate(order.data.created_at)}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Badge tone={statusTone(orderStatus)}>{statusLabel(orderStatus)}</Badge>
              <Button variant="outline" onClick={refresh}><RefreshCw size={15} /> Refresh</Button>
            </div>
          </header>

          {error && <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><CircleAlert className="mr-2 inline" size={16}/>{error}</div>}
          {success && <div role="status" className="mb-4 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800"><CheckCircle2 className="mr-2 inline" size={16}/>{success}</div>}

          <div className="mb-6 grid gap-4 sm:grid-cols-3">
            <Card className="p-4"><p className="text-xs uppercase text-slate-400">Customer</p><p className="mt-2 font-semibold">{order.data.customer_name}</p></Card>
            <Card className="p-4"><p className="text-xs uppercase text-slate-400">PO number</p><p className="mt-2 font-semibold">{order.data.customer_po_number || "—"}</p></Card>
            <Card className="p-4"><p className="text-xs uppercase text-slate-400">PO total</p><p className="mt-2 font-semibold">{formatMoney(order.data.total_amount, order.data.currency)}</p></Card>
          </div>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
            <main className="space-y-6">
              <Card className="p-5">
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-slate-900">Purchase order PDF</h2>
                    <p className="mt-1 text-sm text-slate-500">{document?.original_filename ?? "No PDF uploaded"}</p>
                  </div>
                  <Button variant="outline" disabled={!document} onClick={openPdf}>
                    <ExternalLink size={15}/> View PDF
                  </Button>
                </div>
                {!document && <p className="mt-4 text-sm text-slate-500">Upload a PDF from the Orders page to begin.</p>}
              </Card>

              <Card className="p-5">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-slate-900">Line-item review</h2>
                    <p className="mt-1 text-sm text-slate-500">Verify ERPNext item, quantity and rate before approval.</p>
                  </div>
                  <Badge tone={unmatched ? "yellow" : "green"}>{unmatched ? "Review required" : "All matched"}</Badge>
                </div>

                {!lines.length && <p className="rounded-lg bg-slate-50 p-4 text-sm text-slate-500">Run product matching to display extracted line items.</p>}

                {lines.length > 0 && (
                  <div className="overflow-x-auto">
                    <table className="w-full min-w-[850px] text-left text-sm">
                      <thead className="bg-slate-50 text-xs text-slate-500">
                        <tr>
                          <th className="p-3">PDF mein likha</th>
                          <th className="p-3">Matched item</th>
                          <th className="p-3">Qty</th>
                          <th className="p-3">Rate PDF</th>
                          <th className="p-3">Rate ERP</th>
                          <th className="p-3">Stock</th>
                          <th className="p-3">Warning</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {lines.map((line, index) => {
                          const value = edits[index] ?? {
                            item_code: line.matched_item?.name ?? "",
                            quantity: String(line.quantity ?? ""),
                            unit_price: String(line.unit_price ?? ""),
                          };
                          const candidates = line.candidates ?? [];
                          const erpRate = line.selling_prices?.[0]?.price_list_rate;
                          const stock = line.warehouse_stock?.[0]?.actual_qty;
                          const warning = line.status !== "matched"
                            ? "Match nahi mila"
                            : Number(stock ?? 0) < Number(value.quantity)
                              ? `Stock ${Number(value.quantity) - Number(stock ?? 0)} kam`
                              : Number(stock ?? 0) === 0
                                ? "Stock zero"
                                : "OK";

                          return (
                            <tr key={index} className="align-top">
                              <td className="p-3 font-medium text-slate-700">{line.source_product_name ?? line.product_name ?? "—"}</td>
                              <td className="p-3">
                                <select
                                  aria-label={`Matched item line ${index + 1}`}
                                  className="min-w-48 rounded-lg border border-slate-200 bg-white p-2 text-sm"
                                  value={value.item_code}
                                  disabled={!isDraft || !candidates.length}
                                  onChange={e => setLine(index, "item_code", e.target.value)}
                                >
                                  {!value.item_code && <option value="">Select item</option>}
                                  {candidates.map((candidate, candidateIndex) => (
                                    <option key={`${candidate.name}-${candidateIndex}`} value={candidate.name ?? ""}>
                                      {candidate.item_name ?? candidate.name}
                                    </option>
                                  ))}
                                  {value.item_code && !candidates.some(candidate => candidate.name === value.item_code) && (
                                    <option value={value.item_code}>{value.item_code}</option>
                                  )}
                                </select>
                              </td>
                              <td className="p-3"><input aria-label={`Quantity line ${index + 1}`} className="w-20 rounded border p-2" type="number" min="0.001" step="0.001" value={value.quantity} disabled={!isDraft} onChange={e => setLine(index, "quantity", e.target.value)}/></td>
                              <td className="p-3"><input aria-label={`Rate line ${index + 1}`} className="w-24 rounded border p-2" type="number" min="0.01" step="0.01" value={value.unit_price} disabled={!isDraft} onChange={e => setLine(index, "unit_price", e.target.value)}/></td>
                              <td className="p-3">{erpRate ?? "—"}</td>
                              <td className="p-3">{stock ?? "—"}</td>
                              <td className="p-3"><Badge tone={warning === "OK" ? "green" : "yellow"}>{warning}</Badge></td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                )}

                <p className="mt-4 rounded-lg bg-amber-50 p-3 text-xs text-amber-900">
                  Har line edit ki ja sakti hai. Agar item match nahi mila to pehle valid candidate select karein. Approval validation pass hone ke baghair available nahi hogi.
                </p>

                <div className="mt-4 flex flex-wrap justify-end gap-2">
                  <Button variant="outline" disabled={!isDraft || !lines.length || busy} onClick={() => save.mutate()}>
                    <Save size={15}/> {save.isPending ? "Saving…" : "Save edits"}
                  </Button>
                </div>
              </Card>

              <Card className="p-5">
                <h2 className="mb-3 font-semibold">Processing workflow</h2>
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" disabled={!document || busy || document.extraction_status !== "extracted"} onClick={() => match.mutate()}>
                    <WandSparkles size={15}/> {match.isPending ? "Matching…" : "Run matching"}
                  </Button>
                  <Button variant="outline" disabled={!document || busy || !["completed", "review_required"].includes(document.matching_status)} onClick={() => validate.mutate()}>
                    <ShieldCheck size={15}/> {validate.isPending ? "Validating…" : "Run validation"}
                  </Button>
                </div>
                {document?.extraction_error && <p className="mt-3 text-sm text-red-600">{document.extraction_error}</p>}
              </Card>
            </main>

            <aside className="space-y-4">
              <Card className="p-5">
                <h2 className="mb-4 font-semibold">Review status</h2>
                <div className="space-y-3 text-sm">
                  <Status label="Extraction" value={document?.extraction_status}/>
                  <Status label="Matching" value={document?.matching_status}/>
                  <Status label="Validation" value={document?.validation_status}/>
                  <Status label="ERPNext Sales Order" value={order.data.sales_order_creation_status}/>
                </div>
                {document?.validation_results && (
                  <pre className="mt-4 max-h-64 overflow-auto rounded-lg bg-slate-50 p-3 text-xs">{JSON.stringify(document.validation_results, null, 2)}</pre>
                )}
              </Card>

              <Card className="p-5">
                <h2 className="font-semibold">Decision</h2>
                <p className="mt-2 text-xs leading-5 text-slate-500">Approval creates the Sales Order in ERPNext only after successful validation.</p>
                <Button className="mt-4 w-full" disabled={!canApprove} onClick={() => salesOrder.mutate()}>
                  <CheckCircle2 size={16}/> {salesOrder.isPending ? "Approving…" : "Approve"}
                </Button>
                {!isValidated && <p className="mt-2 text-xs text-amber-700">Validation must pass before approval.</p>}
                <Button className="mt-3 w-full" variant="danger" disabled={!isDraft || busy || !!order.data.erpnext_sales_order_id || ["creating", "unknown", "created"].includes(order.data.sales_order_creation_status ?? "")} onClick={() => reject.mutate()}>
                  <XCircle size={16}/> {reject.isPending ? "Rejecting…" : "Reject"}
                </Button>
              </Card>
            </aside>
          </div>
        </>
      )}
    </AppShell>
  );
}

function Status({ label, value }: { label: string; value?: string | null }) {
  return <div className="flex items-center justify-between gap-2"><span className="text-slate-600">{label}</span><Badge tone={statusTone(value ?? undefined)}>{statusLabel(value ?? undefined)}</Badge></div>;
}

export default function OrderReviewPage() {
  return <Suspense fallback={<p className="p-8 text-sm text-slate-500">Loading review…</p>}><ReviewContent/></Suspense>;
}






