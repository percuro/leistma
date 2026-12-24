/*
 * The symbols leistma has beyond the shared set (Icons.tsx): the same 24 px grid, 2 px stroke and
 * round ends; the colour comes from the text.
 */
const base = {
  viewBox: '0 0 24 24',
  fill: 'none',
  stroke: 'currentColor',
  strokeWidth: 2,
  strokeLinecap: 'round' as const,
  strokeLinejoin: 'round' as const,
  'aria-hidden': true,
};

export const WalletIcon = () => (
  <svg {...base}><path d="M18.5 8V5.500A1.500 1.500 0 0 0 17 4H5a2 2 0 0 0 0 4h14a2 2 0 0 1 2 2v8a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V6" /><path d="M21 12h-4a2 2 0 0 0 0 4h4" /></svg>
);
export const CoinsIcon = () => (
  <svg {...base}><ellipse cx="9" cy="7" rx="6" ry="3" /><path d="M3 7v5c0 1.700 2.700 3 6 3M15 7v2.500M3 12v5c0 1.700 2.700 3 6 3" /><ellipse cx="16" cy="14" rx="5" ry="2.500" /><path d="M11 14v4.500c0 1.400 2.200 2.500 5 2.500s5-1.100 5-2.500V14" /></svg>
);
export const SunsetIcon = () => (
  <svg {...base}><path d="M3 18h18M6 14.500a6 6 0 0 1 12 0M12 3v3M4.500 7.500l1.800 1.600M19.500 7.500l-1.800 1.600M7 21.500h10" /></svg>
);
export const CurveIcon = () => (
  <svg {...base}><path d="M3 17l5-5 4 3 8-9M20 11V6h-5" /></svg>
);
export const HouseIcon = () => (
  <svg {...base}><path d="M3 11l9-7 9 7" /><path d="M5 10v10h14V10M10 20v-6h4v6" /></svg>
);
export const CardIcon = () => (
  <svg {...base}><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M3 10h18M7 15h4" /></svg>
);
export const ChildIcon = () => (
  <svg {...base}><circle cx="12" cy="7" r="3.500" /><path d="M12 10.500V16M7 13h10M12 16l-3 5M12 16l3 5" /></svg>
);
export const WifiIcon = () => (
  <svg {...base}><path d="M3 9.500a13 13 0 0 1 18 0M6 13a8.500 8.500 0 0 1 12 0M9 16.400a4.300 4.300 0 0 1 6 0M12 20h.01" /></svg>
);
export const PhoneIcon = () => (
  <svg {...base}><rect x="7" y="3" width="10" height="18" rx="2.500" /><path d="M11 18h2" /></svg>
);
export const PlayIcon = () => (
  <svg {...base}><rect x="3" y="5" width="18" height="14" rx="2" /><path d="M10 9.500v5l4.500-2.500z" /></svg>
);
export const RadioIcon = () => (
  <svg {...base}><rect x="3" y="8" width="18" height="12" rx="2" /><circle cx="16" cy="14" r="2.500" /><path d="M7 12.500h3M7 16h3M8 8l8-4" /></svg>
);
export const BankIcon = () => (
  <svg {...base}><path d="M3 9.500L12 4l9 5.500zM5.500 10v7M10 10v7M14 10v7M18.500 10v7M3 20h18" /></svg>
);
export const UploadIcon = () => (
  <svg {...base}><path d="M12 16V4M7 9l5-5 5 5M4 16v3a1 1 0 0 0 1 1h14a1 1 0 0 0 1-1v-3" /></svg>
);
export const PercentIcon = () => (
  <svg {...base}><path d="M19 5L5 19" /><circle cx="7" cy="7" r="2.500" /><circle cx="17" cy="17" r="2.500" /></svg>
);
export const EyeIcon = () => (
  <svg {...base}><path d="M2.500 12S6 5.500 12 5.500 21.500 12 21.500 12 18 18.500 12 18.500 2.500 12 2.500 12z" /><circle cx="12" cy="12" r="2.800" /></svg>
);
