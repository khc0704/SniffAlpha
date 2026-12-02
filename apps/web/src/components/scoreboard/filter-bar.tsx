"use client";

import clsx from "clsx";
import { useState, type FormEvent } from "react";
import { Input, Select } from "@/components/ui/primitives";
import { DAY_OPTIONS, type Days, type ScoreboardFilters } from "./types";

const PROVIDERS = ["mock", "gemini", "anthropic", "openai"] as const;

export function FilterBar({
  filters,
  onChange,
}: {
  filters: ScoreboardFilters;
  onChange: (next: Partial<ScoreboardFilters>) => void;
}) {
  const [symbolDraft, setSymbolDraft] = useState(filters.symbol);
  const [synced, setSynced] = useState(filters.symbol);
  if (filters.symbol !== synced) {
    setSynced(filters.symbol);
    setSymbolDraft(filters.symbol);
  }

  function submitSymbol(e?: FormEvent) {
    e?.preventDefault();
    const s = symbolDraft.trim().toUpperCase().replace(/[-/\s]/g, "");
    const symbol = s && !s.endsWith("USDT") ? `${s}USDT` : s;
    setSymbolDraft(symbol);
    if (symbol !== filters.symbol) onChange({ symbol });
  }

  return (
    <div className="flex flex-wrap items-end gap-x-lg gap-y-md">
      <fieldset className="flex flex-col gap-xs">
        <legend className="t-label mb-xs text-ink-muted">RANGE 區間</legend>
        <div className="flex gap-xs">
          {DAY_OPTIONS.map((d: Days) => (
            <button
              key={d}
              type="button"
              aria-pressed={filters.days === d}
              onClick={() => onChange({ days: d })}
              className={clsx("btn btn-sm min-w-12", filters.days === d ? "btn-secondary" : "btn-ghost")}
            >
              {d}D
            </button>
          ))}
        </div>
      </fieldset>
      <form onSubmit={submitSymbol} className="flex flex-col gap-xs" role="search">
        <label htmlFor="sb-symbol" className="t-label text-ink-muted">
          交易對 SYMBOL
        </label>
        <Input
          id="sb-symbol"
          className="w-[140px]"
          value={symbolDraft}
          onChange={(e) => setSymbolDraft(e.target.value.toUpperCase())}
          onBlur={() => submitSymbol()}
          placeholder="全部"
          autoComplete="off"
          spellCheck={false}
        />
      </form>
      <div className="flex flex-col gap-xs">
        <label htmlFor="sb-provider" className="t-label text-ink-muted">
          供應商 PROVIDER
        </label>
        <Select
          id="sb-provider"
          className="w-[160px]"
          value={filters.provider}
          onChange={(e) => onChange({ provider: e.target.value })}
        >
          <option value="">ALL 全部</option>
          {PROVIDERS.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </Select>
      </div>
      <label className="flex h-[var(--size-control)] cursor-pointer items-center gap-sm">
        <input
          type="checkbox"
          className="h-4 w-4 accent-primary"
          checked={filters.includeMock}
          onChange={(e) => onChange({ includeMock: e.target.checked })}
        />
        <span className="t-body-sm text-ink">
          含 <span className="t-data-sm text-accent-magenta">[MOCK]</span> 報告
        </span>
      </label>
    </div>
  );
}
