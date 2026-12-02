"use client";

import clsx from "clsx";
import type { ReactNode } from "react";
import { DASH, fmtNum } from "@/lib/format";
import { HudCorners, Skeleton } from "@/components/ui/primitives";
import { fmtRate, isLowSample } from "./format";
import { MIN_SAMPLE, type ScoreItem, type ScoreSummary } from "./types";

function ScoreTile({
  label,
  labelClassName,
  value,
  muted,
  foot,
  loading,
  ariaValue,
}: {
  label: ReactNode;
  labelClassName?: string;
  value: ReactNode;
  muted?: boolean;
  foot?: ReactNode;
  loading?: boolean;
  ariaValue?: string;
}) {
  return (
    <div className="frame chamfer-sm hud">
      <HudCorners chamfer="sm" />
      <div className="frame-inner flex min-h-[104px] flex-col justify-between gap-xs px-lg py-md">
        <div className={clsx("t-label", labelClassName ?? "text-ink-muted")}>{label}</div>
        {loading ? (
          <Skeleton className="h-[31px] w-3/4" />
        ) : (
          <div className={clsx("t-data-xl truncate", muted ? "text-ink-muted" : "text-ink")} aria-label={ariaValue}>
            {value}
          </div>
        )}
        <div className="t-data-sm flex min-h-4 flex-wrap items-center gap-x-sm text-ink-muted">{!loading && foot}</div>
      </div>
    </div>
  );
}

function LowSample() {
  return <span className="t-caption text-ink-muted">樣本不足（n&lt;{MIN_SAMPLE}）</span>;
}

function RateFoot({ hits, of, unit }: { hits: number; of: number; unit: string }) {
  return (
    <>
      <span>
        <span className="text-ink">{fmtNum(hits, 0)}</span> / {fmtNum(of, 0)} {unit}
      </span>
      {isLowSample(of) && <LowSample />}
    </>
  );
}

export function scoredCount(items: ScoreItem[]) {
  return items.filter((i) => (i.direction === "bullish" || i.direction === "bearish") && i.hit !== null).length;
}

export function SummaryTiles({
  summary,
  items,
  loading,
}: {
  summary: ScoreSummary | undefined;
  items: ScoreItem[];
  loading: boolean;
}) {
  const s = summary;
  const scored = scoredCount(items);
  return (
    <section aria-label="記分板摘要" className="mb-lg grid grid-cols-2 gap-md md:gap-lg xl:grid-cols-4">
      <ScoreTile
        label="HIT RATE 已到期命中率"
        loading={loading}
        value={fmtRate(s?.hit_rate)}
        muted={s ? isLowSample(s.matured) : false}
        ariaValue={s ? `已到期命中率 ${fmtRate(s.hit_rate)}，${s.hits} / ${s.matured}` : undefined}
        foot={s && <RateFoot hits={s.hits} of={s.matured} unit="已到期" />}
      />
      <ScoreTile
        label={
          <>
            PROVISIONAL <span className="zh">暫時命中率</span>
          </>
        }
        labelClassName="text-accent-yellow"
        loading={loading}
        value={fmtRate(s?.provisional_hit_rate)}
        muted={s ? isLowSample(scored) : false}
        ariaValue={s ? `暫時命中率 ${fmtRate(s.provisional_hit_rate)}，${s.provisional_hits} / ${scored}` : undefined}
        foot={s && <RateFoot hits={s.provisional_hits} of={scored} unit="含未到期" />}
      />
      <ScoreTile
        label="DIRECTIONAL 方向性報告"
        loading={loading}
        value={s ? fmtNum(s.directional, 0) : DASH}
        foot={s && <span>共 {fmtNum(s.total, 0)} 份 · 中性 {fmtNum(s.total - s.directional, 0)}</span>}
      />
      <ScoreTile
        label="MATURED 已到期"
        loading={loading}
        value={s ? fmtNum(s.matured, 0) : DASH}
        foot={s && <span>到期門檻 24H / 7D / 30D</span>}
      />
    </section>
  );
}
