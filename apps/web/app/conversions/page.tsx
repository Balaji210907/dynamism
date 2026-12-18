import { redirect } from "next/navigation";

export default function LegacyConversionsPage() {
  redirect("/transformations/new?mode=convert");
}
