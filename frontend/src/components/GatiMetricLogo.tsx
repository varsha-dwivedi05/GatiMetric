export function GatiMetricLogo({ className = "h-8 w-8" }: { className?: string }) {
  return (
    <svg
      xmlns="http://www.w3.org/2000/svg"
      viewBox="0 0 40 40"
      fill="none"
      className={className}
      aria-hidden="true"
    >
      <rect width="40" height="40" rx="10" fill="#0B1914" />
      <rect
        x="0.75"
        y="0.75"
        width="38.5"
        height="38.5"
        rx="9.25"
        stroke="#1E3A2F"
        strokeWidth="1.5"
      />
      <path
        d="M10.5 27.5A12.5 12.5 0 0 1 29.5 15"
        stroke="#34D399"
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M14.5 27.5a8.5 8.5 0 0 1 11.9-7.8"
        stroke="#0F766E"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.85"
      />
      <path
        d="M20 26L28.5 17.5"
        stroke="#F8FAFC"
        strokeWidth="2.4"
        strokeLinecap="round"
      />
      <circle cx="20" cy="26" r="3" fill="#10B981" stroke="#0B1914" strokeWidth="1.5" />
      <circle cx="29.5" cy="15" r="2.2" fill="#34D399" />
    </svg>
  );
}
