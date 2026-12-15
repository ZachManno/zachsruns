// Light CSS snowfall for the Christmas skin. Rendered on the server with fixed pseudo-random
// values, so there's no client JS. Hidden for prefers-reduced-motion; fewer flakes on phones.
const FLAKES = 30;
const PHONE_FLAKES = 14;

// Small deterministic generator so every render produces the same flakes
function rand(seed: number) {
  const x = Math.sin(seed * 9301 + 49297) * 233280;
  return x - Math.floor(x);
}

export default function Snowfall() {
  return (
    <div aria-hidden className="snowfall pointer-events-none absolute inset-0 overflow-hidden">
      {Array.from({ length: FLAKES }, (_, i) => {
        const size = 2 + rand(i + 1) * 3.5;
        const duration = 10 + rand(i + 101) * 10;
        return (
          <span
            key={i}
            className={`snowflake ${i >= PHONE_FLAKES ? 'snowflake-desktop-only' : ''}`}
            style={
              {
                left: `${(rand(i + 201) * 100).toFixed(2)}%`,
                width: `${size.toFixed(1)}px`,
                height: `${size.toFixed(1)}px`,
                opacity: 0.45 + rand(i + 301) * 0.45,
                animationDuration: `${duration.toFixed(1)}s`,
                // Negative delay: flakes are already mid-fall when the page loads
                animationDelay: `-${(rand(i + 401) * duration).toFixed(1)}s`,
                '--snow-drift': `${Math.round(rand(i + 501) * 60 - 30)}px`,
              } as React.CSSProperties
            }
          />
        );
      })}
    </div>
  );
}
