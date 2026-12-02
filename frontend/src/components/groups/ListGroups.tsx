"use client";

import { useCallback, useEffect, useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { AlertCircle } from "lucide-react";
import { Confirmation } from "@/components/common/Confirmation";
import {
  ListItems,
  type ListItemAction,
  type ListItemColumn,
} from "@/components/common/ListItems";
import { Snackbar, type SnackbarType } from "@/components/common/Snackbar";
import { CreateGroup } from "@/components/groups/CreateGroup";
import { deactivateGroup, listGroups, reactivateGroup } from "@/lib/api/messaging";
import { LIST_PAGE_WIDTH } from "@/lib/layout";
import type { Group } from "@/types/messaging";
import type { Pagination } from "@/types/pagination";
import { useDictionary, useLocalePath } from "@/lib/i18n/I18nProvider";

/** Paginated list of groups with per-group actions. */
export function ListGroups() {
  const router = useRouter();
  const localePath = useLocalePath();
  const dictionary = useDictionary();
  const [groups, setGroups] = useState<Group[]>([]);
  const [page, setPage] = useState(1);
  const [reloadKey, setReloadKey] = useState(0);
  const [pagination, setPagination] = useState<Pagination | null>(null);
  const [pageLoading, setPageLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [loadingId, setLoadingId] = useState<string | null>(null);
  const [pendingGroup, setPendingGroup] = useState<Group | null>(null);
  const [editingGroup, setEditingGroup] = useState<Group | null>(null);
  const [snackbar, setSnackbar] = useState<{ type: SnackbarType; message: string } | null>(null);
  const closeSnackbar = useCallback(() => setSnackbar(null), []);

  const columns = useMemo<ListItemColumn<Group>[]>(
    () => [
      { label: dictionary.common.name, render: (g) => g.name },
      { label: dictionary.common.description, render: (g) => g.description ?? "-", truncate: true },
      { label: dictionary.groups.members, render: (g) => g.member_count ?? 0 },
      {
        label: dictionary.common.status,
        render: (g) => (g.status === "active" ? dictionary.common.active : dictionary.common.inactive),
      },
    ],
    [dictionary],
  );

  useEffect(() => {
    let cancelled = false;

    async function load() {
      setPageLoading(true);
      setError(null);
      try {
        const result = await listGroups(page);
        if (cancelled) return;

        if (result.success) {
          setGroups(result.data ?? []);
          setPagination(result.pagination);
        } else {
          setError(result.message);
        }
      } catch (err) {
        if (cancelled) return;
        setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
      } finally {
        if (!cancelled) setPageLoading(false);
      }
    }
    load();

    return () => {
      cancelled = true;
    };
  }, [page, reloadKey, dictionary]);

  /** Replaces one group in the list, keeping its member count (not part of the update responses). */
  function applyGroup(updated: Group) {
    setGroups((prev) =>
      prev.map((g) =>
        g.id === updated.id ? { ...updated, member_count: updated.member_count ?? g.member_count } : g,
      ),
    );
  }

  async function handleToggle(group: Group) {
    setLoadingId(group.id);
    setError(null);
    try {
      const result =
        group.status === "active" ? await deactivateGroup(group.id) : await reactivateGroup(group.id);

      if (result.success && result.data) {
        applyGroup(result.data);
        setSnackbar({ type: "success", message: result.message });
      } else {
        setError(result.message);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : dictionary.common.errors.unexpected);
    } finally {
      setLoadingId(null);
    }
  }

  async function handleConfirm() {
    if (!pendingGroup) return;
    await handleToggle(pendingGroup);
    setPendingGroup(null);
  }

  function getActions(group: Group): ListItemAction[] {
    return [
      {
        label: dictionary.groups.messages,
        onClick: () => router.push(localePath(`/dashboard/groups/${group.id}/messages`)),
      },
      {
        label: dictionary.groups.contacts,
        onClick: () => router.push(localePath(`/dashboard/groups/${group.id}/contacts`)),
      },
      { label: dictionary.common.edit, onClick: () => setEditingGroup(group) },
      group.status === "active"
        ? {
            label: dictionary.common.deactivate,
            onClick: () => setPendingGroup(group),
            loading: loadingId === group.id,
          }
        : {
            label: dictionary.common.activate,
            onClick: () => handleToggle(group),
            loading: loadingId === group.id,
          },
    ];
  }

  return (
    <div className={`flex ${LIST_PAGE_WIDTH} flex-col gap-5`}>
      <h1 className="text-title text-secondary">{dictionary.groups.title}</h1>

      {error && (
        <div className="flex items-start gap-2 rounded-lg bg-error/10 px-3 py-2 text-body text-error">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
          <span>{error}</span>
        </div>
      )}

      <ListItems
        actionsPlacement="below"
        items={groups}
        getKey={(group) => group.id}
        columns={columns}
        getActions={getActions}
        emptyMessage={pageLoading ? dictionary.common.loading : dictionary.groups.empty}
        pagination={pagination}
        paginationLoading={pageLoading}
        onPrevious={() => setPage((p) => p - 1)}
        onNext={() => setPage((p) => p + 1)}
      />

      <Confirmation
        open={pendingGroup !== null}
        text={dictionary.groups.confirmDeactivate}
        onConfirm={handleConfirm}
        onCancel={() => setPendingGroup(null)}
        loading={pendingGroup !== null && loadingId === pendingGroup.id}
      />

      {editingGroup && (
        <CreateGroup
          key={editingGroup.id}
          group={editingGroup}
          onClose={() => setEditingGroup(null)}
          onDone={() => {
            // Reload the page: the member count may have changed with the contacts.
            setReloadKey((key) => key + 1);
            setEditingGroup(null);
            setSnackbar({ type: "success", message: dictionary.groups.updated });
          }}
        />
      )}

      <Snackbar
        open={snackbar !== null}
        message={snackbar?.message ?? ""}
        type={snackbar?.type ?? "success"}
        onClose={closeSnackbar}
      />
    </div>
  );
}
