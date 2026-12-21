import Link from "next/link";

export default function UnauthorizedPage() {
  return (
    <main className="mx-auto max-w-xl p-8">
      <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
        ScholVault
      </p>
      <h1 className="mt-3 text-3xl font-semibold">Access unavailable</h1>
      <p className="mt-3 text-slate-600">
        Your account does not have permission to access this portal.
      </p>
      <Link
        className="mt-6 inline-block font-medium text-blue-700 hover:underline"
        href="/login"
      >
        Return to sign in
      </Link>
    </main>
  );
}
