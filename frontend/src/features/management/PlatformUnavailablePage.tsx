type PlatformMetric = {
  label: string;
  detail: string;
};

type PlatformUnavailablePageProps = {
  title: string;
  description: string;
  metrics: PlatformMetric[];
  filters: string[];
  searchPlaceholder: string;
  tableTitle: string;
  tableDescription: string;
  columns: string[];
  emptyTitle: string;
  emptyDescription: string;
  dependencyTitle: string;
  dependencies: string[];
  exportLabel?: string;
  primaryActionLabel?: string;
};

export function PlatformUnavailablePage({
  title,
  description,
  metrics,
  filters,
  searchPlaceholder,
  tableTitle,
  tableDescription,
  columns,
  emptyTitle,
  emptyDescription,
  dependencyTitle,
  dependencies,
  exportLabel,
  primaryActionLabel,
}: PlatformUnavailablePageProps) {
  const noticeId = "platform-feature-dependencies";

  return (
    <section className="mx-auto w-full max-w-[1440px] space-y-7">
      <header className="flex flex-col gap-4 md:flex-row md:items-end md:justify-between">
        <div>
          <nav aria-label="Breadcrumb" className="text-sm text-sv-muted">
            <span>Platform Admin</span>
            <span aria-hidden="true"> / </span>
            <span className="text-sv-ink">{title}</span>
          </nav>
          <h1 className="mt-2 text-3xl font-semibold tracking-tight text-sv-ink">
            {title}
          </h1>
          <p className="mt-2 max-w-3xl text-sm leading-6 text-sv-muted">
            {description}
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          {exportLabel && (
            <button
              aria-describedby={noticeId}
              className="min-h-10 rounded-lg bg-white px-4 py-2 text-sm font-medium text-sv-muted shadow-sm disabled:cursor-not-allowed disabled:opacity-60"
              disabled
              title="Export is unavailable until the backend exposes these records."
              type="button"
            >
              {exportLabel}
            </button>
          )}
          {primaryActionLabel && (
            <button
              aria-describedby={noticeId}
              className="min-h-10 rounded-lg bg-sv-navy px-4 py-2 text-sm font-medium text-white disabled:cursor-not-allowed disabled:opacity-50"
              disabled
              title="This operation is not available in the backend."
              type="button"
            >
              {primaryActionLabel}
            </button>
          )}
        </div>
      </header>

      <section
        aria-label={`${title} summary`}
        className="grid gap-4 sm:grid-cols-2 xl:grid-cols-4"
      >
        {metrics.map((metric) => (
          <article
            className="flex min-h-36 flex-col justify-between gap-3 rounded-xl bg-white p-5 shadow-sm"
            key={metric.label}
          >
            <h2 className="text-sm font-medium text-sv-muted">
              {metric.label}
            </h2>
            <p className="text-2xl font-semibold tabular-nums text-sv-ink">
              Not available
            </p>
            <p className="text-xs leading-5 text-sv-muted">{metric.detail}</p>
          </article>
        ))}
      </section>

      <section
        aria-labelledby="dependency-heading"
        className="rounded-xl border border-amber-200 bg-amber-50 p-5 text-amber-950"
        id={noticeId}
        role="note"
      >
        <h2 className="font-semibold" id="dependency-heading">
          {dependencyTitle}
        </h2>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-sm leading-6">
          {dependencies.map((dependency) => (
            <li key={dependency}>{dependency}</li>
          ))}
        </ul>
        <p className="mt-3 text-sm leading-6">
          This screen does not use sample records or claim that these operations
          are available.
        </p>
      </section>

      <section
        aria-labelledby="records-heading"
        className="space-y-4 rounded-xl bg-white p-5 shadow-sm"
      >
        <div className="flex flex-col gap-4 lg:flex-row lg:items-end lg:justify-between">
          <div>
            <h2
              className="text-lg font-semibold text-sv-ink"
              id="records-heading"
            >
              {tableTitle}
            </h2>
            <p className="mt-1 text-sm text-sv-muted">{tableDescription}</p>
          </div>
          <label className="w-full lg:max-w-sm">
            <span className="sr-only">{searchPlaceholder}</span>
            <input
              aria-describedby={noticeId}
              className="min-h-10 w-full rounded-lg border-0 bg-sv-canvas px-3 py-2 text-sm text-sv-muted"
              disabled
              placeholder={searchPlaceholder}
              type="search"
            />
          </label>
        </div>

        <div
          aria-label={`Filter ${title}`}
          className="flex flex-wrap gap-2"
          role="group"
        >
          {filters.map((filter, index) => (
            <button
              aria-describedby={noticeId}
              aria-pressed={index === 0}
              className={`rounded-md px-3 py-2 text-sm font-medium disabled:cursor-not-allowed disabled:opacity-60 ${
                index === 0
                  ? "bg-sv-navy text-white"
                  : "bg-sv-canvas text-sv-muted"
              }`}
              disabled
              key={filter}
              type="button"
            >
              {filter}
            </button>
          ))}
        </div>

        <div className="overflow-x-auto rounded-lg">
          <table className="w-full border-collapse text-left text-sm">
            <caption className="sr-only">{tableTitle}</caption>
            <thead className="bg-sv-canvas text-xs uppercase text-sv-muted">
              <tr>
                {columns.map((column) => (
                  <th
                    className="whitespace-nowrap px-4 py-3 font-semibold"
                    key={column}
                    scope="col"
                  >
                    {column}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              <tr>
                <td className="px-4 py-10 text-center" colSpan={columns.length}>
                  <p className="font-medium text-sv-ink">{emptyTitle}</p>
                  <p className="mx-auto mt-2 max-w-2xl text-sm leading-6 text-sv-muted">
                    {emptyDescription}
                  </p>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </section>
  );
}
