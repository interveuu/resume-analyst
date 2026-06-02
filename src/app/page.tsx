"use client";

import { motion } from "framer-motion";
import Link from "next/link";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import { ArrowRight, Users, Sparkles, Shield } from "lucide-react";

const fadeUp = {
  hidden: { opacity: 0, y: 20 },
  visible: (i: number) => ({
    opacity: 1,
    y: 0,
    transition: { delay: i * 0.1, duration: 0.5, ease: [0.25, 0.46, 0.45, 0.94] as any },
  }),
};

const steps = [
  {
    title: "Upload Job Description",
    desc: "Start by uploading the job description (JD) for the position you're hiring for. This helps us understand the role requirements, skills, and responsibilities.",
  },
  {
    title: "Upload Candidate CVs",
    desc: "Upload multiple CVs from candidates applying for the position. Our system processes all documents to extract relevant information.",
  },
  {
    title: "AI-Powered Analysis",
    desc: "Our AI engine analyzes each CV against the job description, extracting key entities like skills, experience, education, and qualifications.",
  },
  {
    title: "Vector-Based Matching",
    desc: "We use advanced vector embeddings to perform semantic matching between candidate profiles and job requirements for accurate evaluation.",
  },
  {
    title: "Ranking & Scoring",
    desc: "Candidates are ranked and scored based on their relevance to the position, highlighting the best matches for your hiring needs.",
  },
  {
    title: "Review Results",
    desc: "Access detailed candidate profiles, match scores, and key skills. Save and review results for future reference or follow-ups.",
  },
];

const features = [
  {
    icon: Sparkles,
    title: "Structured Extraction",
    desc: "Every CV is parsed into a rich profile: skills, education, certifications, and career timeline.",
  },
  {
    icon: Shield,
    title: "Objective Scoring",
    desc: "Multi-dimensional rubric ensures fair, consistent evaluations across all candidates.",
  },
  {
    icon: Users,
    title: "Side-by-Side Comparison",
    desc: "Compare skill overlaps, score breakdowns, and profiles in a single view.",
  },
];

