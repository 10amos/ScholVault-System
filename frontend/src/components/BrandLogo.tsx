import Link from "next/link";

type BrandIconProps = {
  className?: string;
  size?: "small" | "medium";
};

export function BrandIcon({
  className = "",
  size = "medium",
}: BrandIconProps) {
  const sizeClass =
    size === "small" ? "h-10 w-9" : "h-12 w-10";

  return (
    <svg
      aria-hidden="true"
      className={`shrink-0 ${sizeClass} ${className}`}
      fill="none"
      viewBox="0 0 48 56"
    >
      <path d="M24 3H7v23c0 12 7.9 21.3 17 27V3Z" fill="#102B50" />
      <path d="M24 3h17v23c0 12-7.9 21.3-17 27V3Z" fill="#2455E8" />
      <path
        d="M14 17.5c2.8-.9 5.7-.5 8.5 1.1v15.3c-2.8-1.6-5.7-2-8.5-1.1V17.5Z"
        fill="#fff"
      />
      <path
        d="M25.5 18.6c2.8-1.6 5.7-2 8.5-1.1v15.3c-2.8-.9-5.7-.5-8.5 1.1V18.6Z"
        fill="#DCE8FF"
      />
      <path d="M23 18.3h2v15.8h-2z" fill="#fff" />
      <path
        d="m24 37 4.5 4.5L24 46l-4.5-4.5L24 37Z"
        fill="#A7F3E2"
      />
      <circle cx="24" cy="41.5" r="1.2" fill="#00796F" />
    </svg>
  );
}

export function BrandLogo({
  className = "",
  size = "small",
  tagline = "School finance & fee automation",
  tone = "dark",
}: {
  className?: string;
  size?: "small" | "medium";
  tagline?: string;
  tone?: "dark" | "light";
}) {
  const primaryText = tone === "light" ? "text-white" : "text-[#102B50]";
  const secondaryText = tone === "light" ? "text-blue-300" : "text-[#2455E8]";
  const taglineText = tone === "light" ? "text-blue-200" : "text-slate-600";
  const wordmarkSize = size === "small" ? "text-xl" : "text-2xl";

  return (
    <Link
      aria-label="ScholVault home"
      className={`inline-flex items-center gap-2.5 ${className}`}
      href="/"
    >
      <BrandIcon size={size} />
      <span className="flex min-w-0 flex-col">
        <span
          className={`${wordmarkSize} leading-none font-extrabold tracking-tight`}
        >
          <span className={primaryText}>Schol</span>
          <span className={secondaryText}>Vault</span>
        </span>
        {tagline && (
          <span
            className={`mt-1 whitespace-nowrap text-[9px] leading-3 font-semibold tracking-[0.16em] uppercase ${taglineText}`}
          >
            {tagline}
          </span>
        )}
      </span>
    </Link>
  );
}
