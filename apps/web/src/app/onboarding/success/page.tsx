import { requireStudent } from "@/lib/require-student";
import SuccessClient from "./SuccessClient";

// Requires login for the same reason checkout does — polling billing
// status needs to know which student's status to check.
export default async function PurchaseSuccessPage() {
  const { accessToken } = await requireStudent();
  return <SuccessClient accessToken={accessToken} />;
}
