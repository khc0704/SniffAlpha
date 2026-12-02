"use client";

import clsx from "clsx";
import type { ReactNode } from "react";
import { fmtNum } from "@/lib/format";
import type { Confidence } from "@/lib/types";
import { ConfidenceBadge, Panel, SkeletonRows } from "@/components/ui/primitives";
import { fmtRate, isLowSample } from "./format";
import { MIN_SAMPLE, type Bucket, type ScoreSummary } from "./types";

const CONFIDENCE_ORDER: Confidence[] = ["high", "medium", "low"];

function BucketTable({ caption, rows }: { caption: string; rows: { key: string; label: ReactNode; bucket: Bucket }[] }) {
  return (
    <div className="relative -mx-lg overflow-x-auto">
      <table className="data-table">
        <caption className="sr-only">{caption}</caption>
        <thead>
          <tr>
            <th scope="col" className="pl-lg">
              <span className="sr-only">分組</span>
            </th>
            <th scope="col" className="num max-md:hidden">方向性</th>
            <th scope="col" className="num">已到期</th>
            <th scope="col" className="num">命中</th>
            <th scope="col" className="num pr-lg">命中率</th>
          </tr>
        </thead>
        <tbody>
          {rows.map(({ key, label, bucket }) => {
            const low = isLowSample(bucket.matured);
            return (
              <tr key={key}>
                <td className="pl-lg">{label}</td>
                <td className="num max-md:hidden">{fmtNum(bucket.directional, 0)}</td>
                <td className="num">{fmtNum(bucket.matured, 0)}</td>
                <td className="num">{fmtNum(bucket.hits, 0)}</td>
                <td
                  className={clsx("num pr-lg", low ? "text-ink-muted" : "text-ink")}
                  aria-label={`命中率 ${fmtRate(bucket.hit_rate)}${low ? "，樣本不足" : ""}`}
                >
                  {fmtRate(bucket.hit_rate)}
                  {low && <span className="t-caption ml-xs text-ink-muted" aria-hidden>*</span>}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

function NoSignal() {
  return (
    <p className="t-label py-lg text-center text-ink-muted">
      <span className="text-primary-dim">{"//"}</span> NO SIGNAL — <span className="zh">此範圍沒有報告</span>
    </p>
  );
}

const EMPTY_BUCKET: Bucket = { directional: 0, matured: 0, hits: 0, hit_rate: null };

export function BucketTables({ summary, loading }: { summary: ScoreSummary | undefined; loading: boolean }) {
  const ready = !loading && summary;
  const empty = ready && summary.total === 0;
  const providers = summary ? Object.entries(summary.by_provider) : [];
  const anyLow =
    summary !== undefined &&
    [...Object.values(summary.by_confidence), ...Object.values(summary.by_provider)].some((b) => isLowSample(b.matured));
  return (
    <div className="mb-lg flex flex-col gap-sm">
      <div className="grid grid-cols-1 gap-lg xl:grid-cols-2">
        <Panel title="BY CONFIDENCE 依信心度">
          {!ready ? (
            <SkeletonRows rows={3} cols={5} />
          ) : empty ? (
            <NoSignal />
          ) : (
            <BucketTable
              caption="依信心度分組的命中統計"
              rows={CONFIDENCE_ORDER.map((c) => ({
                key: c,
                label: <ConfidenceBadge confidence={c} />,
                bucket: summary.by_confidence[c] ?? EMPTY_BUCKET,
              }))}
            />
          )}
        </Panel>
        <Panel title="BY PROVIDER 依供應商">
          {!ready ? (
            <SkeletonRows rows={2} cols={5} />
          ) : empty || providers.length === 0 ? (
            <NoSignal />
          ) : (
            <BucketTable
              caption="依 LLM 供應商分組的命中統計"
              rows={providers.map(([name, bucket]) => ({
                key: name,
                label: (
                  <span className={clsx("t-data", name === "mock" ? "text-accent-magenta" : "text-ink")}>
                    {name === "mock" && <span className="max-md:hidden">[MOCK] </span>}
                    {name}
                  </span>
                ),
                bucket,
              }))}
            />
          )}
        </Panel>
      </div>
      {ready && !empty && anyLow && (
        <p className="t-caption text-ink-muted">* 已到期樣本少於 {MIN_SAMPLE} 筆，命中率不具統計意義。</p>
      )}
    </div>
  );
}
