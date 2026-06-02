"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { motion } from "framer-motion";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import { listResults, getResult } from "@/lib/api";
import type { ResultSummary } from "@/lib/api";
import { Clock, Users, ChevronRight, Inbox, Briefcase } from "lucide-react";

export default function HistoryPage() {
  const router = useRouter();
  const [results, setResults] = useState<ResultSummary[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    loadResults();
  }, []);

  const loadResults = async () => {
    setLoading(true);
    try {
      const data = await listResults();
      setResults(data);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load history");
    } finally {
      setLoading(false);
    }
  };

  const handleSelect = async (id: string) => {
    try {
      const data = await getResult(id);
      sessionStorage.setItem("analysis_result", JSON.stringify(data));
      router.push("/results");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to load result");
    }
  };

  const formatTimestamp = (ts: string) => {
    // "20260511_224125" → "May 11, 2026 at 10:41 PM"
    if (ts.length >= 15) {
      const y = ts.slice(0, 4);
      const m = ts.slice(4, 6);
      const d = ts.slice(6, 8);
      const h = ts.slice(9, 11);
      const min = ts.slice(11, 13);
      const date = new Date(`${y}-${m}-${d}T${h}:${min}:00`);
      return date.toLocaleDateString("en-US", {
        month: "short",
        day: "numeric",
        year: "numeric",
        hour: "numeric",
        minute: "2-digit",
      });
    }
    return ts;
  };

  return (
    <>
      <Navbar />
      <main style={{ padding: "var(--space-2xl) 0 var(--space-4xl)" }}>
        <div className="container-main" style={{ maxWidth: 800 }}>
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            style={{ marginBottom: "var(--space-2xl)" }}
          >
            <h1
              className="font-display"
              style={{
                fontSize: "2rem",
                fontWeight: 700,
                marginBottom: "var(--space-sm)",
              }}
            >
              Past Evaluations
            </h1>
            <p style={{ color: "var(--color-text-secondary)", fontSize: "1rem" }}>
              Review and revisit previous analysis results.
            </p>
          </motion.div>

          {error && (
            <div
              style={{
                padding: "var(--space-md) var(--space-lg)",
                background: "var(--color-no-bg)",
                border: "1px solid var(--color-no-border)",
                borderRadius: "var(--radius-md)",
                color: "var(--color-no)",
                fontSize: "0.875rem",
                marginBottom: "var(--space-lg)",
              }}
            >
              {error}
            </div>
          )}

          {loading ? (
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "var(--space-md)",
              }}
            >
              {[1, 2, 3].map((i) => (
                <div
                  key={i}
                  className="skeleton"
                  style={{ height: 80, borderRadius: "var(--radius-lg)" }}
                />
              ))}
            </div>
          ) : results.length === 0 ? (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              className="card-static"
              style={{
                padding: "var(--space-3xl)",
                textAlign: "center",
              }}
            >
              <Inbox
                size={48}
                color="var(--color-text-muted)"
                style={{ marginBottom: "var(--space-md)" }}
              />
              <h3
                style={{
                  fontSize: "1.125rem",
                  fontWeight: 600,
                  marginBottom: "var(--space-sm)",
                }}
              >
                No evaluations yet
              </h3>
              <p
                style={{
                  color: "var(--color-text-muted)",
                  fontSize: "0.875rem",
                  marginBottom: "var(--space-lg)",
                }}
              >
                Run your first analysis to see results here.
              </p>
              <button
                onClick={() => router.push("/analyze")}
                className="btn-primary"
              >
                Start Analyzing
              </button>
            </motion.div>
          ) : (
            <div
              style={{
                display: "flex",
                flexDirection: "column",
                gap: "var(--space-md)",
              }}
            >
              {results.map((r, i) => (
                <motion.div
                  key={r.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  transition={{ delay: i * 0.05 }}
                  className="card"
                  onClick={() => handleSelect(r.id)}
                  style={{
                    padding: "var(--space-lg) var(--space-xl)",
                    display: "flex",
                    alignItems: "center",
                    justifyContent: "space-between",
                    cursor: "pointer",
                  }}
                >
                  <div>
                    <div>
                      <div
                        style={{
                          marginBottom: "var(--space-sm)",
                          display: "flex",
                          alignItems: "center",
                          gap: "var(--space-sm)",
                        }}
                      >
                        <Briefcase size={16} color="var(--color-text-muted)" />
                        <span style={{ fontSize: "1rem", fontWeight: 600 }}>
                          {r.job_title || "Unknown Job"}
                        </span>
                      </div>
                      <div
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: "var(--space-sm)",
                          marginBottom: 4,
                        }}
                      >
                        <Clock size={14} color="var(--color-text-muted)" />
                        <span style={{ fontSize: "0.875rem", fontWeight: 500 }}>
                          {formatTimestamp(r.timestamp)}
                        </span>
                      </div>
                    </div>
                    <div
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: "var(--space-md)",
                      }}
                    >
                      <span
                        style={{
                          display: "flex",
                          alignItems: "center",
                          gap: 4,
                          fontSize: "0.8125rem",
                          color: "var(--color-text-secondary)",
                        }}
                      >
                        <Users size={13} />
                        {r.total_candidates} candidate
                        {r.total_candidates !== 1 ? "s" : ""}
                      </span>
                      <span
                        style={{
                          fontSize: "0.8125rem",
                          color: "var(--color-text-muted)",
                          maxWidth: 320,
                          overflow: "hidden",
                          textOverflow: "ellipsis",
                          whiteSpace: "nowrap",
                        }}
                      >
                        {r.jd_preview}
                      </span>
                    </div>
                  </div>
                  <ChevronRight size={18} color="var(--color-text-muted)" />
                </motion.div>
              ))}
            </div>
          )}
        </div>
      </main>
      <Footer />
    </>
  );
}
