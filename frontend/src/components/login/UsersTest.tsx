"use client";

import { useEffect, useRef, useState } from "react";
import { Button } from "@/components/common/Button";
import { TEST_USERS } from "@/helpers/testUsers";
import { useDictionary } from "@/lib/i18n/I18nProvider";

const IS_DEV = process.env.NODE_ENV !== "production";

interface UsersTestProps {
  onSelect: (email: string, password: string) => void;
}

/**
 * Development-only "Test users" trigger + dropdown dialog listing seeded
 * test users for quick login autofill.
 *
 * This component is self-contained (button + floating panel) and is meant
 * to be rendered OUTSIDE the login form's container, e.g. below the login
 * card on the page. It renders nothing in production builds.
 */
export function UsersTest({ onSelect }: UsersTestProps) {
  const title = useDictionary().auth.testUsers.title;
  const [open, setOpen] = useState(false);
  const containerRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (!open) return;

    function handleClickOutside(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false);
      }
    }

    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [open]);

  if (!IS_DEV) {
    return null;
  }

  return (
    <div ref={containerRef} className="relative inline-block">
      <Button type="button" variant="action" onClick={() => setOpen((prev) => !prev)}>
        {title}
      </Button>

      {open && (
        <div
          role="dialog"
          aria-label={title}
          className="absolute left-1/2 top-full z-50 mt-2 max-h-60 w-64 -translate-x-1/2 overflow-y-auto overscroll-contain rounded-lg border border-neutral-200 bg-white p-2 shadow-lg"
        >
          <div className="flex flex-col gap-1">
            {TEST_USERS.map((user) => (
              <button
                key={user.email}
                type="button"
                onClick={() => {
                  onSelect(user.email, user.password);
                  setOpen(false);
                }}
                className="flex flex-col items-start gap-0.5 rounded-md px-2 py-1.5 text-left transition-colors hover:bg-neutral-100"
              >
                <span className="text-caption text-secondary">
                  {user.name} - {user.role}
                </span>
                <span className="text-caption text-neutral-500">{user.email}</span>
              </button>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
