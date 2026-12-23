"use client";

import { Suspense, useEffect, useMemo, useState, useSyncExternalStore } from "react";
import { useParams, useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowLeft, CheckCircle2, CircleAlert, ExternalLink, RefreshCw, Save, ShieldCheck, WandSparkles, XCircle
} from "lucide-react";

import { api, getToken, type Document } from "@/lib/api";
import { formatDate, formatMoney, statusLabel, statusTone } from "@/lib/utils";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, Dialog, Field, inputClass } from "@/components/ui";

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
  const mounted = useSyncExternalStore(() => () => {}, () => true, () => false);
  const client = useQueryClient();
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [customerDialogOpen, setCustomerDialogOpen] = useState(false);
  const [customerName, setCustomerName] = useState("");
  const [customerPhone, setCustomerPhone] = useState("");
  const [customerAddress, setCustomerAddress] = useState("");
  const [paymentTerms, setPaymentTerms] = useState("");
  const [deliveryDate, setDeliveryDate] = useState<string | null>(null);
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
    enabled: mounted && authenticated && !!id,
  });

  const deliveryDateValue = deliveryDate || order.data?.delivery_date || "";

  const docs = useQuery({
    queryKey: ["documents", id],
    queryFn: () => api.documents(id),
    enabled: mounted && authenticated && !!id,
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

  const extractionRetry = useMutation({
    mutationFn: () => {
      if (!document) throw new Error("Purchase order document not found.");
      return api.extract(id, document.id);
    },
    onSuccess: result => {
      const extractedDate = result?.extracted_data?.delivery_date;
      if (typeof extractedDate === "string") {
        setDeliveryDate(extractedDate);
      }
      setError("");
      setSuccess("Extraction completed. Review the extracted purchase order data.");
      setEdits({});
      refresh();
    },
    onError: (e: Error) => {
      setError(e.message);
      setSuccess("");
      refresh();
    },
  });

  function findExtractedValue(keys: string[]): string {
    const root = document?.extracted_data;
    if (!root || typeof root !== "object") return "";

    const wanted = new Set(keys.map(key => key.toLowerCase()));
    const queue: unknown[] = [root];
    let visited = 0;

    while (queue.length > 0 && visited < 300) {
      const current = queue.shift();
      visited += 1;

      if (!current || typeof current !== "object") continue;

      if (Array.isArray(current)) {
        queue.push(...current);
        continue;
      }

      for (const [key, value] of Object.entries(current as Record<string, unknown>)) {
        if (
          wanted.has(key.toLowerCase()) &&
          (typeof value === "string" || typeof value === "number")
        ) {
          const result = String(value).trim();
          if (result) return result;
        }

        if (value && typeof value === "object") {
          queue.push(value);
        }
      }
    }

    return "";
  }

  function openCustomerDialog() {
    setCustomerName(
      findExtractedValue(["customer_name", "customer", "party_name"]) ||
      order.data?.customer_name ||
      ""
    );
    setCustomerPhone(
      findExtractedValue(["phone", "phone_number", "mobile", "contact_number"])
    );
    setCustomerAddress(
      findExtractedValue(["address", "customer_address", "billing_address"])
    );
    setPaymentTerms(
      findExtractedValue(["payment_terms", "terms", "payment_term"])
    );
    setError("");
    setCustomerDialogOpen(true);
  }

  const createCustomer = useMutation({
    mutationFn: () => {
      if (!customerName.trim()) {
        throw new Error("Customer name is required.");
      }

      if (!window.confirm(
        "Confirm that this customer does not already exist in ERPNext. Create this customer?"
      )) {
        throw new Error("Customer creation cancelled.");
      }

      return api.createERPNextCustomer(id, {
        customer_name: customerName.trim(),
        phone: customerPhone.trim() || undefined,
        address: customerAddress.trim() || undefined,
        payment_terms: paymentTerms.trim() || undefined,
      });
    },
    onSuccess: result => {
      setCustomerDialogOpen(false);
      setError("");
      setSuccess(
        `ERPNext customer created: ${result.erpnext_customer_id}` +
        (result.address_created ? " (address saved)" : "")
      );
      refresh();
    },
    onError: (e: Error) => {
      setError(e.message);
      setSuccess("");
    },
  });

  const deliveryDateSave = useMutation({
    mutationFn: () => {
      if (!deliveryDateValue) {
        throw new Error("Enter a delivery date before saving.");
      }
      return api.updateOrderDeliveryDate(id, deliveryDateValue);
    },
    onSuccess: updated => {
      setDeliveryDate(updated.delivery_date ?? "");
      setError("");
      setSuccess("Delivery date saved.");
      refresh();
    },
    onError: (e: Error) => {
      setError(e.message);
      setSuccess("");
    },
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
      setSuccess(`Sales Order status: ${result.sales_order_creation_status}${result.erpnext_sales_order_id ? ` Ã¢â‚¬â€ ${result.erpnext_sales_order_id}` : ""}`);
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
    extractionRetry.isPending || createCustomer.isPending ||
    salesOrder.isPending || reject.isPending || deliveryDateSave.isPending;

  const orderStatus = order.data?.status ?? "draft";
  const isDraft = orderStatus === "draft";
  const salesOrderLocked = Boolean(order.data?.erpnext_sales_order_id) || ["creating", "unknown", "created"].includes(order.data?.sales_order_creation_status ?? "");
  const canEditReview = isDraft && !salesOrderLocked;
  const displayOrderStatus =
    order.data?.sales_order_creation_status === "created"
      ? "approved"
      : orderStatus;
  const isMatched = document?.matching_status === "completed";
  const isValidated = document?.validation_status === "passed";
  const unmatched = lines.some(line => line.status !== "matched" || !line.matched_item?.name);
  const hasSavedDeliveryDate = Boolean(order.data?.delivery_date) &&
    deliveryDateValue === order.data?.delivery_date;
  const canApprove = isDraft && !salesOrderLocked && !!document && isMatched && isValidated &&
    !unmatched && hasSavedDeliveryDate && !busy;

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
                Received {formatDate(order.data.created_at)}
              </p>
            </div>
            <div className="flex items-center gap-2">
              <Badge tone={statusTone(displayOrderStatus)}>{statusLabel(displayOrderStatus)}</Badge>
              <Button variant="outline" onClick={refresh}><RefreshCw size={15} /> Refresh</Button>
            </div>
          </header>

          {error && <div role="alert" className="mb-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-700"><CircleAlert className="mr-2 inline" size={16}/>{error}</div>}
          {success && <div role="status" className="mb-4 rounded-lg border border-green-200 bg-green-50 p-3 text-sm text-green-800"><CheckCircle2 className="mr-2 inline" size={16}/>{success}</div>}

          <div className="mb-6 grid gap-4 sm:grid-cols-3">
            <Card className="p-4">
              <p className="text-xs uppercase text-slate-400">Customer</p>
              <p className="mt-2 font-semibold">{order.data.customer_name}</p>
              <p className="mt-1 text-xs text-slate-500">
                {matching.customer?.matched_customer?.name
                  ? `ERPNext: ${matching.customer.matched_customer.name}`
                  : order.data.erpnext_customer_id
                    ? `ERPNext: ${order.data.erpnext_customer_id}`
                    : "ERPNext customer not linked"}
              </p>
              {!matching.customer?.matched_customer?.name &&
                !order.data.erpnext_customer_id &&
                isDraft && (
                  <Button
                    className="mt-3 w-full"
                    size="sm"
                    variant="outline"
                    disabled={busy}
                    onClick={openCustomerDialog}
                  >
                    Create new customer
                  </Button>
                )}
            </Card>
            <Card className="p-4"><p className="text-xs uppercase text-slate-400">PO number</p><p className="mt-2 font-semibold">{order.data.customer_po_number || "Ã¢â‚¬â€"}</p></Card>
            <Card className="p-4"><p className="text-xs uppercase text-slate-400">PO total</p><p className="mt-2 font-semibold">{formatMoney(order.data.total_amount, order.data.currency)}</p></Card>
          </div>

          <div className="grid gap-6 xl:grid-cols-[minmax(0,1fr)_300px]">
            <main className="space-y-6">
              <Card className="p-5">
                <h2 className="font-semibold text-slate-900">Delivery date</h2>
                <p className="mt-1 text-sm text-slate-500">
                  Required by ERPNext when creating the Sales Order.
                  Enter the date agreed with the customer.
                </p>
                <div className="mt-4 flex flex-wrap items-end gap-3">
                  <div className="min-w-56 flex-1">
                    <Field label="Delivery date">
                      <input
                        type="date"
                        className={inputClass}
                        value={deliveryDateValue}
                        onChange={event => setDeliveryDate(event.target.value)}
                        disabled={!canEditReview || busy}
                      />
                    </Field>
                  </div>
                  <Button
                    disabled={
                      !canEditReview ||
                      !deliveryDateValue ||
                      hasSavedDeliveryDate ||
                      busy
                    }
                    onClick={() => deliveryDateSave.mutate()}
                  >
                    <Save size={16} />
                    {deliveryDateSave.isPending ? "Saving..." : "Save delivery date"}
                  </Button>
                </div>
                {!hasSavedDeliveryDate && (
                  <p className="mt-2 text-xs text-amber-700">
                    Save the confirmed delivery date before approving this order.
                  </p>
                )}
              </Card>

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
                <div className="flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="font-semibold text-slate-900">Extracted purchase order data</h2>
                    <p className="mt-1 text-sm text-slate-500">
                      Verify the information extracted from the uploaded PDF.
                    </p>
                  </div>

                  {(document?.extraction_status === "failed" ||
                    (document?.extraction_status === "extracted" &&
                      document.matching_status === "not_started" &&
                      document.validation_status === "not_started")) && (
                    <Button
                      variant="outline"
                      disabled={busy}
                      onClick={() => extractionRetry.mutate()}
                    >
                      <RefreshCw size={15} />
                      {extractionRetry.isPending
                        ? "Extracting..."
                        : document?.extraction_status === "extracted"
                          ? "Correct extraction"
                          : "Retry extraction"}
                    </Button>
                  )}
                </div>

                {!document && (
                  <p className="mt-3 text-sm text-slate-500">
                    Upload a PDF from the Orders page to extract purchase order details.
                  </p>
                )}

                {document?.extraction_status === "failed" && (
                  <p role="alert" className="mt-3 rounded-lg bg-red-50 p-3 text-sm text-red-700">
                    {document.extraction_error || "Extraction failed. Please retry."}
                  </p>
                )}

                {document?.extracted_data && (
                  <pre className="mt-4 max-h-96 overflow-auto rounded-lg bg-slate-50 p-4 text-xs leading-5 text-slate-700">
                    {JSON.stringify(document.extracted_data, null, 2)}
                  </pre>
                )}

                {document && !document.extracted_data && document.extraction_status !== "failed" && (
                  <p className="mt-3 text-sm text-slate-500">
                    Extraction status: {statusLabel(document.extraction_status)}.
                  </p>
                )}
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
                              <td className="p-3 font-medium text-slate-700">{line.source_product_name ?? line.product_name ?? "Ã¢â‚¬â€"}</td>
                              <td className="p-3">
                                <select
                                  aria-label={`Matched item line ${index + 1}`}
                                  className="min-w-48 rounded-lg border border-slate-200 bg-white p-2 text-sm"
                                  value={value.item_code}
                                  disabled={!canEditReview || !candidates.length}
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
                              <td className="p-3"><input aria-label={`Quantity line ${index + 1}`} className="w-20 rounded border p-2" type="number" min="0.001" step="0.001" value={value.quantity} disabled={!canEditReview} onChange={e => setLine(index, "quantity", e.target.value)}/></td>
                              <td className="p-3"><input aria-label={`Rate line ${index + 1}`} className="w-24 rounded border p-2" type="number" min="0.01" step="0.01" value={value.unit_price} disabled={!canEditReview} onChange={e => setLine(index, "unit_price", e.target.value)}/></td>
                              <td className="p-3">{erpRate ?? "Ã¢â‚¬â€"}</td>
                              <td className="p-3">{stock ?? "Ã¢â‚¬â€"}</td>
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
                  <Button variant="outline" disabled={!canEditReview || !lines.length || busy} onClick={() => save.mutate()}>
                    <Save size={15}/> {save.isPending ? "SavingÃ¢â‚¬Â¦" : "Save edits"}
                  </Button>
                </div>
              </Card>

              <Card className="p-5">
                <h2 className="mb-3 font-semibold">Processing workflow</h2>
                <div className="flex flex-wrap gap-2">
                  <Button variant="outline" disabled={!document || busy || document.extraction_status !== "extracted"} onClick={() => match.mutate()}>
                    <WandSparkles size={15}/> {match.isPending ? "MatchingÃ¢â‚¬Â¦" : "Run matching"}
                  </Button>
                  <Button variant="outline" disabled={!document || busy || !["completed", "review_required"].includes(document.matching_status)} onClick={() => validate.mutate()}>
                    <ShieldCheck size={15}/> {validate.isPending ? "ValidatingÃ¢â‚¬Â¦" : "Run validation"}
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
                  <CheckCircle2 size={16}/> {salesOrder.isPending ? "ApprovingÃ¢â‚¬Â¦" : "Approve"}
                </Button>
                {!isValidated && <p className="mt-2 text-xs text-amber-700">Validation must pass before approval.</p>}
                <Button className="mt-3 w-full" variant="danger" disabled={!canEditReview || busy || !!order.data.erpnext_sales_order_id || ["creating", "unknown", "created"].includes(order.data.sales_order_creation_status ?? "")} onClick={() => reject.mutate()}>
                  <XCircle size={16}/> {reject.isPending ? "RejectingÃ¢â‚¬Â¦" : "Reject"}
                </Button>
              </Card>
            </aside>
          </div>
        </>
      )}
      <Dialog
        open={customerDialogOpen}
        onOpenChange={open => {
          if (!createCustomer.isPending) setCustomerDialogOpen(open);
        }}
        title="Create ERPNext customer"
        description="Verify the details carefully. Customer creation requires your confirmation."
      >
        <form
          className="space-y-4"
          onSubmit={event => {
            event.preventDefault();
            createCustomer.mutate();
          }}
        >
          <Field label="Customer name">
            <input
              className={inputClass}
              required
              maxLength={140}
              value={customerName}
              onChange={event => setCustomerName(event.target.value)}
            />
          </Field>

          <Field label="Phone number">
            <input
              className={inputClass}
              value={customerPhone}
              onChange={event => setCustomerPhone(event.target.value)}
            />
          </Field>

          <Field label="Address">
            <textarea
              className={`${inputClass} h-auto min-h-20 py-2`}
              rows={3}
              value={customerAddress}
              onChange={event => setCustomerAddress(event.target.value)}
            />
          </Field>

          <Field label="Payment terms">
            <input
              className={inputClass}
              value={paymentTerms}
              onChange={event => setPaymentTerms(event.target.value)}
              placeholder="e.g. 30 days"
            />
          </Field>

          <p className="rounded-lg bg-amber-50 p-3 text-xs leading-5 text-amber-900">
            Check ERPNext for an existing customer before proceeding.
            The system never creates a customer automatically from a PDF.
          </p>

          {createCustomer.isError && (
            <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">
              {(createCustomer.error as Error).message}
            </p>
          )}

          <div className="flex justify-end gap-2">
            <Button
              type="button"
              variant="outline"
              disabled={createCustomer.isPending}
              onClick={() => setCustomerDialogOpen(false)}
            >
              Cancel
            </Button>
            <Button
              type="submit"
              disabled={createCustomer.isPending || !customerName.trim()}
            >
              {createCustomer.isPending ? "Creating..." : "Confirm and create"}
            </Button>
          </div>
        </form>
      </Dialog>
    </AppShell>
  );
}

function Status({ label, value }: { label: string; value?: string | null }) {
  return <div className="flex items-center justify-between gap-2"><span className="text-slate-600">{label}</span><Badge tone={statusTone(value ?? undefined)}>{statusLabel(value ?? undefined)}</Badge></div>;
}

export default function OrderReviewPage() {
  return <Suspense fallback={<p className="p-8 text-sm text-slate-500">Loading reviewÃ¢â‚¬Â¦</p>}><ReviewContent/></Suspense>;
}
