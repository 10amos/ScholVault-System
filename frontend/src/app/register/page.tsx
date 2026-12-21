import { Suspense } from "react";

import { ParentRegistrationForm } from "@/features/authentication/components/ParentRegistrationForm";

export default function RegisterPage({
  searchParams,
}: {
  searchParams: Promise<{ reference?: string }>;
}) {
  return (
    <Suspense fallback={<p role="status">Loading registration form...</p>}>
      <RegisterPageContent searchParams={searchParams} />
    </Suspense>
  );
}

async function RegisterPageContent({
  searchParams,
}: {
  searchParams: Promise<{ reference?: string }>;
}) {
  const { reference } = await searchParams;
  return <ParentRegistrationForm reference={reference ?? ""} />;
}
