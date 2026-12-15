// Seasonal UI skin, picked by the THEME env var on Vercel (no NEXT_PUBLIC_ prefix: it's read
// by the server-rendered root layout and baked in at build time, so changing it needs a redeploy).
// THEME=CHRISTMAS turns on the Christmas skin; blank or anything else keeps the regular look.
export type Skin = 'default' | 'christmas';

export function getSkin(): Skin {
  return process.env.THEME?.trim().toUpperCase() === 'CHRISTMAS' ? 'christmas' : 'default';
}

/** True when the page was rendered with the Christmas skin (client-side check). */
export function isChristmasDocument(): boolean {
  return typeof document !== 'undefined' && document.documentElement.dataset.skin === 'christmas';
}
