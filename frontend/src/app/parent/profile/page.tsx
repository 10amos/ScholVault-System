import { RecordDetail } from "@/features/management/RecordDetail";

export default function ParentProfilePage() {
  return <RecordDetail endpoint="/auth/me/" title="My profile" />;
}
