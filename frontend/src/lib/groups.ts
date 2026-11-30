import { listGroups } from "@/lib/api/messaging";
import type { Group } from "@/types/messaging";

const GROUPS_PAGE_SIZE = 100;

/**
 * Loads every active group of the institution (all pages), for dropdowns that need the full
 * list. Returns an error message on failure.
 */
export async function loadActiveGroups(): Promise<
  { groups: Group[] } | { error: string }
> {
  const groups: Group[] = [];
  for (let page = 1; ; page += 1) {
    const result = await listGroups(page, "active", GROUPS_PAGE_SIZE);
    if (!result.success) return { error: result.message };
    groups.push(...(result.data ?? []));
    if (!result.pagination?.has_next) return { groups };
  }
}
