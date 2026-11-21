"use client";

import { Suspense } from "react";
import { useParams } from "next/navigation";
import { ListContacts } from "@/components/contacts/ListContacts";

function GroupContacts() {
  const { groupId } = useParams<{ groupId: string }>();
  return <ListContacts groupId={groupId} />;
}

/** Route for a group's members ("Contactos" button of the group list). */
export default function GroupContactsPage() {
  return (
    <Suspense fallback={null}>
      <GroupContacts />
    </Suspense>
  );
}
