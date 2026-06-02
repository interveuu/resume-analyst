"use client";

import { clsx } from "clsx";

interface BadgeProps {
  text: string;
  variant?: "match" | "weak" | "no" | "tech" | "soft";
}

const variantMap: Record<string, string> = {
  MATCH: "badge-match",
  STRONG_MATCH: "badge-match",
  WEAK_MATCH: "badge-weak",
  NOT_A_FIT: "badge-no",
  NO_MATCH: "badge-no",
  tech: "badge-tech",
  soft: "badge-soft",
  match: "badge-match",
  weak: "badge-weak",
  no: "badge-no",
};

export default function Badge({ text, variant }: BadgeProps) {
  const cls = variant
    ? variantMap[variant] || "badge-tech"
    : variantMap[text] || "badge-tech";

  return <span className={clsx("badge", cls)}>{text}</span>;
}
