import { cn } from "@/lib/utils/cn";

interface BrandMarkProps {
  /** Pixel size for the square mark. Defaults to 32. */
  size?: number;
  /** Additional classes on the outer element. */
  className?: string;
}

/**
 * Radar brand mark for Job Raider.
 *
 * Uses the small one-ring asset below 48 px and the full three-ring asset at
 * 48 px or larger. The sweep line and wedge share the cinematic animation hook.
 *
 * @param size - Edge length in pixels for the square mark.
 * @param className - Optional extra classes.
 * @returns The radar mark with its dark tile background.
 */
export function BrandMark({ size = 32, className }: BrandMarkProps) {
  const small = size < 48;

  return (
    <div
      className={cn(
        "brand-mark flex shrink-0 items-center justify-center",
        className,
      )}
      style={{
        width: size,
        height: size,
        borderRadius: "21.875%",
      }}
      aria-hidden
    >
      {small ? (
        <svg
          data-testid="brand-mark-svg"
          width={size}
          height={size}
          viewBox="0 0 256 256"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden
        >
          <rect width="256" height="256" rx="56" fill="#14181F" />
          <circle
            cx="128"
            cy="128"
            r="80"
            fill="none"
            stroke="#8A9099"
            strokeWidth="22"
          />
          <g className="brand-mark-sweep">
            <path
              d="M128 128 L128.0 48.0 A80 80 0 0 1 195.8 85.6 Z"
              fill="#E5535E"
              opacity="0.3"
            />
            <line
              x1="128"
              y1="128"
              x2="195.8"
              y2="85.6"
              stroke="#E5535E"
              strokeWidth="22"
              strokeLinecap="round"
            />
          </g>
          <circle cx="172.7" cy="61.7" r="26" fill="#E5535E" />
          <circle cx="128" cy="128" r="20" fill="#F4F1EA" />
        </svg>
      ) : (
        <svg
          data-testid="brand-mark-svg"
          width={size}
          height={size}
          viewBox="0 0 256 256"
          xmlns="http://www.w3.org/2000/svg"
          aria-hidden
        >
          <rect width="256" height="256" rx="56" fill="#14181F" />
          <circle
            cx="128"
            cy="128"
            r="92"
            fill="none"
            stroke="#8A9099"
            strokeWidth="8"
          />
          <circle
            cx="128"
            cy="128"
            r="62"
            fill="none"
            stroke="#8A9099"
            strokeWidth="8"
            opacity="0.75"
          />
          <circle
            cx="128"
            cy="128"
            r="34"
            fill="none"
            stroke="#8A9099"
            strokeWidth="8"
            opacity="0.5"
          />
          <g className="brand-mark-sweep">
            <path
              d="M128 128 L128.0 36.0 A92 92 0 0 1 206.0 79.2 Z"
              fill="#E5535E"
              opacity="0.25"
            />
            <line
              x1="128"
              y1="128"
              x2="206.0"
              y2="79.2"
              stroke="#E5535E"
              strokeWidth="9"
              strokeLinecap="round"
            />
          </g>
          <circle cx="150.8" cy="102.7" r="6" fill="#E5535E" opacity="0.7" />
          <circle cx="164.4" cy="77.8" r="9" fill="#E5535E" opacity="0.85" />
          <circle cx="184.6" cy="55.5" r="15" fill="#E5535E" />
          <circle cx="128" cy="128" r="11" fill="#F4F1EA" />
        </svg>
      )}
    </div>
  );
}
