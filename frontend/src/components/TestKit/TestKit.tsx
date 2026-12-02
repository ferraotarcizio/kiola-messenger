"use client";

import { useEffect, useState } from "react";
import { AlertCircle } from "lucide-react";
import { Button } from "@/components/common/Button";
import { Messages } from "@/components/groups/Messages";
import { Phones } from "@/components/TestKit/Phones";
import { ensureTestKit } from "@/lib/api/messaging";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { TestKit as TestKitData } from "@/types/messaging";

type KitGroup = "test" | "test2";

/** Test page: the operator view of a Test Kit group next to up to three virtual phones. */
export function TestKit() {
  const dictionary = useDictionary();
  const [kit, setKit] = useState<TestKitData | null>(null);
  const [error, setError] = useState<string | null>(null);
  // Incremented by "Try again" to run the ensure call again.
  const [attempt, setAttempt] = useState(0);
  const [selectedGroup, setSelectedGroup] = useState<KitGroup>("test");

  // Prepares the Test Kit (idempotent on the backend). The call is deferred out of the effect body,
  // and a cleanup flag drops the response if the component unmounts or a retry supersedes it.
  useEffect(() => {
    let cancelled = false;
    const timer = setTimeout(() => {
      ensureTestKit()
        .then((result) => {
          if (cancelled) return;
          if (result.success && result.data) setKit(result.data);
          else setError(result.message);
        })
        .catch((err) => {
          if (!cancelled) setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
        });
    }, 0);
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
  }, [attempt, dictionary]);

  function retry() {
    setError(null);
    setAttempt((value) => value + 1);
  }

  if (error) {
    return (
      <div className="flex w-full max-w-3xl flex-col items-start gap-3">
        <div className="flex w-full items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
        <Button type="button" variant="text" onClick={retry}>
          {dictionary.common.retry}
        </Button>
      </div>
    );
  }

  if (!kit) {
    return <p className="text-body text-neutral-500">{dictionary.testKit.preparing}</p>;
  }

  const groupId = selectedGroup === "test" ? kit.group_test_id : kit.group_test_2_id;

  return (
    <div className="flex w-full flex-col gap-5">
      <div className="flex gap-2" role="group" aria-label={dictionary.testKit.groupLabel}>
        <Button
          type="button"
          variant={selectedGroup === "test" ? "primary" : "action"}
          aria-pressed={selectedGroup === "test"}
          onClick={() => setSelectedGroup("test")}
        >
          {dictionary.testKit.group1}
        </Button>
        <Button
          type="button"
          variant={selectedGroup === "test2" ? "primary" : "action"}
          aria-pressed={selectedGroup === "test2"}
          onClick={() => setSelectedGroup("test2")}
        >
          {dictionary.testKit.group2}
        </Button>
      </div>

      {/* Side by side only from xl, where there is room for the two-column phones grid. Below that, the grid sits under the operator view. */}
      <div className="flex flex-col gap-6 xl:flex-row xl:items-start">
        {/* Operator view. Messages caps itself at max-w-3xl and stays left-aligned in the free space. */}
        <div className="min-w-0 flex-1">
          {/* The key resets the operator view when the selector changes. */}
          <Messages key={groupId} groupId={groupId} />
        </div>
        {/* Phones side: wide enough for two 20rem phones and the gap between them. */}
        <div className="w-full xl:w-[44rem] xl:shrink-0">
          <Phones devices={kit.devices} />
        </div>
      </div>
    </div>
  );
}
