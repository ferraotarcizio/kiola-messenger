"use client";

import { useEffect, useState } from "react";
import { useDictionary } from "@/lib/i18n/I18nProvider";

const TYPING_SPEED_MS = 55;
const HOLD_DURATION_MS = 6000;

/**
 * Brand/value-proposition panel. The headline types into view, stays fully visible
 * for 6 seconds, then clears and types again — looping indefinitely.
 */
export function LoginSideBar() {
  const phrase = useDictionary().auth.login.phrase;
  const [typedText, setTypedText] = useState("");
  const [isTyping, setIsTyping] = useState(true);
  const [cycleKey, setCycleKey] = useState(0);

  // The initial state already matches a fresh cycle; restarts reset it in the hold timeout below.
  useEffect(() => {
    let charIndex = 0;

    const typingInterval = setInterval(() => {
      charIndex += 1;
      setTypedText(phrase.slice(0, charIndex));

      if (charIndex >= phrase.length) {
        clearInterval(typingInterval);
        setIsTyping(false);
      }
    }, TYPING_SPEED_MS);

    return () => clearInterval(typingInterval);
  }, [cycleKey, phrase]);

  useEffect(() => {
    if (isTyping) return;

    const holdTimeout = setTimeout(() => {
      // Clear the headline and restart typing in the same batch as the cycle change.
      setTypedText("");
      setIsTyping(true);
      setCycleKey((current) => current + 1);
    }, HOLD_DURATION_MS);

    return () => clearTimeout(holdTimeout);
  }, [isTyping]);

  return (
    <div className="flex w-full items-center justify-center rounded-2xl border border-neutral-200 bg-neutral-100 px-6 py-5">
      <p className="text-center text-body text-neutral-500">
        {typedText}
        {isTyping && <span className="animate-pulse">|</span>}
      </p>
    </div>
  );
}
