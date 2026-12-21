import { Suspense } from "react";

import { VerifyEmailForm } from "@/features/authentication/components/VerifyEmailForm";

export default function VerifyEmailPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  return (
    <Suspense fallback={<p role="status">Loading verification...</p>}>
      <VerifyEmailPageContent searchParams={searchParams} />
    </Suspense>
  );
}

async function VerifyEmailPageContent({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;
  return <VerifyEmailForm token={token ?? ""} />;
}
