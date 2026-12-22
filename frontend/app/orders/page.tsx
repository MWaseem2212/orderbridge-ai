"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import {
  useMutation,
  useQueries,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import {
  ArrowUpRight,
  FilePlus2,
  FileText,
  RefreshCw,
  Search,
  Upload,
} from "lucide-react";

import { api, getToken, type Document, type Order } from "@/lib/api";
import { formatDate } from "@/lib/utils";
import { AppShell } from "@/components/app-shell";
import { Badge, Button, Card, Dialog, Field, inputClass } from "@/components/ui";

type OrderFilter =
  | "all"
  | "needs_review"
  | "approved"
  | "rejected"
  | "failed";

type OrderStatus =
  | "needs_review"
  | "approved"
  | "rejected"
  | "failed"
  | "cancelled";

type OrderForm = {
  customer_name: string;
  customer_po_number: string;
  po_date: string;
  currency: string;
  total_amount: string;
};

const FILTERS: { value: OrderFilter; label: string }[] = [
  { value: "all", label: "All" },
  { value: "needs_review", label: "Needs review" },
  { value: "approved", label: "Approved" },
  { value: "rejected", label: "Rejected" },
  { value: "failed", label: "Failed" },
];

const INITIAL_FORM: OrderForm = {
  customer_name: "",
  customer_po_number: "",
  po_date: "",
  currency: "USD",
  total_amount: "",
};

function asRecord(value: unknown): Record<string, unknown> | null {
  if (typeof value !== "object" || value === null || Array.isArray(value)) {
    return null;
  }

  return value as Record<string, unknown>;
}

function getOrderStatus(order: Order, documents: Document[]): OrderStatus {
  if (order.sales_order_creation_status === "created") {
    return "approved";
  }

  if (order.status === "cancelled") {
    return "cancelled";
  }

  if (order.sales_order_creation_status === "failed") {
    return "failed";
  }

  if (
    documents.some(
      (document) =>
        document.extraction_status === "failed" ||
        document.validation_status === "failed"
    )
  ) {
    return "failed";
  }

  return "needs_review";
}

function getStatusLabel(status: OrderStatus): string {
  const labels: Record<OrderStatus, string> = {
    needs_review: "Needs review",
    approved: "Approved",
    rejected: "Rejected",
    failed: "Failed",
    cancelled: "Cancelled",
  };

  return labels[status];
}

function getStatusTone(
  status: OrderStatus
): "yellow" | "green" | "red" | "slate" {
  if (status === "approved") return "green";
  if (status === "failed" || status === "rejected") return "red";
  if (status === "needs_review") return "yellow";
  return "slate";
}

function getLineCount(documents: Document[]): number {
  const document = documents[documents.length - 1];
  if (!document) return 0;

  const matching = asRecord(document.matching_results);
  const extracted = asRecord(document.extracted_data);

  const matchingLines = matching?.line_items;
  const extractedLines = extracted?.line_items;

  if (Array.isArray(matchingLines)) return matchingLines.length;
  if (Array.isArray(extractedLines)) return extractedLines.length;

  return 0;
}

function getWarningCount(documents: Document[]): number {
  const document = documents[documents.length - 1];
  if (!document) return 0;

  const matching = asRecord(document.matching_results);
  const validation = asRecord(document.validation_results);

  const matchingLines = matching?.line_items;
  let matchingWarnings = 0;

  if (Array.isArray(matchingLines)) {
    matchingWarnings = matchingLines.filter((line) => {
      const item = asRecord(line);
      return (
        item?.status === "review_required" ||
        item?.status === "unmatched"
      );
    }).length;
  }

  const validationWarnings =
    validation?.warnings ?? validation?.issues;

  if (Array.isArray(validationWarnings)) {
    return Math.max(matchingWarnings, validationWarnings.length);
  }

  return matchingWarnings;
}

