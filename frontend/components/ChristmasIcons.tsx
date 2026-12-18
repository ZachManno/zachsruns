// Tiny inline icons for the Christmas skin (run card RSVP headings and divider)
type IconProps = { className?: string };

export function TreeIcon({ className = 'h-3.5 w-3.5' }: IconProps) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden>
      <path d="M8 1.2 L12.6 7 H10.4 L13.6 11.2 H2.4 L5.6 7 H3.4 Z" fill="#2ECC71" />
      <rect x="7" y="11.2" width="2" height="2.6" rx="0.4" fill="#8B5A2B" />
      <circle cx="6.4" cy="8.9" r="0.9" fill="#FF3B3B" />
      <circle cx="9.8" cy="6.2" r="0.8" fill="#FFD43B" />
      <circle cx="9.6" cy="9.9" r="0.8" fill="#4DABF7" />
    </svg>
  );
}

export function StarIcon({ className = 'h-3.5 w-3.5' }: IconProps) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden>
      <path
        d="M8 1.3 L9.9 5.7 L14.6 6.1 L11 9.2 L12.1 13.9 L8 11.4 L3.9 13.9 L5 9.2 L1.4 6.1 L6.1 5.7 Z"
        fill="#F4C430"
        stroke="#B8860B"
        strokeWidth="0.6"
        strokeLinejoin="round"
      />
    </svg>
  );
}

export function SnowflakeIcon({ className = 'h-3.5 w-3.5' }: IconProps) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden>
      <g stroke="#CFE8FF" strokeWidth="1.3" strokeLinecap="round" fill="none">
        <path d="M8 1.5 V14.5 M2.4 4.75 L13.6 11.25 M2.4 11.25 L13.6 4.75" />
        <path d="M6.3 2.8 L8 4.2 L9.7 2.8 M6.3 13.2 L8 11.8 L9.7 13.2" />
      </g>
    </svg>
  );
}

export function HollyIcon({ className = 'h-5 w-8' }: IconProps) {
  return (
    <svg viewBox="0 0 32 20" className={className} aria-hidden>
      <path
        d="M15 11 C12 6 7 4 2 5 C4 6.5 3.5 8 5 9 C6.5 10 6 12 8 12.5 C10 13 12 12 15 11 Z"
        fill="#1F8A4C"
        stroke="#145C32"
        strokeWidth="0.8"
        strokeLinejoin="round"
      />
      <path
        d="M17 11 C20 6 25 4 30 5 C28 6.5 28.5 8 27 9 C25.5 10 26 12 24 12.5 C22 13 20 12 17 11 Z"
        fill="#2A9D5B"
        stroke="#145C32"
        strokeWidth="0.8"
        strokeLinejoin="round"
      />
      <circle cx="14" cy="12.5" r="2.4" fill="#D62839" />
      <circle cx="18" cy="12.5" r="2.4" fill="#E23C4E" />
      <circle cx="16" cy="15.6" r="2.4" fill="#C21F33" />
      <circle cx="13.3" cy="11.8" r="0.7" fill="#FFFFFF" opacity="0.7" />
    </svg>
  );
}

export function OrnamentIcon({ className = 'h-3.5 w-3.5' }: IconProps) {
  return (
    <svg viewBox="0 0 16 16" className={className} aria-hidden>
      <rect x="6.6" y="1.6" width="2.8" height="2" rx="0.4" fill="#F4C430" />
      <circle cx="8" cy="9.4" r="5.4" fill="#4DABF7" stroke="#1C7ED6" strokeWidth="0.7" />
      <path d="M3.2 8.4 Q8 10.6 12.8 8.4" stroke="#E7F5FF" strokeWidth="0.9" fill="none" />
      <circle cx="6" cy="7.4" r="1" fill="#E7F5FF" opacity="0.7" />
    </svg>
  );
}
