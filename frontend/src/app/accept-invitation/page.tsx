import { Suspense } from "react";

import { InvitationAcceptForm } from "@/features/authentication/components/InvitationAcceptForm";

export default function AcceptInvitationPage({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  return (
    <Suspense fallback={<p role="status">Loading invitation...</p>}>
      <InvitationPageContent searchParams={searchParams} />
    </Suspense>
  );
}

async function InvitationPageContent({
  searchParams,
}: {
  searchParams: Promise<{ token?: string }>;
}) {
  const { token } = await searchParams;
  return <InvitationAcceptForm token={token ?? ""} />;
}
