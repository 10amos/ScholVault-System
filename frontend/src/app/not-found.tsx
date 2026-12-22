import Link from "next/link";

export default function NotFound() {
  return (
    <main className="grid min-h-screen place-items-center bg-sv-canvas px-5 py-12">
      <section className="max-w-lg text-center">
        <p className="inline-flex rounded-full bg-indigo-100 px-3 py-1 text-xs font-semibold tracking-wide text-sv-ink">
          Error 404
        </p>
        <h1 className="mt-5 text-3xl font-semibold tracking-tight text-sv-ink sm:text-4xl">
          We couldn&apos;t find that page
        </h1>
        <p className="mt-3 text-sv-muted">
          The link may be incorrect, or the page may have moved.
        </p>
        <Link
          className="mt-7 inline-flex min-h-11 items-center rounded-lg bg-sv-navy px-5 py-2.5 text-sm font-semibold text-white hover:bg-slate-800 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-sv-blue"
          href="/"
        >
          Return to ScholVault
        </Link>
      </section>
    </main>
  );
}
