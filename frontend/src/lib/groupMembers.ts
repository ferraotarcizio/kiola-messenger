import {
  addGroupMembers,
  listGroupMembers,
  removeGroupMember,
} from "@/lib/api/messaging";

const MEMBERS_PAGE_SIZE = 100;

/** Loads the ids of the active members of a group (all pages). Returns an error message on failure. */
export async function loadActiveMemberIds(
  groupId: string,
): Promise<{ ids: Set<string> } | { error: string }> {
  const ids = new Set<string>();
  for (let page = 1; ; page += 1) {
    const result = await listGroupMembers(groupId, page, MEMBERS_PAGE_SIZE);
    if (!result.success) return { error: result.message };
    for (const member of result.data ?? []) {
      if (member.is_active) ids.add(member.contact.id);
    }
    if (!result.pagination?.has_next) return { ids };
  }
}

/**
 * Makes the group's members equal to `selected`: adds the new contacts, then removes the
 * unselected ones. `known` is the membership the server already has. Returns the membership
 * known after the call (also on failure, so a retry only does the missing work) and an
 * error message when a step failed.
 */
export async function applyMemberChanges(
  groupId: string,
  known: ReadonlySet<string>,
  selected: ReadonlySet<string>,
): Promise<{ known: Set<string>; error: string | null }> {
  const current = new Set(known);

  const toAdd = [...selected].filter((id) => !current.has(id));
  if (toAdd.length > 0) {
    const added = await addGroupMembers(groupId, toAdd);
    if (!added.success) return { known: current, error: added.message };
    toAdd.forEach((id) => current.add(id));
  }

  for (const id of [...current].filter((memberId) => !selected.has(memberId))) {
    const removed = await removeGroupMember(groupId, id);
    if (!removed.success) return { known: current, error: removed.message };
    current.delete(id);
  }

  return { known: current, error: null };
}
