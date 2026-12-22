import { RecordDetail } from "@/features/management/RecordDetail";

export default async function ParentDetailPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <RecordDetail endpoint={`/parents/${id}/`} title="Parent profile" />;
}
