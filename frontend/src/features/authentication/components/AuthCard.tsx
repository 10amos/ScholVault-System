import type { ReactNode } from "react";

import { BrandLogo } from "@/components/BrandLogo";
import { ThemeToggle } from "@/components/ThemeToggle";

export function AuthCard({
  children,
  description,
  title,
}: {
  children: ReactNode;
  description: string;
  title: string;
}) {
  return (
    <main className="relative flex min-h-screen items-center justify-center bg-sv-canvas px-4 py-12">
      <ThemeToggle className="absolute top-4 right-4" />
      <section className="w-full max-w-md">
        <div className="mb-6 text-center">
          <BrandLogo className="justify-center" size="medium" />
        </div>
        <div className="rounded-2xl border border-slate-100 bg-white p-6 shadow-sm sm:p-8">
          <h1 className="text-center text-2xl font-semibold tracking-tight text-sv-ink">
            {title}
          </h1>
          <p className="mt-2 text-center text-sm leading-6 text-sv-muted">
            {description}
          </p>
          <div className="mt-6">{children}</div>
        </div>
      </section>
    </main>
  );
}

export function AuthField({
  autoComplete,
  label,
  name,
  type = "text",
  value,
  onChange,
  required = true,
}: {
  autoComplete?: string;
  label: string;
  name: string;
  type?: string;
  value: string;
  onChange: (value: string) => void;
  required?: boolean;
}) {
  return (
    <label className="block text-sm font-medium text-slate-700" htmlFor={name}>
      {label}
      <input
        autoComplete={autoComplete}
        className="mt-1.5 block min-h-11 w-full rounded-lg bg-sv-wash px-3 py-2.5 text-sv-ink outline-none focus-visible:ring-2 focus-visible:ring-sv-blue"
        id={name}
        name={name}
        onChange={(event) => onChange(event.target.value)}
        required={required}
        type={type}
        value={value}
      />
    </label>
  );
}

export function AuthSubmit({
  children,
  disabled = false,
}: {
  children: ReactNode;
  disabled?: boolean;
}) {
  return (
    <button
      className="min-h-11 w-full rounded-lg bg-sv-navy px-4 py-2.5 font-medium text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue disabled:cursor-not-allowed disabled:opacity-60"
      disabled={disabled}
      type="submit"
    >
      {children}
    </button>
  );
}

export function AuthMessage({
  children,
  variant = "error",
}: {
  children: ReactNode;
  variant?: "error" | "success";
}) {
  return (
    <p
      className={
        variant === "error"
          ? "rounded-md bg-red-50 p-3 text-sm text-red-800"
          : "rounded-md bg-green-50 p-3 text-sm text-green-800"
      }
      role={variant === "error" ? "alert" : "status"}
    >
      {children}
    </p>
  );
}
