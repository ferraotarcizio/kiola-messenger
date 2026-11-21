"use client";

import { Suspense } from "react";
import { useParams } from "next/navigation";
import { Messages } from "@/components/groups/Messages";

function GroupMessages() {
  const { groupId } = useParams<{ groupId: string }>();
  return <Messages groupId={groupId} />;
}

/** Route for a group's sent messages ("Mensagens" button of the group list). */
export default function GroupMessagesPage() {
  return (
    <Suspense fallback={null}>
      <GroupMessages />
    </Suspense>
  );
}
