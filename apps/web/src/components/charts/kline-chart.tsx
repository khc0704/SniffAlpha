"use client";

import {
  CandlestickSeries,
  ColorType,
  CrosshairMode,
  HistogramSeries,
  LineStyle,
  createChart,
  type IChartApi,
  type ISeriesApi,
  type MouseEventParams,
  type UTCTimestamp,
} from "lightweight-charts";
import { useEffect, useRef, useState } from "react";
import { fmtCompactUsd, fmtDateTime, fmtPrice, fmtSignedPct } from "@/lib/format";
import type { Kline } from "@/lib/types";

/** Read a design token at runtime so the chart never hard-codes a color (DESIGN.md › Data Visualization). */
function token(name: string): string {
  return getComputedStyle(document.documentElement).getPropertyValue(name).trim();
}

/** `#rrggbb` + alpha → rgba(); used for wick 80% / volume 35% opacity. */
function withAlpha(hex: string, alpha: number): string {
  const h = hex.replace("#", "");
  if (h.length !== 6) return hex;
  const n = parseInt(h, 16);
  return `rgba(${(n >> 16) & 255}, ${(n >> 8) & 255}, ${n & 255}, ${alpha})`;
}

interface Readout {
  t: number;
  o: number;
  h: number;
  l: number;
  c: number;
  v: number;
}

export function KlineChart({ data, height }: { data: Kline[]; height: number }) {
  const boxRef = useRef<HTMLDivElement>(null);
  const chartRef = useRef<IChartApi | null>(null);
  const candleRef = useRef<ISeriesApi<"Candlestick"> | null>(null);
  const volRef = useRef<ISeriesApi<"Histogram"> | null>(null);
  const byTime = useRef(new Map<number, Kline>());
  const [hover, setHover] = useState<Readout | null>(null);

  // create once
  useEffect(() => {
    const el = boxRef.current;
    if (!el) return;
    const up = token("--color-market-up");
    const down = token("--color-market-down");
    const chart = createChart(el, {
      autoSize: true,
      layout: {
        background: { type: ColorType.Solid, color: "transparent" },
        textColor: token("--color-ink-muted"),
        fontFamily: token("--font-mono") || "monospace",
        fontSize: 12,
        attributionLogo: false,
      },
      grid: {
        vertLines: { color: token("--color-hairline") },
        horzLines: { color: token("--color-hairline") },
      },
      crosshair: {
        mode: CrosshairMode.Normal,
        vertLine: { color: token("--color-primary-dim"), style: LineStyle.Dashed, labelBackgroundColor: token("--color-surface-3") },
        horzLine: { color: token("--color-primary-dim"), style: LineStyle.Dashed, labelBackgroundColor: token("--color-surface-3") },
      },
      rightPriceScale: { borderColor: token("--color-hairline") },
      timeScale: { borderColor: token("--color-hairline"), timeVisible: true, secondsVisible: false },
      localization: { priceFormatter: (p: number) => fmtPrice(p) },
    });
    const candles = chart.addSeries(CandlestickSeries, {
      upColor: up,
      downColor: down,
      borderUpColor: up,
      borderDownColor: down,
      wickUpColor: withAlpha(up, 0.8),
      wickDownColor: withAlpha(down, 0.8),
      priceLineColor: token("--color-primary-dim"),
    });
    candles.priceScale().applyOptions({ scaleMargins: { top: 0.08, bottom: 0.26 } });
    const vol = chart.addSeries(HistogramSeries, {
      priceScaleId: "vol",
      priceFormat: { type: "volume" },
      lastValueVisible: false,
      priceLineVisible: false,
    });
    // volume lives in the bottom 20% of the same pane; its scale is hidden (no dual axis)
    chart.priceScale("vol").applyOptions({ scaleMargins: { top: 0.8, bottom: 0 }, visible: false });

    const onMove = (param: MouseEventParams) => {
      if (!param.time) {
        setHover(null);
        return;
      }
      const k = byTime.current.get((param.time as number) * 1000);
      setHover(k ? { ...k } : null);
    };
    chart.subscribeCrosshairMove(onMove);

    chartRef.current = chart;
    candleRef.current = candles;
    volRef.current = vol;
    return () => {
      chart.unsubscribeCrosshairMove(onMove);
      chart.remove();
      chartRef.current = null;
    };
  }, []);

  // data updates
  useEffect(() => {
    const candles = candleRef.current;
    const vol = volRef.current;
    if (!candles || !vol) return;
    const up = withAlpha(token("--color-market-up"), 0.35);
    const down = withAlpha(token("--color-market-down"), 0.35);
    const sorted = [...data].sort((a, b) => a.t - b.t);
    byTime.current = new Map(sorted.map((k) => [k.t, k]));
    candles.setData(sorted.map((k) => ({ time: (k.t / 1000) as UTCTimestamp, open: k.o, high: k.h, low: k.l, close: k.c })));
    vol.setData(
      sorted.map((k) => ({ time: (k.t / 1000) as UTCTimestamp, value: k.v, color: k.c >= k.o ? up : down })),
    );
  }, [data]);

  const last = data.length ? data.reduce((a, b) => (b.t > a.t ? b : a)) : null;
  const shown = hover ?? last;
  const chg = shown ? ((shown.c - shown.o) / shown.o) * 100 : null;

  return (
    <div className="relative">
      {shown && (
        <div className="t-data-sm pointer-events-none absolute top-0 left-0 z-10 flex flex-wrap gap-x-md gap-y-xxs bg-surface-1/80 pr-sm pb-xxs text-ink-muted">
          <span>{fmtDateTime(new Date(shown.t).toISOString())}</span>
          <span>
            O <span className="text-ink">{fmtPrice(shown.o)}</span>
          </span>
          <span>
            H <span className="text-ink">{fmtPrice(shown.h)}</span>
          </span>
          <span>
            L <span className="text-ink">{fmtPrice(shown.l)}</span>
          </span>
          <span>
            C <span className="text-ink">{fmtPrice(shown.c)}</span>
          </span>
          {chg !== null && (
            <span className={chg > 0 ? "text-market-up" : chg < 0 ? "text-market-down" : ""}>
              {chg > 0 ? "▲" : chg < 0 ? "▼" : "◆"} {fmtSignedPct(chg)}
            </span>
          )}
          <span>
            VOL <span className="text-ink">{fmtCompactUsd(shown.v).replace("$", "")}</span>
            <span className="sr-only"> 成交量（幣）</span>
          </span>
        </div>
      )}
      <div ref={boxRef} style={{ height }} className="w-full" role="img" aria-label="K 線與成交量圖" />
    </div>
  );
}
