// String of twinkling Christmas lights hanging under the navbar (Christmas skin only).
// Each segment draws its own drooping wire, so bulbs always sit at the low point.
const COLORS = ['#FF3B3B', '#2ECC71', '#FFD43B', '#4DABF7'];
const BULBS = 80; // enough for very wide screens; the row is centered and clipped

export default function ChristmasLights() {
  return (
    <div
      aria-hidden
      className="pointer-events-none absolute inset-x-0 top-full flex h-5 justify-center overflow-hidden"
    >
      {Array.from({ length: BULBS }, (_, i) => {
        const color = COLORS[i % COLORS.length];
        return (
          <span key={i} className="relative h-5 w-[26px] shrink-0">
            <svg className="absolute left-0 top-0" width="26" height="8" viewBox="0 0 26 8">
              <path d="M0 1 Q13 8 26 1" fill="none" stroke="#1B4D2E" strokeWidth="1.4" />
            </svg>
            <span className="absolute left-[11px] top-[3px] h-[3px] w-[4px] rounded-[1px] bg-[#2F3B33]" />
            <span
              className="xmas-bulb absolute left-[9.5px] top-[5.5px] h-[10px] w-[7px] rounded-b-full rounded-t-[3px]"
              style={
                {
                  backgroundColor: color,
                  '--bulb-glow': color,
                  animationDelay: `${((i * 7) % 11) * 0.23}s`,
                  animationDuration: `${1.8 + ((i * 3) % 5) * 0.3}s`,
                } as React.CSSProperties
              }
            />
          </span>
        );
      })}
    </div>
  );
}
