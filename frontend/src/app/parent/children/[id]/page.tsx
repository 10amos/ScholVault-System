import { RecordDetail } from "@/features/management/RecordDetail";

export default async function ParentChildPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <RecordDetail endpoint={`/students/${id}/`} title="Student profile" />;
}