export default function HomePage() {
  return (
    <>
      <Navbar />
      <main>
        {/* ═══ Hero ═══ */}
        <section
          style={{
            padding: "var(--space-4xl) 0 var(--space-3xl)",
            textAlign: "center",
            position: "relative",
            overflow: "hidden",
          }}
        >
          {/* Subtle background gradient */}
          <div
            style={{
              position: "absolute",
              top: "-30%",
              left: "50%",
              transform: "translateX(-50%)",
              width: "800px",
              height: "800px",
              borderRadius: "50%",
              background:
                "radial-gradient(circle, rgba(43,108,176,0.06) 0%, transparent 70%)",
              pointerEvents: "none",
            }}
          />

          <div className="container-main" style={{ position: "relative" }}>
            <motion.div
              custom={0}
              variants={fadeUp}
              initial="hidden"
              animate="visible"
              style={{ marginBottom: "var(--space-lg)" }}
            >
              <span
                className="badge badge-tech"
                style={{ fontSize: "0.8125rem", padding: "6px 16px" }}
              >
                AI-Powered Recruiting
              </span>
            </motion.div>

            <motion.h1
              custom={1}
              variants={fadeUp}
              initial="hidden"
              animate="visible"
              className="font-display"
              style={{
                fontSize: "clamp(2.25rem, 5.5vw, 3.5rem)",
                fontWeight: 700,
                lineHeight: 1.15,
                maxWidth: "720px",
                margin: "0 auto var(--space-lg)",
                letterSpacing: "-0.03em",
              }}
            >
              Find the right candidates,{" "}
              <span className="text-gradient">not just résumés</span>
            </motion.h1>

            <motion.p
              custom={2}
              variants={fadeUp}
              initial="hidden"
              animate="visible"
              style={{
                fontSize: "1.125rem",
                color: "var(--color-text-secondary)",
                maxWidth: "560px",
                margin: "0 auto var(--space-2xl)",
                lineHeight: 1.7,
              }}
            >
              Upload CVs and a job description. Our AI reads, scores, and ranks
              every candidate with detailed breakdowns — so you can focus on the
              conversation, not the screening.
            </motion.p>

            <motion.div
              custom={3}
              variants={fadeUp}
              initial="hidden"
              animate="visible"
              style={{ display: "flex", justifyContent: "center", gap: "var(--space-md)" }}
            >
              <Link href="/analyze" className="btn-primary" style={{ display: "inline-flex", alignItems: "center", gap: 8 }}>
                Start Analyzing
                <ArrowRight size={18} />
              </Link>
              <Link href="/history" className="btn-secondary">
                View Past Results
              </Link>
            </motion.div>
          </div>
        </section>

        {/* ═══ How it works ═══ */}
        <section
          style={{
            padding: "var(--space-3xl) 0",
            background: "var(--color-surface)",
            borderTop: "1px solid var(--color-border-subtle)",
            borderBottom: "1px solid var(--color-border-subtle)",
          }}
        >
          <div className="container-main">
            <motion.div
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              style={{ textAlign: "center", marginBottom: "var(--space-2xl)" }}
            >
              <h2
                className="font-display"
                style={{
                  fontSize: "1.75rem",
                  fontWeight: 700,
                  marginBottom: "var(--space-sm)",
                }}
              >
                How it works
              </h2>
              <p style={{ color: "var(--color-text-secondary)", fontSize: "1rem" }}>
                Six steps from upload to results.
              </p>
            </motion.div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(280px, 1fr))",
                gap: "var(--space-xl)",
              }}
            >
              {steps.map((step, i) => (
                <motion.div
                  key={step.title}
                  custom={i}
                  variants={fadeUp}
                  initial="hidden"
                  whileInView="visible"
                  viewport={{ once: true }}
                  className="card"
                  style={{
                    padding: "var(--space-xl)",
                    textAlign: "center",
                  }}
                >
                  <div
                    style={{
                      fontSize: "2rem",
                      fontWeight: 700,
                      color: "var(--color-primary)",
                      marginBottom: "var(--space-lg)",
                    }}
                  >
                    {String(i + 1).padStart(2, '0')}
                  </div>
                  <h3
                    className="font-display"
                    style={{
                      fontSize: "1.125rem",
                      fontWeight: 600,
                      marginBottom: "var(--space-sm)",
                    }}
                  >
                    {step.title}
                  </h3>
                  <p
                    style={{
                      color: "var(--color-text-secondary)",
                      fontSize: "0.875rem",
                      lineHeight: 1.6,
                    }}
                  >
                    {step.desc}
                  </p>
                </motion.div>
              ))}
            </div>
          </div>
        </section>

        {/* ═══ Features ═══ */}
        <section style={{ padding: "var(--space-3xl) 0" }}>
          <div className="container-main">
            <motion.div
              initial={{ opacity: 0 }}
              whileInView={{ opacity: 1 }}
              viewport={{ once: true }}
              style={{ textAlign: "center", marginBottom: "var(--space-2xl)" }}
            >
              <h2
                className="font-display"
                style={{
                  fontSize: "1.75rem",
                  fontWeight: 700,
                  marginBottom: "var(--space-sm)",
                }}
              >
                Built for thoughtful hiring
              </h2>
              <p style={{ color: "var(--color-text-secondary)", fontSize: "1rem" }}>
                Every feature designed to remove bias and surface real talent.
              </p>
            </motion.div>

            <div
              style={{
                display: "grid",
                gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))",
                gap: "var(--space-xl)",
              }}
            >
              {features.map((feature, i) => (
                <motion.div
                  key={feature.title}
                  custom={i}
                  variants={fadeUp}
                  initial="hidden"
                  whileInView="visible"
                  viewport={{ once: true }}
                  style={{
                    padding: "var(--space-xl)",
                    borderRadius: "var(--radius-lg)",
                    border: "1px solid var(--color-border-subtle)",
                  }}
                >
                  <feature.icon
                    size={22}
                    color="var(--color-primary)"
                    style={{ marginBottom: "var(--space-md)" }}
                  />
                  <h3
                    style={{
                      fontSize: "1rem",
                      fontWeight: 600,
                      marginBottom: "var(--space-xs)",
                    }}
                  >
                    {feature.title}
                  </h3>
                  <p
                    style={{
                      color: "var(--color-text-secondary)",
                      fontSize: "0.875rem",
                      lineHeight: 1.6,
                    }}
                  >
                    {feature.desc}
                  </p>
                </motion.div>
              ))}
            </div>
          </div>
        </section>

        {/* ═══ CTA ═══ */}
        <section
          style={{
            padding: "var(--space-3xl) 0",
            textAlign: "center",
          }}
        >
          <div className="container-main">
            <motion.div
              initial={{ opacity: 0, y: 16 }}
              whileInView={{ opacity: 1, y: 0 }}
              viewport={{ once: true }}
              style={{
                background:
                  "linear-gradient(135deg, var(--color-primary) 0%, #1a4a7a 50%, var(--color-accent) 150%)",
                borderRadius: "var(--radius-xl)",
                padding: "var(--space-3xl) var(--space-xl)",
                color: "white",
              }}
            >
              <h2
                className="font-display"
                style={{
                  fontSize: "1.75rem",
                  fontWeight: 700,
                  marginBottom: "var(--space-md)",
                }}
              >
                Ready to screen smarter?
              </h2>
              <p
                style={{
                  fontSize: "1rem",
                  opacity: 0.85,
                  maxWidth: 480,
                  margin: "0 auto var(--space-xl)",
                  lineHeight: 1.6,
                }}
              >
                Upload your first batch of CVs and see ranked results in minutes,
                not hours.
              </p>
              <Link
                href="/analyze"
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 8,
                  background: "white",
                  color: "var(--color-primary)",
                  padding: "12px 28px",
                  borderRadius: "var(--radius-md)",
                  fontWeight: 600,
                  fontSize: "0.9375rem",
                  textDecoration: "none",
                  transition: "transform var(--duration-normal) var(--ease-out)",
                }}
                onMouseEnter={(e) => (e.currentTarget.style.transform = "translateY(-1px)")}
                onMouseLeave={(e) => (e.currentTarget.style.transform = "translateY(0)")}
              >
                Get Started <ArrowRight size={18} />
              </Link>
            </motion.div>
          </div>
        </section>
      </main>
      <Footer />
    </>
  );
}
