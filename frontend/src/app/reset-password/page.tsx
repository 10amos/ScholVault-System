import { Suspense } from "react";

import { PasswordResetForm } from "@/features/authentication/components/PasswordResetForm";

export default function ResetPasswordPage({
  searchParams,
}: {
  searchParams: Promise<{ uid?: string; token?: string }>;
}) {
  return (
    <Suspense fallback={<p role="status">Loading password reset form...</p>}>
      <ResetPasswordPageContent searchParams={searchParams} />
    </Suspense>
  );
}

async function ResetPasswordPageContent({
  searchParams,
}: {
  searchParams: Promise<{ uid?: string; token?: string }>;
}) {
  const { uid, token } = await searchParams;
  return <PasswordResetForm uid={uid ?? ""} token={token ?? ""} />;
}
