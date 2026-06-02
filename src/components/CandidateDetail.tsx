"use client";

import { motion } from "framer-motion";
import {
  Radar,
  RadarChart,
  PolarGrid,
  PolarAngleAxis,
  ResponsiveContainer,
} from "recharts";
import type { CandidateResult } from "@/lib/api";
import Badge from "./Badge";
import ScoreRing from "./ScoreRing";
import {
  CheckCircle,
  AlertTriangle,
  ShieldAlert,
  GraduationCap,
  Briefcase,
  MapPin,
  Award,
} from "lucide-react";

interface CandidateDetailProps {
  candidate: CandidateResult;
}

export default function CandidateDetail({ candidate }: CandidateDetailProps) {
  const cleanName = candidate.name.replace(".pdf", "").replace(".docx", "");
  const d = candidate.details;
  const p = candidate.candidate_profile;

  const radarData = [
    { subject: "Skills", value: d.skills_score },
    { subject: "Experience", value: d.experience_score },
    { subject: "Education", value: d.education_score },
    { subject: "Soft Skills", value: d.soft_skills_score },
    { subject: "Growth", value: d.growth_potential_score },
  ];

  return (
    <motion.div
      initial={{ opacity: 0, x: 20 }}
      animate={{ opacity: 1, x: 0 }}
      transition={{ duration: 0.4 }}
      className="card-static"
      style={{ padding: "var(--space-xl)", overflow: "auto" }}
    >
      {/* Header */}
      <div
        style={{
          display: "flex",
          alignItems: "center",
          justifyContent: "space-between",
          marginBottom: "var(--space-xl)",
        }}
      >
        <div>
          <h2
            className="font-display"
            style={{
              fontSize: "1.5rem",
              fontWeight: 700,
              margin: 0,
              marginBottom: 6,
            }}
          >
            {cleanName}
          </h2>
          <div style={{ display: "flex", alignItems: "center", gap: "var(--space-sm)" }}>
            <Badge text={candidate.recommendation} />
            <span style={{ fontSize: "0.8125rem", color: "var(--color-text-muted)" }}>
              Similarity: {(candidate.embedding_similarity * 100).toFixed(1)}%
            </span>
          </div>
        </div>
        <ScoreRing score={candidate.final_score} size={88} strokeWidth={7} label="Final" />
      </div>

      {/* Reasoning */}
      <div
        style={{
          background: "var(--color-surface-alt)",
          border: "1px solid var(--color-border-subtle)",
          borderRadius: "var(--radius-md)",
          padding: "var(--space-lg)",
          marginBottom: "var(--space-xl)",
          fontSize: "0.875rem",
          color: "var(--color-text-secondary)",
          lineHeight: 1.7,
        }}
      >
        {d.reasoning || "No evaluation summary available."}
      </div>

      {/* Radar Chart */}
      <div style={{ marginBottom: "var(--space-xl)" }}>
        <h3
          className="font-display"
          style={{ fontSize: "1rem", fontWeight: 600, marginBottom: "var(--space-md)" }}
        >
          Skill Breakdown
        </h3>
        <div style={{ width: "100%", height: 260 }}>
          <ResponsiveContainer>
            <RadarChart data={radarData} outerRadius="75%">
              <PolarGrid stroke="var(--color-border)" />
              <PolarAngleAxis
                dataKey="subject"
                tick={{ fill: "var(--color-text-secondary)", fontSize: 12 }}
              />
              <Radar
                dataKey="value"
                stroke="var(--color-accent)"
                fill="var(--color-accent)"
                fillOpacity={0.15}
                strokeWidth={2}
              />
            </RadarChart>
          </ResponsiveContainer>
        </div>
      </div>

      {/* Score bars */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr 1fr",
          gap: "var(--space-md)",
          marginBottom: "var(--space-xl)",
        }}
      >
        {radarData.map((item) => (
          <div key={item.subject}>
            <div
              style={{
                display: "flex",
                justifyContent: "space-between",
                marginBottom: 4,
                fontSize: "0.8125rem",
              }}
            >
              <span style={{ color: "var(--color-text-secondary)" }}>{item.subject}</span>
              <span style={{ fontWeight: 600 }}>{item.value}/10</span>
            </div>
            <div
              style={{
                height: 6,
                background: "var(--color-surface-alt)",
                borderRadius: "var(--radius-full)",
                overflow: "hidden",
              }}
            >
              <motion.div
                initial={{ width: 0 }}
                animate={{ width: `${(item.value / 10) * 100}%` }}
                transition={{ duration: 0.8, delay: 0.3 }}
                style={{
                  height: "100%",
                  background:
                    item.value >= 7
                      ? "var(--color-match)"
                      : item.value >= 4.5
                      ? "var(--color-weak)"
                      : "var(--color-no)",
                  borderRadius: "var(--radius-full)",
                }}
              />
            </div>
          </div>
        ))}
      </div>

      {/* Strengths / Gaps / Risks */}
      <div
        style={{
          display: "grid",
          gridTemplateColumns: "1fr",
          gap: "var(--space-lg)",
          marginBottom: "var(--space-xl)",
        }}
      >
        {d.strengths.length > 0 && (
          <div>
            <h4
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                fontSize: "0.875rem",
                fontWeight: 600,
                color: "var(--color-match)",
                marginBottom: "var(--space-sm)",
              }}
            >
              <CheckCircle size={16} /> Strengths
            </h4>
            <ul
              style={{
                listStyle: "none",
                padding: 0,
                margin: 0,
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              {d.strengths.map((s, i) => (
                <li
                  key={i}
                  style={{
                    fontSize: "0.8125rem",
                    color: "var(--color-text-secondary)",
                    paddingLeft: 16,
                    position: "relative",
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      left: 0,
                      color: "var(--color-match)",
                    }}
                  >
                    ·
                  </span>
                  {s}
                </li>
              ))}
            </ul>
          </div>
        )}

        {d.gaps.length > 0 && (
          <div>
            <h4
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                fontSize: "0.875rem",
                fontWeight: 600,
                color: "var(--color-weak)",
                marginBottom: "var(--space-sm)",
              }}
            >
              <AlertTriangle size={16} /> Gaps
            </h4>
            <ul
              style={{
                listStyle: "none",
                padding: 0,
                margin: 0,
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              {d.gaps.map((g, i) => (
                <li
                  key={i}
                  style={{
                    fontSize: "0.8125rem",
                    color: "var(--color-text-secondary)",
                    paddingLeft: 16,
                    position: "relative",
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      left: 0,
                      color: "var(--color-weak)",
                    }}
                  >
                    ·
                  </span>
                  {g}
                </li>
              ))}
            </ul>
          </div>
        )}

        {d.risk_factors.length > 0 && (
          <div>
            <h4
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                fontSize: "0.875rem",
                fontWeight: 600,
                color: "var(--color-no)",
                marginBottom: "var(--space-sm)",
              }}
            >
              <ShieldAlert size={16} /> Risk Factors
            </h4>
            <ul
              style={{
                listStyle: "none",
                padding: 0,
                margin: 0,
                display: "flex",
                flexDirection: "column",
                gap: 6,
              }}
            >
              {d.risk_factors.map((r, i) => (
                <li
                  key={i}
                  style={{
                    fontSize: "0.8125rem",
                    color: "var(--color-text-secondary)",
                    paddingLeft: 16,
                    position: "relative",
                  }}
                >
                  <span
                    style={{
                      position: "absolute",
                      left: 0,
                      color: "var(--color-no)",
                    }}
                  >
                    ·
                  </span>
                  {r}
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>

      {/* Profile details */}
      {p && (
        <div style={{ display: "flex", flexDirection: "column", gap: "var(--space-lg)" }}>
          {/* Technical Skills */}
          {p.technical_skills.length > 0 && (
            <div>
              <h4
                style={{
                  fontSize: "0.875rem",
                  fontWeight: 600,
                  marginBottom: "var(--space-sm)",
                  color: "var(--color-text)",
                }}
              >
                Technical Skills
              </h4>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                {p.technical_skills.map((s) => (
                  <Badge key={s} text={s} variant="tech" />
                ))}
              </div>
            </div>
          )}

          {/* Soft Skills */}
          {p.soft_skills.length > 0 && (
            <div>
              <h4
                style={{
                  fontSize: "0.875rem",
                  fontWeight: 600,
                  marginBottom: "var(--space-sm)",
                  color: "var(--color-text)",
                }}
              >
                Soft Skills
              </h4>
              <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                {p.soft_skills.map((s) => (
                  <Badge key={s} text={s} variant="soft" />
                ))}
              </div>
            </div>
          )}

          {/* Education */}
          {p.education.length > 0 && (
            <div>
              <h4
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  fontSize: "0.875rem",
                  fontWeight: 600,
                  marginBottom: "var(--space-sm)",
                  color: "var(--color-text)",
                }}
              >
                <GraduationCap size={16} /> Education
              </h4>
              {p.education.map((e, i) => (
                <div
                  key={i}
                  style={{
                    fontSize: "0.8125rem",
                    color: "var(--color-text-secondary)",
                    marginBottom: 4,
                  }}
                >
                  <span style={{ fontWeight: 500, color: "var(--color-text)" }}>
                    {e.degree} {e.field}
                  </span>{" "}
                  — {e.institution}
                </div>
              ))}
            </div>
          )}

          {/* Experience */}
          {p.companies.length > 0 && (
            <div>
              <h4
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  fontSize: "0.875rem",
                  fontWeight: 600,
                  marginBottom: "var(--space-sm)",
                  color: "var(--color-text)",
                }}
              >
                <Briefcase size={16} /> Experience
              </h4>
              <div
                style={{
                  fontSize: "0.8125rem",
                  color: "var(--color-text-secondary)",
                }}
              >
                {p.job_titles.join(", ")} at {p.companies.join(", ")}
              </div>
            </div>
          )}

          {/* Location */}
          {p.locations.length > 0 && (
            <div
              style={{
                display: "flex",
                alignItems: "center",
                gap: 6,
                fontSize: "0.8125rem",
                color: "var(--color-text-muted)",
              }}
            >
              <MapPin size={14} />
              {p.locations.join(", ")}
            </div>
          )}

          {/* Certifications */}
          {p.certifications.length > 0 && (
            <div>
              <h4
                style={{
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                  fontSize: "0.875rem",
                  fontWeight: 600,
                  marginBottom: "var(--space-sm)",
                  color: "var(--color-text)",
                }}
              >
                <Award size={16} /> Certifications
              </h4>
              <ul
                style={{
                  listStyle: "none",
                  padding: 0,
                  margin: 0,
                  display: "flex",
                  flexDirection: "column",
                  gap: 4,
                }}
              >
                {p.certifications.map((c, i) => (
                  <li
                    key={i}
                    style={{
                      fontSize: "0.8125rem",
                      color: "var(--color-text-secondary)",
                    }}
                  >
                    • {c}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}
    </motion.div>
  );
}
