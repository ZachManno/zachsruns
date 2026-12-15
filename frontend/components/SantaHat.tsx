// Small Santa hat that sits on the navbar ball logo (Christmas skin only)
export default function SantaHat({ className = '' }: { className?: string }) {
  return (
    <svg viewBox="0 0 44 34" className={className} aria-hidden>
      <path
        d="M5 26 C8 15 15 6 27 4 C33 3 38 6 39 11 C35 9 31 10 29 14 C27 18 27 22 28 26 Z"
        fill="#D62839"
        stroke="#7A0F1C"
        strokeWidth="1.2"
        strokeLinejoin="round"
      />
      <path d="M12 14 C16 9 21 6.5 26 6" stroke="#FF6B7A" strokeWidth="1.6" fill="none" strokeLinecap="round" opacity="0.7" />
      <rect x="2" y="23" width="30" height="8" rx="4" fill="#FFFFFF" stroke="#D9D9D9" strokeWidth="0.8" />
      <circle cx="39" cy="12" r="4.5" fill="#FFFFFF" stroke="#D9D9D9" strokeWidth="0.8" />
    </svg>
  );
}
