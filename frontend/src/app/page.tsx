import { ApiStatus } from "@/components/ApiStatus";
import Link from "next/link";

export default function Home() {
  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col justify-center gap-5 p-8">
      <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
        ScholVault
      </p>
      <h1 className="text-4xl font-semibold tracking-tight text-slate-950">
        School-fee management, made clearer.
      </h1>
      <p className="max-w-xl text-slate-600">
        The development foundation is ready for the next product phase.
      </p>
      <ApiStatus />
      <div className="flex flex-wrap gap-4">
        <Link
          className="rounded-md bg-blue-700 px-4 py-2 text-sm font-medium text-white hover:bg-blue-800"
          href="/login"
        >
          Login
        </Link>
        <Link
          className="rounded-md border border-slate-300 px-4 py-2 text-sm font-medium text-slate-800 hover:bg-slate-100"
          href="/register"
        >
          Register
        </Link>
        <Link
          className="self-center text-sm text-slate-600 underline"
          href="/parent/dashboard"
        >
          View parent placeholder
        </Link>
      </div>
    </main>
  );
}
