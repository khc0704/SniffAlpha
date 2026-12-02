"use client";

import clsx from "clsx";
import { useState, type ReactNode } from "react";

export function FlashCell({
  value,
  children,
  className,
  ariaLabel,
}: {
  value: number | null | undefined;
  children: ReactNode;
  className?: string;
  ariaLabel?: string;
}) {
  const [prev, setPrev] = useState(value);
  const [flash, setFlash] = useState<{ dir: "up" | "down" | null; n: number }>({ dir: null, n: 0 });

  if (value !== prev) {
    setPrev(value);
    if (typeof prev === "number" && typeof value === "number" && value !== prev) {
      setFlash((f) => ({ dir: value > prev ? "up" : "down", n: f.n + 1 }));
    }
  }

  return (
    <td className={clsx("num relative", className)} aria-label={ariaLabel}>
      {flash.dir && (
        <span key={flash.n} className={clsx("pointer-events-none absolute inset-0", `flash-${flash.dir}`)} aria-hidden />
      )}
      <span className="relative">{children}</span>
    </td>
  );
}
