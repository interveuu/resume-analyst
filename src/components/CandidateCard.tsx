"use client";

import { motion } from "framer-motion";
import type { CandidateResult } from "@/lib/api";
import Badge from "./Badge";
import ScoreRing from "./ScoreRing";

interface CandidateCardProps {
  candidate: CandidateResult;
  rank: number;
  onClick: () => void;
  isSelected?: boolean;
}

export default function CandidateCard({
  candidate,
  rank,
  onClick,
  isSelected,
}: CandidateCardProps) {
  const cleanName = candidate.name.replace(".pdf", "").replace(".docx", "");
  const profile = candidate.candidate_profile;
  const yoe = profile?.years_of_experience ?? 0;

  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 12 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ delay: rank * 0.06, duration: 0.35 }}
      whileHover={{ y: -2 }}
      onClick={onClick}
      className="card"
      style={{
        padding: "var(--space-lg)",
        cursor: "pointer",
        borderColor: isSelected ? "var(--color-accent)" : undefined,
        boxShadow: isSelected ? "0 0 0 2px rgba(43,108,176,0.15)" : undefined,
      }}
    >
      {/* Header row */}
      <div
        style={{
          display: "flex",
          alignItems: "flex-start",
          justifyContent: "space-between",
          gap: "var(--space-md)",
        }}
      >
        <div style={{ flex: 1 }}>
          {/* Rank + Name */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "var(--space-sm)",
              marginBottom: 6,
            }}
          >
            <span
              style={{
                width: 24,
                height: 24,
                borderRadius: "var(--radius-full)",
                background: rank <= 3 ? "var(--color-primary)" : "var(--color-surface-alt)",
                color: rank <= 3 ? "white" : "var(--color-text-secondary)",
                display: "inline-flex",
                alignItems: "center",
                justifyContent: "center",
                fontSize: "0.6875rem",
                fontWeight: 700,
                flexShrink: 0,
              }}
            >
              {rank}
            </span>
            <h3
              className="font-display"
              style={{
                fontSize: "1.0625rem",
                fontWeight: 600,
                color: "var(--color-text)",
                margin: 0,
              }}
            >
              {cleanName}
            </h3>
          </div>

          {/* Badge + meta */}
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: "var(--space-sm)",
              flexWrap: "wrap",
            }}
          >
            <Badge text={candidate.recommendation} />
            <span
              style={{
                fontSize: "0.75rem",
                color: "var(--color-text-muted)",
              }}
            >
              {yoe > 0 ? `${yoe} yr${yoe !== 1 ? "s" : ""} exp` : "Entry level"}
            </span>
            {profile?.job_titles?.[0] && (
              <>
                <span style={{ color: "var(--color-border)", fontSize: "0.75rem" }}>·</span>
                <span
                  style={{
                    fontSize: "0.75rem",
                    color: "var(--color-text-muted)",
                  }}
                >
                  {profile.job_titles[0]}
                </span>
              </>
            )}
          </div>
        </div>

        {/* Score ring */}
        <ScoreRing score={candidate.final_score} size={64} strokeWidth={5} />
      </div>

      {/* Strengths preview */}
      {candidate.details.strengths.length > 0 && (
        <p
          style={{
            marginTop: "var(--space-md)",
            fontSize: "0.8125rem",
            color: "var(--color-text-secondary)",
            lineHeight: 1.5,
            display: "-webkit-box",
            WebkitLineClamp: 2,
            WebkitBoxOrient: "vertical",
            overflow: "hidden",
          }}
        >
          {candidate.details.strengths[0]}
        </p>
      )}

      {/* Skills preview */}
      {profile?.technical_skills && profile.technical_skills.length > 0 && (
        <div
          style={{
            marginTop: "var(--space-md)",
            display: "flex",
            flexWrap: "wrap",
            gap: 4,
          }}
        >
          {profile.technical_skills.slice(0, 5).map((s) => (
            <Badge key={s} text={s} variant="tech" />
          ))}
          {profile.technical_skills.length > 5 && (
            <span
              className="badge badge-soft"
              style={{ fontSize: "0.6875rem" }}
            >
              +{profile.technical_skills.length - 5}
            </span>
          )}
        </div>
      )}
    </motion.div>
  );
}
