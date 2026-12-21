type PagePlaceholderProps = {
  description: string;
  title: string;
};

export function PagePlaceholder({ description, title }: PagePlaceholderProps) {
  return (
    <section className="space-y-3">
      <p className="text-sm font-semibold uppercase tracking-wide text-blue-700">
        ScholVault
      </p>
      <h1 className="text-3xl font-semibold tracking-tight text-slate-950">
        {title}
      </h1>
      <p className="max-w-2xl text-slate-600">{description}</p>
      <p className="text-sm text-slate-500">
        This development placeholder will be expanded in a future product phase.
      </p>
    </section>
  );
}
