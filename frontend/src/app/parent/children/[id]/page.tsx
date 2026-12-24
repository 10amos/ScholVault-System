import { StudentProfile } from "@/features/management/StudentProfile";

export const instant = false;

export default async function ParentChildPage({
  params,
}: {
  params: Promise<{ id: string }>;
}) {
  const { id } = await params;
  return <StudentProfile studentId={id} />;
}