export default function OrdersPage() {
  const router = useRouter();
  const authenticated = typeof window !== "undefined" && Boolean(getToken());
  const client = useQueryClient();
  const [dialogOpen, setDialogOpen] = useState(false);
  const [search, setSearch] = useState("");
  const [activeFilter, setActiveFilter] = useState<OrderFilter>("all");
  const [error, setError] = useState("");
  const [form, setForm] = useState<OrderForm>(INITIAL_FORM);
  const [file, setFile] = useState<File | null>(null);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/");
    }
  }, [router]);

  const orders = useQuery({
    queryKey: ["orders"],
    queryFn: api.orders,
    enabled: authenticated,
  });

  const documentQueries = useQueries({
    queries: (orders.data ?? []).map((order) => ({
      queryKey: ["order-documents", order.id],
      queryFn: () => api.documents(String(order.id)),
      enabled: authenticated && !!orders.data,
    })),
  });

  const documentsByOrder = new Map<number, Document[]>();

  (orders.data ?? []).forEach((order, index) => {
    documentsByOrder.set(
      order.id,
      documentQueries[index]?.data ?? []
    );
  });

  const createAndUpload = useMutation({
    mutationFn: async () => {
      if (!file) {
        throw new Error("Please select a purchase order PDF.");
      }

      const order = await api.createOrder({
        customer_name: form.customer_name.trim(),
        customer_po_number: form.customer_po_number.trim() || undefined,
        po_date: form.po_date || undefined,
        currency: form.currency,
        total_amount: form.total_amount
          ? Number(form.total_amount)
          : undefined,
      });

      try {
        await api.uploadDocument(String(order.id), file);
      } catch (uploadError) {
        return {
          order,
          uploadError:
            uploadError instanceof Error
              ? uploadError.message
              : "PDF upload failed.",
        };
      }

      return { order, uploadError: null };
    },

    onSuccess: ({ order }) => {
      setDialogOpen(false);
      setForm(INITIAL_FORM);
      setFile(null);
      setError("");

      client.invalidateQueries({ queryKey: ["orders"] });
      router.push(`/orders/${order.id}`);
    },

    onError: (err: Error) => setError(err.message),
  });

  const allOrders = orders.data ?? [];

  const getStatus = (order: Order) =>
    getOrderStatus(order, documentsByOrder.get(order.id) ?? []);

  const counts = {
    all: allOrders.length,
    needs_review: allOrders.filter(
      (order) => getStatus(order) === "needs_review"
    ).length,
    approved: allOrders.filter(
      (order) => getStatus(order) === "approved"
    ).length,
    rejected: allOrders.filter(
      (order) => getStatus(order) === "rejected"
    ).length,
    failed: allOrders.filter(
      (order) => getStatus(order) === "failed"
    ).length,
  };

  const filteredOrders = allOrders.filter((order) => {
    const query = search.trim().toLowerCase();

    const matchesSearch =
      !query ||
      `${order.id} ${order.customer_name} ${
        order.customer_po_number ?? ""
      }`.toLowerCase().includes(query);

    const matchesFilter =
      activeFilter === "all" || getStatus(order) === activeFilter;

    return matchesSearch && matchesFilter;
  });

  const documentsLoading = documentQueries.some(
    (query) => query.isLoading
  );

  function openUploadDialog() {
    setError("");
    setForm(INITIAL_FORM);
    setFile(null);
    setDialogOpen(true);
  }

  function submitUpload(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    if (!file) {
      setError("Please select a purchase order PDF.");
      return;
    }

    if (!file.name.toLowerCase().endsWith(".pdf")) {
      setError("Only PDF files are supported.");
      return;
    }

    if (file.size > 10 * 1024 * 1024) {
      setError("PDF file must not exceed 10 MB.");
      return;
    }

    createAndUpload.mutate();
  }

  return (
    <AppShell>
      <div className="mb-8 flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-blue-600">
            ORDER MANAGEMENT
          </p>
          <h1 className="mt-1 text-3xl font-bold tracking-tight text-slate-900">
            Purchase orders
          </h1>
          <p className="mt-2 text-sm text-slate-500">
            Review customer purchase orders and track their processing status.
          </p>
        </div>

        <Button onClick={openUploadDialog}>
          <Upload size={17} />
          Upload PO
        </Button>
      </div>

      <div className="mb-6 grid gap-4 sm:grid-cols-3">
        <Card className="p-5">
          <p className="text-sm text-slate-500">Total orders</p>
          <p className="mt-2 text-3xl font-bold text-slate-900">
            {orders.data?.length ?? "â€”"}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Orders in your account
          </p>
        </Card>

        <Card className="p-5">
          <p className="text-sm text-slate-500">Needs review</p>
          <p className="mt-2 text-3xl font-bold text-amber-600">
            {orders.data ? counts.needs_review : "â€”"}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Awaiting review and approval
          </p>
        </Card>

        <Card className="p-5">
          <p className="text-sm text-slate-500">Approved</p>
          <p className="mt-2 text-3xl font-bold text-green-600">
            {orders.data ? counts.approved : "â€”"}
          </p>
          <p className="mt-1 text-xs text-slate-400">
            Sales Orders created in ERPNext
          </p>
        </Card>
      </div>

      <Card className="overflow-hidden">
        <div className="border-b border-slate-100 p-5">
          <div className="flex flex-col justify-between gap-4 lg:flex-row lg:items-center">
            <div>
              <h2 className="font-semibold text-slate-900">
                Purchase order workspace
              </h2>
              <p className="mt-1 text-xs text-slate-500">
                Track uploaded documents and their processing progress.
              </p>
            </div>

            <div className="flex flex-col gap-2 sm:flex-row">
              <div className="relative">
                <Search
                  className="absolute left-3 top-2.5 text-slate-400"
                  size={16}
                />
                <input
                  className={`${inputClass} w-full pl-9 sm:w-64`}
                  placeholder="Search customer or PO..."
                  value={search}
                  onChange={(event) => setSearch(event.target.value)}
                />
              </div>

              <Button
                variant="outline"
                size="icon"
                aria-label="Refresh orders"
                onClick={() => {
                  orders.refetch();
                  client.invalidateQueries({
                    queryKey: ["order-documents"],
                  });
                }}
              >
                <RefreshCw size={16} />
              </Button>
            </div>
          </div>

          <div className="mt-5 flex flex-wrap gap-2">
            {FILTERS.map((filter) => (
              <button
                key={filter.value}
                type="button"
                onClick={() => setActiveFilter(filter.value)}
                className={`rounded-lg px-3 py-2 text-sm font-medium transition ${
                  activeFilter === filter.value
                    ? "bg-blue-600 text-white"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {filter.label}
                <span className="ml-2 opacity-75">
                  {counts[filter.value]}
                </span>
              </button>
            ))}
          </div>
        </div>

        {orders.isLoading && (
          <div className="p-12 text-center text-sm text-slate-500">
            Loading purchase orders...
          </div>
        )}

        {orders.isError && (
          <div className="p-8 text-center">
            <p className="text-sm text-red-600">
              {(orders.error as Error).message}
            </p>
            <Button
              className="mt-4"
              variant="outline"
              onClick={() => orders.refetch()}
            >
              Try again
            </Button>
          </div>
        )}

        {orders.data && filteredOrders.length === 0 && (
          <div className="p-12 text-center">
            <FileText
              className="mx-auto text-slate-300"
              size={34}
            />
            <p className="mt-3 font-medium text-slate-700">
              {activeFilter === "rejected"
                ? "No rejected orders"
                : search
                  ? "No matching purchase orders"
                  : activeFilter === "all"
                    ? "No purchase orders yet"
                    : `No ${FILTERS.find((item) => item.value === activeFilter)?.label.toLowerCase()} orders`}
            </p>
            <p className="mt-1 text-sm text-slate-500">
              {activeFilter === "rejected"
                ? "The rejection workflow will be available when backend support is implemented."
                : search
                  ? "Try another search term."
                  : "Upload a customer purchase order PDF to get started."}
            </p>
          </div>
        )}

        {orders.data && filteredOrders.length > 0 && (
          <div className="overflow-x-auto">
            <table className="w-full min-w-[900px] text-left text-sm">
              <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                <tr>
                  <th className="px-5 py-3 font-semibold">PO number</th>
                  <th className="px-5 py-3 font-semibold">Customer</th>
                  <th className="px-5 py-3 font-semibold">Received</th>
                  <th className="px-5 py-3 font-semibold">Lines</th>
                  <th className="px-5 py-3 font-semibold">Warnings</th>
                  <th className="px-5 py-3 font-semibold">Status</th>
                  <th className="px-5 py-3 font-semibold">Sales Order</th>
                  <th className="px-5 py-3" />
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100">
                {filteredOrders.map((order) => {
                  const documents =
                    documentsByOrder.get(order.id) ?? [];
                  const status = getStatus(order);
                  const documentLoading =
                    documentQueries[
                      allOrders.findIndex((item) => item.id === order.id)
                    ]?.isLoading ?? false;

                  return (
                    <tr
                      key={order.id}
                      className="transition hover:bg-slate-50"
                    >
                      <td className="px-5 py-4 font-semibold text-slate-900">
                        {order.customer_po_number || `Order #${order.id}`}
                      </td>

                      <td className="px-5 py-4 font-medium text-slate-700">
                        {order.customer_name}
                      </td>

                      <td className="px-5 py-4 text-slate-500">
                        {formatDate(order.created_at)}
                      </td>

                      <td className="px-5 py-4 text-slate-600">
                        {documentLoading || documentsLoading
                          ? "..."
                          : getLineCount(documents)}
                      </td>

                      <td className="px-5 py-4">
                        {documentLoading
                          ? "..."
                          : getWarningCount(documents) > 0
                            ? (
                              <span className="font-medium text-amber-700">
                                {getWarningCount(documents)}
                              </span>
                            )
                            : <span className="text-slate-400">0</span>}
                      </td>

                      <td className="px-5 py-4">
                        <Badge tone={getStatusTone(status)}>
                          {getStatusLabel(status)}
                        </Badge>
                      </td>

                      <td className="px-5 py-4 text-slate-600">
                        {order.erpnext_sales_order_id || "â€”"}
                      </td>

                      <td className="px-5 py-4 text-right">
                        <Button
                          variant="ghost"
                          size="sm"
                          onClick={() =>
                            router.push(`/orders/${order.id}`)
                          }
                        >
                          Review
                          <ArrowUpRight size={15} />
                        </Button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        <div className="border-t border-slate-100 px-5 py-3 text-xs text-slate-400">
          {orders.data
            ? `${filteredOrders.length} of ${orders.data.length} purchase orders`
            : " "}
        </div>
      </Card>

      <Dialog
        open={dialogOpen}
        onOpenChange={setDialogOpen}
        title="Upload customer purchase order"
        description="Create the local order and attach its PDF. ERPNext customer creation is a separate workflow."
      >
        <form className="space-y-4" onSubmit={submitUpload}>
          <Field label="Customer name">
            <input
              className={inputClass}
              required
              value={form.customer_name}
              onChange={(event) =>
                setForm({ ...form, customer_name: event.target.value })
              }
              placeholder="Customer or company name"
            />
          </Field>

          <Field label="Customer PO number">
            <input
              className={inputClass}
              value={form.customer_po_number}
              onChange={(event) =>
                setForm({
                  ...form,
                  customer_po_number: event.target.value,
                })
              }
              placeholder="Purchase order number"
            />
          </Field>

          <div className="grid grid-cols-2 gap-3">
            <Field label="PO date">
              <input
                className={inputClass}
                type="date"
                value={form.po_date}
                onChange={(event) =>
                  setForm({ ...form, po_date: event.target.value })
                }
              />
            </Field>

            <Field label="Currency">
              <select
                className={inputClass}
                value={form.currency}
                onChange={(event) =>
                  setForm({ ...form, currency: event.target.value })
                }
              >
                <option>USD</option>
                <option>EUR</option>
                <option>GBP</option>
                <option>PKR</option>
                <option>AED</option>
              </select>
            </Field>
          </div>

          <Field label="Total amount">
            <input
              className={inputClass}
              type="number"
              min="0"
              step="0.01"
              value={form.total_amount}
              onChange={(event) =>
                setForm({ ...form, total_amount: event.target.value })
              }
              placeholder="Optional"
            />
          </Field>

          <Field label="Purchase order PDF (maximum 10 MB)">
            <input
              className={`${inputClass} h-auto py-2`}
              type="file"
              accept=".pdf,application/pdf"
              required
              onChange={(event) =>
                setFile(event.target.files?.[0] ?? null)
              }
            />
          </Field>

          {file && (
            <p className="text-xs text-slate-500">
              Selected: {file.name} (
              {(file.size / (1024 * 1024)).toFixed(2)} MB)
            </p>
          )}

          {error && (
            <p
              role="alert"
              className="rounded-lg bg-red-50 p-3 text-sm text-red-700"
            >
              {error}
            </p>
          )}

          <div className="flex justify-end gap-2 pt-2">
            <Button
              type="button"
              variant="outline"
              onClick={() => setDialogOpen(false)}
              disabled={createAndUpload.isPending}
            >
              Cancel
            </Button>

            <Button
              type="submit"
              disabled={createAndUpload.isPending}
            >
              {createAndUpload.isPending ? (
                "Uploading..."
              ) : (
                <>
                  <FilePlus2 size={16} />
                  Create order & upload
                </>
              )}
            </Button>
          </div>
        </form>
      </Dialog>
    </AppShell>
  );
}



