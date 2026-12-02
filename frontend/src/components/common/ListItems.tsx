"use client";

import { ReactNode } from "react";
import { Button } from "@/components/common/Button";
import { useDictionary } from "@/lib/i18n/I18nProvider";
import type { Pagination } from "@/types/pagination";

export interface ListItemAction {
  label: string;
  /** Accessible name when the visible label is not enough (e.g. "+" or "-"). */
  ariaLabel?: string;
  onClick: () => void;
  loading?: boolean;
}

export interface ListItemColumn<T> {
  label: string;
  render: (item: T) => ReactNode;
  /**
   * Keep the value on one line and cut it with an ellipsis (a long description, the last message
   * of a conversation). When `render` gives a string, the whole text is the tooltip of the value.
   */
  truncate?: boolean;
}

interface ListItemsProps<T> {
  /**
   * Where the action buttons sit on a wide screen: `side` (default) puts them to the right of the
   * fields, `below` puts them under the fields, aligned to the right. Use `below` for an item with
   * many actions, so that they do not take the width that the fields need.
   */
  actionsPlacement?: "side" | "below";
  items: T[];
  getKey: (item: T) => string;
  columns: ListItemColumn<T>[];
  getActions: (item: T) => ListItemAction[];
  /** Optional border classes of an item's card (default: thin neutral border). */
  getItemBorder?: (item: T) => string;
  emptyMessage?: string;
  /** Backend pagination info. "Previous"/"Next" are shown only when there is a page to go to. */
  pagination?: Pagination | null;
  onPrevious?: () => void;
  onNext?: () => void;
  /** Disables the navigation buttons (e.g. while a page is loading). */
  paginationLoading?: boolean;
}

/**
 * Generic list renderer: one card per item. On desktop each column label sits
 * above its value and the action buttons are on the right; on mobile the
 * fields are stacked vertically as "Label: value" lines, with the actions below.
 * Reusable across any "list + per-item actions" page (countries, operators, etc.).
 */
export function ListItems<T>({
  actionsPlacement = "side",
  items,
  getKey,
  columns,
  getActions,
  getItemBorder,
  emptyMessage,
  pagination,
  onPrevious,
  onNext,
  paginationLoading = false,
}: ListItemsProps<T>) {
  const dictionary = useDictionary();
  const showPrevious = Boolean(pagination?.has_previous && onPrevious);
  const showNext = Boolean(pagination?.has_next && onNext);

  const navigation = (showPrevious || showNext) && (
    <div className="flex items-center justify-between gap-2">
      <div>
        {showPrevious && (
          <Button type="button" variant="text" disabled={paginationLoading} onClick={onPrevious}>
            {dictionary.common.previous}
          </Button>
        )}
      </div>
      <div>
        {showNext && (
          <Button type="button" variant="text" disabled={paginationLoading} onClick={onNext}>
            {dictionary.common.next}
          </Button>
        )}
      </div>
    </div>
  );

  if (items.length === 0) {
    return (
      <div className="flex flex-col gap-2">
        <p className="text-caption text-neutral-500">{emptyMessage ?? dictionary.common.emptyList}</p>
        {navigation}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      {items.map((item) => (
        <div
          key={getKey(item)}
          className={`flex flex-col gap-3 rounded-lg bg-white px-4 py-3 shadow-sm ${
            actionsPlacement === "side" ? "md:flex-row md:items-center md:justify-between md:gap-4" : ""
          } ${getItemBorder?.(item) ?? "border border-neutral-200"}`}
        >
          <dl
            style={{ "--cols": columns.length } as React.CSSProperties}
            className="grid min-w-0 flex-1 gap-1 text-body text-secondary md:gap-x-4 md:[grid-template-columns:repeat(var(--cols),minmax(0,1fr))]"
          >
            {columns.map((column) => {
              const value = column.render(item);
              return (
                <div key={column.label} className="flex min-w-0 gap-1 md:flex-col md:gap-0">
                  <dt className="shrink-0 font-bold">
                    {column.label}
                    <span className="md:hidden">:</span>
                  </dt>
                  <dd
                    className={`min-w-0 font-normal ${column.truncate ? "truncate" : "break-words"}`}
                    title={column.truncate && typeof value === "string" ? value : undefined}
                  >
                    {value}
                  </dd>
                </div>
              );
            })}
          </dl>

          <div
            className={`flex flex-wrap gap-2 ${
              actionsPlacement === "side" ? "md:shrink-0" : "md:justify-end"
            }`}
          >
            {getActions(item).map((action) => (
              <Button
                key={action.label}
                type="button"
                variant="action"
                aria-label={action.ariaLabel}
                loading={action.loading}
                onClick={action.onClick}
              >
                {action.label}
              </Button>
            ))}
          </div>
        </div>
      ))}
      {navigation}
    </div>
  );
}
