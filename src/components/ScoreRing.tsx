"use client";

import { motion } from "framer-motion";

interface ScoreRingProps {
  score: number;
  maxScore?: number;
  size?: number;
  strokeWidth?: number;
  label?: string;
}

export default function ScoreRing({
  score,
  maxScore = 10,
  size = 80,
  strokeWidth = 6,
  label,
}: ScoreRingProps) {
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const progress = Math.min(score / maxScore, 1);
  const dashOffset = circumference * (1 - progress);

  // Color based on score percentage
  const pct = progress * 100;
  const color =
    pct >= 70
      ? "var(--color-match)"
      : pct >= 45
      ? "var(--color-weak)"
      : "var(--color-no)";

  return (
    <div style={{ display: "flex", flexDirection: "column", alignItems: "center", gap: 4 }}>
      <div className="score-ring" style={{ width: size, height: size }}>
        <svg width={size} height={size}>
          {/* Background track */}
          <circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke="var(--color-border)"
            strokeWidth={strokeWidth}
          />
          {/* Animated progress */}
          <motion.circle
            cx={size / 2}
            cy={size / 2}
            r={radius}
            fill="none"
            stroke={color}
            strokeWidth={strokeWidth}
            strokeLinecap="round"
            strokeDasharray={circumference}
            initial={{ strokeDashoffset: circumference }}
            animate={{ strokeDashoffset: dashOffset }}
            transition={{ duration: 1, ease: [0.25, 0.46, 0.45, 0.94], delay: 0.2 }}
          />
        </svg>
        <span className="score-value" style={{ fontSize: size * 0.2 }}>
          {score.toFixed(1)}
        </span>
      </div>
      {label && (
        <span
          style={{
            fontSize: "0.6875rem",
            color: "var(--color-text-muted)",
            fontWeight: 500,
          }}
        >
          {label}
        </span>
      )}
    </div>
  );
}
