// Basketball Christmas trees at the bottom of every page (Christmas skin only)
export default function ChristmasFooter() {
  return (
    <div aria-hidden className="pointer-events-none mx-auto max-w-[520px] px-6 pb-8 pt-4">
      {/* eslint-disable-next-line @next/next/no-img-element */}
      <img
        src="/images/christmas/trees.webp"
        alt=""
        width={1200}
        height={1170}
        loading="lazy"
        decoding="async"
        className="h-auto w-full drop-shadow-[0_10px_30px_rgba(0,0,0,0.6)]"
      />
    </div>
  );
}
