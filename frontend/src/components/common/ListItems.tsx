"use client";

import { ReactNode } from "react";
import { Button } from "@/components/common/Button";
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
}

interface ListItemsProps<T> {
  items: T[];
  getKey: (item: T) => string;
  columns: ListItemColumn<T>[];
  getActions: (item: T) => ListItemAction[];
  /** Optional border classes of an item's card (default: thin neutral border). */
  getItemBorder?: (item: T) => string;
  emptyMessage?: string;
  /** Backend pagination info. "Anterior"/"Seguinte" are shown only when there is a page to go to. */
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
  items,
  getKey,
  columns,
  getActions,
  getItemBorder,
  emptyMessage = "Nenhum item encontrado.",
  pagination,
  onPrevious,
  onNext,
  paginationLoading = false,
}: ListItemsProps<T>) {
  const showPrevious = Boolean(pagination?.has_previous && onPrevious);
  const showNext = Boolean(pagination?.has_next && onNext);

  const navigation = (showPrevious || showNext) && (
    <div className="flex items-center justify-between gap-2">
      <div>
        {showPrevious && (
          <Button type="button" variant="text" disabled={paginationLoading} onClick={onPrevious}>
            Anterior
          </Button>
        )}
      </div>
      <div>
        {showNext && (
          <Button type="button" variant="text" disabled={paginationLoading} onClick={onNext}>
            Seguinte
          </Button>
        )}
      </div>
    </div>
  );

  if (items.length === 0) {
    return (
      <div className="flex flex-col gap-2">
        <p className="text-sm text-neutral-500">{emptyMessage}</p>
        {navigation}
      </div>
    );
  }

  return (
    <div className="flex flex-col gap-2">
      {items.map((item) => (
        <div
          key={getKey(item)}
          className={`flex flex-col gap-3 rounded-lg bg-white px-4 py-3 shadow-sm md:flex-row md:items-center md:justify-between md:gap-4 ${
            getItemBorder?.(item) ?? "border border-neutral-200"
          }`}
        >
          <dl
            style={{ "--cols": columns.length } as React.CSSProperties}
            className="grid min-w-0 flex-1 gap-1 text-body text-secondary md:gap-x-4 md:[grid-template-columns:repeat(var(--cols),minmax(0,1fr))]"
          >
            {columns.map((column) => (
              <div key={column.label} className="flex min-w-0 gap-1 md:flex-col md:gap-0">
                <dt className="shrink-0 font-bold">
                  {column.label}
                  <span className="md:hidden">:</span>
                </dt>
                <dd className="min-w-0 break-words font-normal">{column.render(item)}</dd>
              </div>
            ))}
          </dl>

          <div className="flex flex-wrap gap-2 md:shrink-0">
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
