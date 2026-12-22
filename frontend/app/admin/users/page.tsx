"use client";

import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AppShell } from "@/components/app-shell";
import { api, ApiError, UserRole } from "@/lib/api";
import { Button, Card, Field, inputClass } from "@/components/ui";

export default function AdminUsersPage() {
  const queryClient = useQueryClient();
  const users = useQuery({
    queryKey: ["admin-users"],
    queryFn: api.adminUsers,
    retry: false,
  });

  const [email, setEmail] = useState("");
  const [fullName, setFullName] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState<UserRole>("operator");
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");

  const createUser = useMutation({
    mutationFn: api.createAdminUser,
    onSuccess: () => {
      setEmail("");
      setFullName("");
      setPassword("");
      setRole("operator");
      setError("");
      setMessage("User account created successfully.");
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err: Error) => {
      setMessage("");
      setError(err.message);
    },
  });

  const updateUser = useMutation({
    mutationFn: ({
      id,
      data,
    }: {
      id: number;
      data: { role?: UserRole; is_active?: boolean };
    }) => api.updateAdminUser(id, data),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: ["admin-users"] });
    },
    onError: (err: Error) => setError(err.message),
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    setMessage("");
    createUser.mutate({
      email: email.trim(),
      full_name: fullName.trim(),
      password,
      role,
    });
  }

  return (
    <AppShell>
      <div className="mb-8">
        <p className="text-sm font-semibold text-blue-600">ADMINISTRATION</p>
        <h1 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">
          User management
        </h1>
        <p className="mt-2 text-sm text-slate-500">
          Create staff accounts and manage access to the OrderBridge workspace.
        </p>
      </div>

      <div className="grid gap-6 xl:grid-cols-[minmax(320px,420px)_1fr]">
        <Card className="h-fit p-6">
          <h2 className="text-lg font-semibold text-slate-900">Create account</h2>
          <p className="mb-5 mt-1 text-sm text-slate-500">
            Share the temporary login details securely with the new user.
          </p>
          <form onSubmit={submit} className="space-y-4">
            <Field label="Full name">
              <input
                className={inputClass}
                required
                minLength={2}
                maxLength={100}
                value={fullName}
                onChange={(event) => setFullName(event.target.value)}
              />
            </Field>
            <Field label="Email address">
              <input
                className={inputClass}
                type="email"
                required
                value={email}
                onChange={(event) => setEmail(event.target.value)}
              />
            </Field>
            <Field label="Initial password (minimum 12 characters)">
              <input
                className={inputClass}
                type="password"
                required
                minLength={12}
                maxLength={128}
                autoComplete="new-password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
              />
            </Field>
            <Field label="Role">
              <select
                className={inputClass}
                value={role}
                onChange={(event) => setRole(event.target.value as UserRole)}
              >
                <option value="operator">Operator</option>
                <option value="manager">Manager</option>
                <option value="admin">Administrator</option>
              </select>
            </Field>
            {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
            {message && <p role="status" className="rounded-lg bg-green-50 p-3 text-sm text-green-700">{message}</p>}
            <Button className="w-full" type="submit" disabled={createUser.isPending}>
              {createUser.isPending ? "Creating account..." : "Create account"}
            </Button>
          </form>
        </Card>

        <Card className="overflow-hidden">
          <div className="border-b border-slate-100 px-6 py-5">
            <h2 className="text-lg font-semibold text-slate-900">Team accounts</h2>
            <p className="mt-1 text-sm text-slate-500">
              {users.data?.length ?? 0} accounts
            </p>
          </div>
          {users.isLoading ? (
            <p className="p-6 text-sm text-slate-500">Loading accounts...</p>
          ) : users.isError ? (
            <p role="alert" className="p-6 text-sm text-red-700">
              {users.error instanceof ApiError
                ? users.error.message
                : "Unable to load user accounts."}
            </p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3">User</th>
                    <th className="px-5 py-3">Role</th>
                    <th className="px-5 py-3">Status</th>
                    <th className="px-5 py-3">Access</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.data?.map((user) => (
                    <tr key={user.id}>
                      <td className="px-5 py-4">
                        <p className="font-medium text-slate-900">{user.full_name}</p>
                        <p className="mt-1 text-xs text-slate-500">{user.email}</p>
                      </td>
                      <td className="px-5 py-4">
                        <select
                          className="rounded-md border border-slate-200 bg-white px-2 py-1.5 text-xs"
                          value={user.role}
                          disabled={updateUser.isPending}
                          onChange={(event) =>
                            updateUser.mutate({
                              id: user.id,
                              data: { role: event.target.value as UserRole },
                            })
                          }
                        >
                          <option value="operator">Operator</option>
                          <option value="manager">Manager</option>
                          <option value="admin">Administrator</option>
                        </select>
                      </td>
                      <td className="px-5 py-4">
                        <span className={user.is_active
                          ? "rounded-full bg-green-50 px-2.5 py-1 text-xs font-medium text-green-700"
                          : "rounded-full bg-red-50 px-2.5 py-1 text-xs font-medium text-red-700"
                        }>
                          {user.is_active ? "Active" : "Inactive"}
                        </span>
                      </td>
                      <td className="px-5 py-4">
                        <Button
                          size="sm"
                          variant="outline"
                          disabled={updateUser.isPending}
                          onClick={() =>
                            updateUser.mutate({
                              id: user.id,
                              data: { is_active: !user.is_active },
                            })
                          }
                        >
                          {user.is_active ? "Deactivate" : "Activate"}
                        </Button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Card>
      </div>
    </AppShell>
  );
}
