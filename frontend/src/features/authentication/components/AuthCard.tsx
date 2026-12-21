import type { ReactNode } from "react";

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
    <main className="flex min-h-screen items-center justify-center bg-slate-50 px-4 py-12">
      <section className="w-full max-w-md rounded-xl border border-slate-200 bg-white p-7 shadow-sm">
        <p className="text-sm font-semibold tracking-wide text-blue-700">
          ScholVault
        </p>
        <h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-950">
          {title}
        </h1>
        <p className="mt-2 text-sm leading-6 text-slate-600">{description}</p>
        <div className="mt-6">{children}</div>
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
        className="mt-1.5 block w-full rounded-md border border-slate-300 px-3 py-2.5 text-slate-950 shadow-sm outline-none focus:border-blue-600 focus:ring-2 focus:ring-blue-100"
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
      className="w-full rounded-md bg-blue-700 px-4 py-2.5 font-medium text-white hover:bg-blue-800 disabled:cursor-not-allowed disabled:opacity-60"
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
