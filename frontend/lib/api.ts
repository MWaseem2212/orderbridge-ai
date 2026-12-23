const API_BASE = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");

export type UserRole = "admin" | "manager" | "operator";

export type User = {
  id: number;
  email: string;
  full_name: string;
  role: UserRole;
  is_active: boolean;
  created_at: string;
};

export type Order = {
  id: number;
  customer_name: string | null;
  erpnext_customer_id?: string | null;
  customer_po_number?: string | null;
  po_date?: string | null;
  delivery_date?: string | null;
  currency: string;
  total_amount?: number | string | null;
  status: string;
  created_at?: string;
  updated_at?: string;
  erpnext_sales_order_id?: string | null;
  sales_order_creation_status?: string | null;
};

export type Document = {
  id: number;
  order_id: number;
  original_filename: string;
  file_size_bytes: number;
  extraction_status: string;
  extracted_data?: Record<string, unknown> | null;
  extraction_error?: string | null;
  created_at?: string;
  matching_status: string;
  matching_results?: Record<string, unknown> | null;
  validation_status: string;
  validation_results?: Record<string, unknown> | null;
};

export type AdminOrder = Order & {
  operator: { id: number; full_name: string; email: string; role: UserRole } | null;
  derived_status: "needs_review" | "approved" | "rejected" | "failed" | "cancelled";
  latest_document: { id: number; original_filename: string; extraction_status: string; matching_status: string; validation_status: string } | null;
};
export type OperatorActivity = {
  id: number; full_name: string; email: string; role: UserRole;
  total: number; pending: number; approved: number; rejected: number; failed: number;
  last_activity: string | null;
};
export type AdminDashboardData = {
  orders: AdminOrder[]; operators: OperatorActivity[];
  totals: { total: number; pending: number; approved: number; rejected: number; failed: number };
};

export type SalesOrderResult = {
  order_id: number;
  erpnext_sales_order_id?: string | null;
  sales_order_creation_status: string;
  sales_order_error?: string | null;
};

export class ApiError extends Error {
  status: number;
  constructor(message: string, status: number) {
    super(message);
    this.status = status;
  }
}

export function getToken() {
  if (typeof window === "undefined") return null;
  return sessionStorage.getItem("orderbridge_access_token");
}

export function saveToken(token: string) {
  sessionStorage.setItem("orderbridge_access_token", token);
}

export function clearToken() {
  sessionStorage.removeItem("orderbridge_access_token");
}

async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  const token = getToken();

  if (token) headers.set("Authorization", `Bearer ${token}`);

  if (options.body && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  let response: Response;

  try {
    response = await fetch(`${API_BASE}${path}`, {
      ...options,
      headers,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "Cannot connect to the backend. Check that FastAPI is running.",
      0
    );
  }

  if (response.status === 401) {
    clearToken();
    if (typeof window !== "undefined" && window.location.pathname !== "/") {
      window.location.replace("/");
    }
  }

  if (!response.ok) {
    let message = `Request failed (${response.status})`;
    try {
      const data = await response.json();
      message = data?.error?.message || data?.detail || data?.message || message;
    } catch {}
    throw new ApiError(String(message), response.status);
  }

  if (response.status === 204) return undefined as T;
  return response.json() as Promise<T>;
}

export const api = {
  login: (email: string, password: string) =>
    request<{ access_token: string; token_type: string }>("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    }),

  me: () => request<User>("/auth/me"),

  adminUsers: () => request<User[]>("/admin/users"),
  adminOrders: () => request<AdminDashboardData>("/admin/orders"),

  createAdminUser: (data: {
    email: string;
    full_name: string;
    password: string;
    role: UserRole;
  }) =>
    request<User>("/admin/users", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  updateAdminUser: (
    id: number,
    data: { role?: UserRole; is_active?: boolean; full_name?: string }
  ) =>
    request<User>(`/admin/users/${id}`, {
      method: "PATCH",
      body: JSON.stringify(data),
    }),

  async orders(): Promise<Order[]> {
    const result = await request<Order[] | { items?: Order[]; orders?: Order[] }>(
      "/orders/?skip=0&limit=100"
    );
    if (Array.isArray(result)) return result;
    return result.items ?? result.orders ?? [];
  },

  order: (id: string) => request<Order>(`/orders/${id}`),

  createOrder: (data: {
    customer_name?: string;
    customer_po_number?: string;
    po_date?: string;
    currency?: string;
    total_amount?: number;
  } = {}) =>
    request<Order>("/orders/", {
      method: "POST",
      body: JSON.stringify(data),
    }),

  documents: (orderId: string) =>
    request<Document[]>(`/orders/${orderId}/documents`),

  documentFile: async (orderId: string, documentId: number): Promise<Blob> => {
    const token = getToken();
    const response = await fetch(
      `${API_BASE}/orders/${orderId}/documents/${documentId}/file`,
      {
        headers: token ? { Authorization: `Bearer ${token}` } : {},
        cache: "no-store",
      }
    );
    if (!response.ok) {
      let message = `PDF request failed (${response.status})`;
      try {
        const data = await response.json();
        message = data?.detail || message;
      } catch {}
      throw new ApiError(String(message), response.status);
    }
    return response.blob();
  },


  uploadDocument: (orderId: string, file: File) => {
    const body = new FormData();
    body.append("file", file);
    return request<Document>(`/orders/${orderId}/documents`, {
      method: "POST",
      body,
    });
  },

  extract: (orderId: string, documentId: number) =>
    request<Document>(`/orders/${orderId}/documents/${documentId}/extract`, {
      method: "POST",
    }),

  match: (orderId: string, documentId: number) =>
    request<Document>(`/orders/${orderId}/documents/${documentId}/match`, {
      method: "POST",
    }),

  validate: (orderId: string, documentId: number) =>
    request<Document>(`/orders/${orderId}/documents/${documentId}/validate`, {
      method: "POST",
    }),

  saveReview: (
    orderId: string,
    documentId: number,
    lineItems: Array<{
      line_index: number;
      item_code: string;
      quantity: number;
      unit_price: number;
    }>
  ) =>
    request<Document>(`/orders/${orderId}/documents/${documentId}/review`, {
      method: "PATCH",
      body: JSON.stringify({ line_items: lineItems }),
    }),

  updateOrderStatus: (orderId: string, status: "cancelled" | "rejected") =>
    request<Order>(`/orders/${orderId}/status`, {
      method: "PATCH",
      body: JSON.stringify({ status }),
    }),

  updateOrderDeliveryDate: (orderId: string, deliveryDate: string) =>
    request<Order>(`/orders/${orderId}/delivery-date`, {
      method: "PATCH",
      body: JSON.stringify({ delivery_date: deliveryDate }),
    }),

  createERPNextCustomer: (
    orderId: string,
    data: {
      customer_name: string;
      phone?: string;
      address?: string;
      payment_terms?: string;
    }
  ) =>
    request<{
      order_id: number;
      customer_name: string;
      erpnext_customer_id: string;
      address_created: boolean;
    }>(`/orders/${orderId}/erpnext-customer`, {
      method: "POST",
      body: JSON.stringify(data),
    }),

  createSalesOrder: (orderId: string, documentId: number) =>
    request<SalesOrderResult>(
      `/orders/${orderId}/documents/${documentId}/sales-order`,
      {
        method: "POST",
        body: JSON.stringify({ approved: true }),
      }
    ),
};