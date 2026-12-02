import type { SVGProps } from "react";

const base: SVGProps<SVGSVGElement> = {
  width: 18,
  height: 18,
  viewBox: "0 0 24 24",
  fill: "none",
  stroke: "currentColor",
  strokeWidth: 1.5,
  strokeLinecap: "square",
  "aria-hidden": true,
};

export const IconBoard = () => (
  <svg {...base}>
    <path d="M3 3h7v9H3zM14 3h7v5h-7zM14 12h7v9h-7zM3 16h7v5H3z" />
  </svg>
);
export const IconReports = () => (
  <svg {...base}>
    <path d="M5 2h10l4 4v16H5z" />
    <path d="M9 11h6M9 15h6M9 7h3" />
  </svg>
);
export const IconScoreboard = () => (
  <svg {...base}>
    <path d="M3 21h18" />
    <path d="M5 21v-6h3v6M10.5 21V9h3v12M16 21v-9h3v9" />
    <path d="M10.5 5.5 12 3l1.5 2.5" />
  </svg>
);
export const IconDecisions = () => (
  <svg {...base}>
    <path d="M4 3h12l4 4v14H4z" />
    <path d="M8 12l2.5 2.5L16 9M8 18h8" />
  </svg>
);
export const IconMore = () => (
  <svg {...base}>
    <path d="M4 6h16M4 12h16M4 18h16" />
  </svg>
);
export const IconPortfolio = () => (
  <svg {...base}>
    <path d="M12 3v9l7.8 4.5" />
    <circle cx="12" cy="12" r="9" />
  </svg>
);
export const IconSettings = () => (
  <svg {...base}>
    <path d="M4 7h10M18 7h2M4 17h4M12 17h8" />
    <path d="M14 5h4v4h-4zM8 15h4v4H8z" />
  </svg>
);
export const IconUsers = () => (
  <svg {...base}>
    <circle cx="9" cy="8" r="3.5" />
    <path d="M2.5 20c.8-3.6 3.3-5.5 6.5-5.5s5.7 1.9 6.5 5.5" />
    <path d="M16 4.8a3.5 3.5 0 0 1 0 6.4M18 14.8c1.8.8 3 2.5 3.5 5.2" />
  </svg>
);
export const IconLogout = () => (
  <svg {...base}>
    <path d="M14 4H4v16h10M10 12h11M17 8l4 4-4 4" />
  </svg>
);
