"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { useMutation } from "@tanstack/react-query";
import { ArrowRight, Boxes, LockKeyhole } from "lucide-react";
import { api, clearToken, getToken, saveToken } from "@/lib/api";
import { Button, Card, Field, inputClass } from "@/components/ui";

export default function LoginPage() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [checking, setChecking] = useState(() => Boolean(getToken()));
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    if (!getToken()) {
      return () => { active = false; };
    }

    api.me().then(() => {
      if (active) router.replace("/orders");
    }).catch(() => {
      clearToken();
      if (active) setChecking(false);
    });
    return () => { active = false; };
  }, [router]);

  const login = useMutation({
    mutationFn: async () => {
      const result = await api.login(email.trim(), password);
      saveToken(result.access_token);
      await api.me();
    },
    onSuccess: () => router.replace("/orders"),
    onError: (err: Error) => {
      setError(err.message);
    },
  });

  function submit(event: React.FormEvent) {
    event.preventDefault();
    setError("");
    login.mutate();
  }

  if (checking) {
    return <div className="flex min-h-screen items-center justify-center text-sm text-slate-500">Checking session…</div>;
  }

  return (
    <main className="grid min-h-screen lg:grid-cols-2">
      <section className="hidden flex-col justify-between bg-slate-950 p-12 text-white lg:flex">
        <div className="flex items-center gap-3"><div className="rounded-xl bg-blue-600 p-2.5"><Boxes size={24} /></div><span className="text-xl font-bold">OrderBridge AI</span></div>
        <div className="max-w-lg">
          <p className="mb-4 text-sm font-semibold uppercase tracking-[0.2em] text-blue-400">Intelligent order operations</p>
          <h1 className="text-5xl font-semibold leading-tight tracking-tight">From purchase order to ERP, without the friction.</h1>
          <p className="mt-6 max-w-md leading-7 text-slate-400">Review extracted purchase orders, validate product matches and create ERPNext sales orders through a controlled approval workflow.</p>
        </div>
        <p className="text-xs text-slate-500">OrderBridge AI · Secure order workspace</p>
      </section>
      <section className="flex items-center justify-center px-5 py-12">
        <div className="w-full max-w-md">
          <div className="mb-8 lg:hidden"><div className="mb-4 inline-flex rounded-xl bg-blue-600 p-3 text-white"><Boxes size={24} /></div><h1 className="text-2xl font-bold text-slate-900">OrderBridge AI</h1></div>
          <div className="mb-8">
            <p className="text-sm font-semibold text-blue-600">WELCOME BACK</p>
            <h2 className="mt-2 text-3xl font-bold tracking-tight text-slate-900">Sign in to your account</h2>
            <p className="mt-2 text-sm text-slate-500">Enter your credentials to access your workspace.</p>
          </div>
          <Card className="p-7">
            <form onSubmit={submit} className="space-y-5">
              <Field label="Email address">
                <input className={inputClass} type="email" autoComplete="username" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="you@company.com" />
              </Field>
              <Field label="Password">
                <input className={inputClass} type="password" autoComplete="current-password" required value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Enter your password" />
              </Field>
              {error && <p role="alert" className="rounded-lg bg-red-50 p-3 text-sm text-red-700">{error}</p>}
              <Button className="w-full" size="lg" type="submit" disabled={login.isPending}>
                {login.isPending ? "Signing in…" : <>Sign in <ArrowRight size={17} /></>}
              </Button>
              <p className="flex items-center justify-center gap-2 text-xs text-slate-400"><LockKeyhole size={13} /> Secured with bearer-token authentication</p>
            </form>
          </Card>
          <p className="mt-6 text-center text-xs text-slate-400">Access is managed by your OrderBridge administrator.</p>
        </div>
      </section>
    </main>
  );
}
