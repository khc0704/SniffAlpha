"use client";

import clsx from "clsx";
import { useEffect, useId, useRef, useState } from "react";
import { errorMessage } from "@/lib/api";
import { useAddWatch, useInstrumentSearch } from "@/lib/queries";
import { useToast } from "@/components/ui/toast";

function useDebounced<T>(value: T, ms: number): T {
  const [v, setV] = useState(value);
  useEffect(() => {
    const id = window.setTimeout(() => setV(value), ms);
    return () => window.clearTimeout(id);
  }, [value, ms]);
  return v;
}

/** Search `/api/instruments?q=` and add to the watchlist. Keyboard: ↑ ↓ Enter Esc. */
export function InstrumentSearch({ watched }: { watched: Set<string> }) {
  const [q, setQ] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  const term = useDebounced(q, 200);
  const search = useInstrumentSearch(term);
  const add = useAddWatch();
  const toast = useToast();
  const listId = useId();
  const boxRef = useRef<HTMLDivElement>(null);

  const results = search.data ?? [];

  useEffect(() => {
    function onDoc(e: MouseEvent) {
      if (boxRef.current && !boxRef.current.contains(e.target as Node)) setOpen(false);
    }
    document.addEventListener("mousedown", onDoc);
    return () => document.removeEventListener("mousedown", onDoc);
  }, []);

  function choose(symbol: string) {
    if (watched.has(symbol)) {
      toast.push({ kind: "info", title: `${symbol} 已在觀察清單` });
      return;
    }
    add.mutate(symbol, {
      onSuccess: () => {
        toast.push({ kind: "success", title: `已加入 ${symbol}` });
        setQ("");
        setOpen(false);
      },
      onError: (err) => toast.push({ kind: "error", title: `無法加入 ${symbol}`, body: errorMessage(err) }),
    });
  }

  const showList = open && q.trim().length > 0;

  return (
    <div ref={boxRef} className="relative w-full md:w-[280px]">
      <label htmlFor={`${listId}-input`} className="sr-only">
        搜尋交易對並加入觀察清單
      </label>
      <span className="t-data-sm pointer-events-none absolute top-1/2 left-md -translate-y-1/2 text-primary-dim" aria-hidden>
        &gt;_
      </span>
      <input
        id={`${listId}-input`}
        className="input pl-[36px]"
        placeholder="ADD SYMBOL… 例如 DOGE"
        value={q}
        autoComplete="off"
        spellCheck={false}
        role="combobox"
        aria-expanded={showList}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={showList && results[active] ? `${listId}-${results[active].symbol}` : undefined}
        onChange={(e) => {
          setQ(e.target.value.toUpperCase());
          setOpen(true);
          setActive(0);
        }}
        onFocus={() => setOpen(true)}
        onKeyDown={(e) => {
          if (e.key === "ArrowDown") {
            e.preventDefault();
            setActive((a) => Math.min(a + 1, Math.max(results.length - 1, 0)));
          } else if (e.key === "ArrowUp") {
            e.preventDefault();
            setActive((a) => Math.max(a - 1, 0));
          } else if (e.key === "Enter" && results[active]) {
            e.preventDefault();
            choose(results[active].symbol);
          } else if (e.key === "Escape") {
            setOpen(false);
          }
        }}
      />
      {showList && (
        <ul
          id={listId}
          role="listbox"
          className="absolute top-[calc(100%+4px)] right-0 left-0 z-40 max-h-[320px] overflow-auto rounded-sm border border-hairline-strong bg-surface-3 py-xs shadow-[var(--shadow-level-3)]"
        >
          {search.isFetching && results.length === 0 && (
            <li className="t-data-sm px-md py-sm text-ink-muted">SEARCHING…</li>
          )}
          {search.isError && <li className="t-body-sm px-md py-sm text-semantic-danger">{errorMessage(search.error)}</li>}
          {!search.isFetching && !search.isError && results.length === 0 && term === q && (
            <li className="t-body-sm px-md py-sm text-ink-muted">找不到符合的交易對</li>
          )}
          {results.map((r, i) => {
            const inList = watched.has(r.symbol);
            return (
              <li
                key={r.symbol}
                id={`${listId}-${r.symbol}`}
                role="option"
                aria-selected={i === active}
                className={clsx(
                  "t-data flex cursor-pointer items-center justify-between gap-md px-md py-sm",
                  i === active ? "bg-surface-2 text-primary" : "text-ink",
                )}
                onMouseEnter={() => setActive(i)}
                onMouseDown={(e) => {
                  e.preventDefault();
                  choose(r.symbol);
                }}
              >
                <span>
                  {r.symbol}
                  <span className="t-data-sm ml-sm text-ink-muted">{r.base}/{r.quote}</span>
                </span>
                <span className="t-data-sm text-ink-muted">{inList ? "[WATCHING]" : add.isPending ? "…" : "+ ADD"}</span>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
