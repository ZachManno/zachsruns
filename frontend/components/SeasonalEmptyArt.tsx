'use client';

import { useSkin } from '@/context/SkinContext';

// Small basketball Christmas trees above an empty-list message (Christmas skin only)
export default function SeasonalEmptyArt({ className = 'h-24' }: { className?: string }) {
  if (useSkin() !== 'christmas') return null;
  return (
    // eslint-disable-next-line @next/next/no-img-element
    <img
      src="/images/christmas/trees.webp"
      alt=""
      aria-hidden
      width={1200}
      height={1170}
      loading="lazy"
      decoding="async"
      className={`mx-auto mb-3 w-auto ${className}`}
    />
  );
}
