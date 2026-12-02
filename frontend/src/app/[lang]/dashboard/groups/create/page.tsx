"use client";

import { useRouter } from "next/navigation";
import { CreateGroup } from "@/components/groups/CreateGroup";
import { useLocalePath } from "@/lib/i18n/I18nProvider";

/**
 * Route for "Messages > Create group". The form is a dialog: the X button closes it, going to the
 * dashboard, and a successful creation closes it the same way.
 */
export default function CreateGroupPage() {
  const router = useRouter();
  const localePath = useLocalePath();

  return (
    <CreateGroup
      onClose={() => router.push(localePath("/dashboard"))}
      onDone={() => router.push(localePath("/dashboard"))}
    />
  );
}
