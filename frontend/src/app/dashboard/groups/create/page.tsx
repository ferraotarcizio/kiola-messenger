"use client";

import { useRouter } from "next/navigation";
import { CreateGroup } from "@/components/groups/CreateGroup";

/**
 * Route for "Grupos → Criar". The form is a dialog: the X button closes it, going to the
 * dashboard, and a successful creation closes it the same way.
 */
export default function CreateGroupPage() {
  const router = useRouter();

  return (
    <CreateGroup
      onClose={() => router.push("/dashboard")}
      onDone={() => router.push("/dashboard")}
    />
  );
}
