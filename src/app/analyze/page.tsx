"use client";

import { useState } from "react";
import { motion, AnimatePresence } from "framer-motion";
import { useRouter } from "next/navigation";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import FileUpload from "@/components/FileUpload";
import Badge from "@/components/Badge";
import RichTextEditor from "@/components/RichTextEditor";
import { parseJD, parseCV, retrieveTopChunks, evaluateCandidate, saveResultToHistory, runAnalysisStream } from "@/lib/api";
import type { JDProfile, AnalysisResult } from "@/lib/api";
import { Loader2, Wand2, FileSearch } from "lucide-react";

export default function AnalyzePage() {
  const router = useRouter();
  const [jobTitle, setJobTitle] = useState("");
  const [jdText, setJdText] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [jdProfile, setJdProfile] = useState<JDProfile | null>(null);
  const [isParsingJD, setIsParsingJD] = useState(false);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [progressStage, setProgressStage] = useState("");
  const [progressCurrent, setProgressCurrent] = useState(0);
  const [progressTotal, setProgressTotal] = useState(0);
  const [progressMessage, setProgressMessage] = useState("");

  // Parse JD preview
  const handleParseJD = async () => {
    if (!jdText || jdText.trim().length < 20) return;
    setIsParsingJD(true);
    setError(null);
    try {
      const profile = await parseJD(jdText);
      setJdProfile(profile);
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Failed to parse JD");
    } finally {
      setIsParsingJD(false);
    }
  };

  // Run full analysis with client-side parallel orchestration
  const handleAnalyze = async () => {
    if (!jdText || files.length === 0 || !jobTitle.trim()) return;
    setIsAnalyzing(true);
    setError(null);
    setProgressStage("");
    setProgressCurrent(0);
    setProgressTotal(0);
    setProgressMessage("");
    
    try {
      if (files.length <= 5) {
        // Use efficient server-side streaming analysis for small batches
        try {
          const result = await runAnalysisStream(
            jdText,
            jobTitle,
            files,
            (event) => {
              if (event.type === "progress") {
                setProgressStage(event.stage || "");
                setProgressCurrent(event.current || 0);
                setProgressTotal(event.total || 0);
                setProgressMessage(event.message || "");
              } else if (event.type === "error") {
                setError(event.message || "Analysis failed");
              }
            }
          );
          sessionStorage.setItem("analysis_result", JSON.stringify(result));
          sessionStorage.setItem("analysis_job_title", jobTitle);
          saveResultToHistory(result);
          router.push("/results");
          return;
        } catch (e: unknown) {
          console.warn("Server-side analysis failed, falling back to client-side orchestration...", e);
          // Fall back to client-side orchestration below
        }
      }

      // Step 1: Parse JD
      setProgressStage("jd_parsing");
      setProgressMessage("Analyzing job description...");
      let activeJDProfile = jdProfile;
      if (!activeJDProfile) {
        activeJDProfile = await parseJD(jdText);
        setJdProfile(activeJDProfile);
      }
      
      // Step 2: Parse CVs in batches of 10
      setProgressStage("parsing");
      setProgressTotal(files.length);
      setProgressCurrent(0);
      setProgressMessage(`Parsing ${files.length} CVs...`);
      
      const parsedCVs: { name: string; text: string }[] = [];
      let parsedCount = 0;
      
      const parseBatch = async (batch: File[]) => {
        await Promise.all(
          batch.map(async (file) => {
            try {
              const res = await parseCV(file);
              parsedCVs.push({ name: file.name, text: res.text });
            } catch (e) {
              console.error(`Failed to parse CV ${file.name}:`, e);
            } finally {
              parsedCount++;
              setProgressCurrent(parsedCount);
              setProgressMessage(`Parsed ${parsedCount}/${files.length} CVs...`);
            }
          })
        );
      };

      for (let i = 0; i < files.length; i += 10) {
        const batch = files.slice(i, i + 10);
        await parseBatch(batch);
      }

      if (parsedCVs.length === 0) {
        throw new Error("Could not parse text from any of the uploaded CVs.");
      }

      // Step 3: Semantic match chunks retrieval
      setProgressStage("embedding");
      setProgressCurrent(0);
      setProgressTotal(1);
      setProgressMessage("Retrieving matching candidates via semantic search...");
      
      // Retrieve top 30 chunks (or max 50 for larger uploads)
      const k = Math.min(50, Math.max(20, files.length * 2));
      const retrieveRes = await retrieveTopChunks(jdText, parsedCVs, k);
      const chunks = retrieveRes.chunks;

      if (!chunks || chunks.length === 0) {
        throw new Error("No candidate matches found in semantic retrieval.");
      }

      // Find unique candidates in the top retrieved chunks
      const uniqueCandidateNames = Array.from(new Set(chunks.map((c) => c.candidate_name)));
      
      const candidatesToEvaluate = uniqueCandidateNames.map((name) => {
        const matchedChunks = chunks.filter((c) => c.candidate_name === name);
        const bestChunk = matchedChunks[0]; // first has highest similarity
        const fullCvText = parsedCVs.find((c) => c.name === name)?.text || "";
        return {
          name,
          cvText: fullCvText,
          chunkText: bestChunk.chunk_text,
          embeddingSimilarity: bestChunk.embedding_similarity,
        };
      });

      // Step 4: Evaluate candidates in parallel (concurrency of 5)
      setProgressStage("evaluating");
      setProgressTotal(candidatesToEvaluate.length);
      setProgressCurrent(0);
      setProgressMessage(`Starting AI evaluations for ${candidatesToEvaluate.length} candidates...`);

      const evaluatedResults: any[] = [];
      let evaluatedCount = 0;

      const evaluateBatch = async (batch: typeof candidatesToEvaluate) => {
        await Promise.all(
          batch.map(async (candidate) => {
            try {
              const res = await evaluateCandidate(
                jdText,
                activeJDProfile!,
                candidate.name,
                candidate.cvText,
                candidate.chunkText,
                candidate.embeddingSimilarity
              );
              evaluatedResults.push(res);
            } catch (e) {
              console.error(`Failed to evaluate candidate ${candidate.name}:`, e);
            } finally {
              evaluatedCount++;
              setProgressCurrent(evaluatedCount);
              setProgressMessage(`Evaluated ${evaluatedCount}/${candidatesToEvaluate.length} candidates...`);
            }
          })
        );
      };

      for (let i = 0; i < candidatesToEvaluate.length; i += 5) {
        const batch = candidatesToEvaluate.slice(i, i + 5);
        await evaluateBatch(batch);
      }

      if (evaluatedResults.length === 0) {
        throw new Error("All candidate evaluations failed.");
      }

      // Step 5: Normalize embedding similarity and compute final score
      const similarities = evaluatedResults.map((r) => r.embedding_similarity);
      const minSim = similarities.length > 0 ? Math.min(...similarities) : 0;
      const maxSim = similarities.length > 0 ? Math.max(...similarities) : 1;
      const simRange = maxSim - minSim || 1.0;

      const finalCandidates = evaluatedResults.map((r) => {
        const normSim = maxSim === minSim ? 1.0 : (r.embedding_similarity - minSim) / simRange;
        const details = r.details;
        const dw = activeJDProfile!.dynamic_weights;

        const calcLlmScore = (
          (details.skills_score * dw.skills) +
          (details.experience_score * dw.experience) +
          (details.education_score * dw.education) +
          (details.soft_skills_score * dw.soft_skills) +
          (details.growth_potential_score * dw.growth)
        );

        let boostedLlmScore = calcLlmScore;
        if (calcLlmScore >= 7.0) {
          const boostFactor = 1.0 + 0.08 * (calcLlmScore - 7.0);
          boostedLlmScore = Math.min(10.0, calcLlmScore * boostFactor);
        }

        // Final score: 30% similarity, 70% LLM score
        const finalScore = Math.min(10.0, Math.max(0.0, 3.0 * normSim + 0.7 * boostedLlmScore));

        let rec = "NOT_A_FIT";
        if (finalScore >= 8.0) rec = "STRONG_MATCH";
        else if (finalScore >= 6.0) rec = "MATCH";
        else if (finalScore >= 4.0) rec = "WEAK_MATCH";

        return {
          ...r,
          final_score: Math.round(finalScore * 100) / 100,
          recommendation: rec,
          details: {
            ...details,
            overall_score: Math.round(calcLlmScore * 100) / 100,
            recommendation: rec,
          },
        };
      });

      // Rank by final score descending
      finalCandidates.sort((a, b) => b.final_score - a.final_score);

      // Create final AnalysisResult payload
      const timestamp = new Date().toISOString().replace(/[-T:]/g, "").slice(0, 15); // e.g. "20260512_231500"
      const result: AnalysisResult = {
        timestamp,
        job_title: jobTitle,
        jd_text: jdText,
        jd_preview: jdText.replace(/<[^>]+>/g, "").slice(0, 200) + "...",
        jd_profile: activeJDProfile!,
        total_candidates: finalCandidates.length,
        candidates: finalCandidates,
      };

      // Save to sessionStorage (for results rendering) and localStorage (for history list)
      sessionStorage.setItem("analysis_result", JSON.stringify(result));
      sessionStorage.setItem("analysis_job_title", jobTitle);
      saveResultToHistory(result);

      router.push("/results");
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Analysis failed");
    } finally {
      setIsAnalyzing(false);
    }
  };

  return (
    <>
      <Navbar />
      <main style={{ padding: "var(--space-2xl) 0 var(--space-4xl)" }}>
        <div className="container-main" style={{ maxWidth: 800 }}>
          {/* Header */}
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
              New Analysis
            </h1>
            <p style={{ color: "var(--color-text-secondary)", fontSize: "1rem" }}>
              Paste a job description and upload candidate CVs to get AI-powered evaluations.
            </p>
          </motion.div>

          {/* Job Title Input */}
          <motion.section
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.05 }}
            className="card-static"
            style={{
              padding: "var(--space-xl)",
              marginBottom: "var(--space-lg)",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: "var(--space-lg)",
              }}
            >
              <div>
                <h2
                  className="font-display"
                  style={{
                    fontSize: "1.125rem",
                    fontWeight: 600,
                    marginBottom: 2,
                  }}
                >
                  Job Title
                </h2>
                <p style={{ fontSize: "0.8125rem", color: "var(--color-text-muted)" }}>
                  Name this analysis for future reference
                </p>
              </div>
            </div>
            <input
              type="text"
              placeholder="e.g., Senior Frontend Engineer, Product Manager, Data Scientist..."
              value={jobTitle}
              onChange={(e) => setJobTitle(e.target.value)}
              className="input-field"
              style={{
                width: "100%",
                padding: "var(--space-md)",
                fontSize: "1rem",
                borderRadius: "var(--radius-md)",
                border: "1px solid var(--color-border)",
                backgroundColor: "var(--color-surface)",
                color: "var(--color-text)",
                fontFamily: "'Inter', sans-serif",
              }}
            />
          </motion.section>

          {/* Step 1: JD */}
          <motion.section
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.1 }}
            className="card-static"
            style={{
              padding: "var(--space-xl)",
              marginBottom: "var(--space-lg)",
            }}
          >
            <div
              style={{
                display: "flex",
                alignItems: "center",
                justifyContent: "space-between",
                marginBottom: "var(--space-lg)",
              }}
            >
              <div>
                <h2
                  className="font-display"
                  style={{
                    fontSize: "1.125rem",
                    fontWeight: 600,
                    marginBottom: 2,
                  }}
                >
                  1. Job Description
                </h2>
                <p style={{ fontSize: "0.8125rem", color: "var(--color-text-muted)" }}>
                  Paste the full JD for accurate evaluation
                </p>
              </div>
              <button
                onClick={handleParseJD}
                disabled={isParsingJD || isAnalyzing || jdText.trim().length < 20}
                className="btn-secondary"
                style={{
                  padding: "8px 16px",
                  fontSize: "0.8125rem",
                  display: "flex",
                  alignItems: "center",
                  gap: 6,
                }}
              >
                {isParsingJD ? (
                  <Loader2 size={14} className="animate-spin" style={{ animation: "spin 1s linear infinite" }} />
                ) : (
                  <FileSearch size={14} />
                )}
                Preview JD
              </button>
            </div>

            <RichTextEditor
              value={jdText}
              onChange={setJdText}
              placeholder="Paste the complete job description here..."
            />

            {/* JD Preview Panel */}
            <AnimatePresence>
              {jdProfile && (
                <motion.div
                  initial={{ opacity: 0, height: 0 }}
                  animate={{ opacity: 1, height: "auto" }}
                  exit={{ opacity: 0, height: 0 }}
                  style={{
                    marginTop: "var(--space-lg)",
                    padding: "var(--space-lg)",
                    background: "var(--color-surface-alt)",
                    borderRadius: "var(--radius-md)",
                    border: "1px solid var(--color-border-subtle)",
                  }}
                >
                  <div
                    style={{
                      display: "flex",
                      alignItems: "center",
                      gap: 8,
                      marginBottom: "var(--space-md)",
                    }}
                  >
                    <Wand2 size={16} color="var(--color-accent)" />
                    <span
                      style={{
                        fontSize: "0.875rem",
                        fontWeight: 600,
                        color: "var(--color-text)",
                      }}
                    >
                      JD Analysis
                    </span>
                    <Badge text={jdProfile.emphasis_type} variant="tech" />
                  </div>

                  <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "var(--space-lg)" }}>
                    <div>
                      <p
                        style={{
                          fontSize: "0.75rem",
                          fontWeight: 600,
                          color: "var(--color-text-muted)",
                          textTransform: "uppercase",
                          letterSpacing: "0.05em",
                          marginBottom: "var(--space-sm)",
                        }}
                      >
                        Must-Have Skills
                      </p>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                        {jdProfile.must_have_skills.map((s) => (
                          <Badge key={s} text={s} variant="tech" />
                        ))}
                      </div>
                    </div>
                    <div>
                      <p
                        style={{
                          fontSize: "0.75rem",
                          fontWeight: 600,
                          color: "var(--color-text-muted)",
                          textTransform: "uppercase",
                          letterSpacing: "0.05em",
                          marginBottom: "var(--space-sm)",
                        }}
                      >
                        Nice-to-Have
                      </p>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 4 }}>
                        {jdProfile.nice_to_have_skills.map((s) => (
                          <Badge key={s} text={s} variant="soft" />
                        ))}
                      </div>
                    </div>
                  </div>

                  {/* Weights preview */}
                  <div style={{ marginTop: "var(--space-lg)" }}>
                    <p
                      style={{
                        fontSize: "0.75rem",
                        fontWeight: 600,
                        color: "var(--color-text-muted)",
                        textTransform: "uppercase",
                        letterSpacing: "0.05em",
                        marginBottom: "var(--space-sm)",
                      }}
                    >
                      Scoring Weights
                    </p>
                    <div style={{ display: "flex", gap: "var(--space-md)", flexWrap: "wrap" }}>
                      {Object.entries(jdProfile.dynamic_weights).map(([key, val]) => (
                        <div key={key} style={{ fontSize: "0.8125rem" }}>
                          <span style={{ color: "var(--color-text-secondary)", textTransform: "capitalize" }}>
                            {key.replace("_", " ")}
                          </span>{" "}
                          <span style={{ fontWeight: 600 }}>{(val * 100).toFixed(0)}%</span>
                        </div>
                      ))}
                    </div>
                  </div>
                </motion.div>
              )}
            </AnimatePresence>
          </motion.section>

          {/* Step 2: Upload CVs */}
          <motion.section
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.2 }}
            className="card-static"
            style={{
              padding: "var(--space-xl)",
              marginBottom: "var(--space-lg)",
            }}
          >
            <h2
              className="font-display"
              style={{
                fontSize: "1.125rem",
                fontWeight: 600,
                marginBottom: 2,
              }}
            >
              2. Candidate CVs
            </h2>
            <p
              style={{
                fontSize: "0.8125rem",
                color: "var(--color-text-muted)",
                marginBottom: "var(--space-lg)",
              }}
            >
              Upload one or more CVs to evaluate
            </p>

            <FileUpload files={files} onChange={setFiles} />
          </motion.section>

          {/* Error */}
          <AnimatePresence>
            {error && (
              <motion.div
                initial={{ opacity: 0, y: -8 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -8 }}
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
              </motion.div>
            )}
          </AnimatePresence>

          {/* Submit */}
          <motion.div
            initial={{ opacity: 0, y: 12 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.3 }}
          >
            <button
              onClick={handleAnalyze}
              disabled={isAnalyzing || !jdText.trim() || files.length === 0 || !jobTitle.trim()}
              className="btn-primary"
              style={{
                width: "100%",
                padding: "16px",
                fontSize: "1rem",
                display: "flex",
                alignItems: "center",
                justifyContent: "center",
                gap: 10,
              }}
            >
              {isAnalyzing ? (
                <>
                  <Loader2 size={20} style={{ animation: "spin 1s linear infinite" }} />
                  Analyzing {files.length} CV{files.length !== 1 ? "s" : ""}...
                </>
              ) : (
                <>
                  Run Analysis
                  <span
                    style={{
                      fontSize: "0.8125rem",
                      opacity: 0.8,
                    }}
                  >
                    ({files.length} file{files.length !== 1 ? "s" : ""})
                  </span>
                </>
              )}
            </button>
          </motion.div>
        </div>
      </main>
      <Footer />

      {/* Loading Modal */}
      <AnimatePresence>
        {isAnalyzing && (
          <motion.div
            initial={{ opacity: 0 }}
            animate={{ opacity: 1 }}
            exit={{ opacity: 0 }}
            style={{
              position: "fixed",
              top: 0,
              left: 0,
              right: 0,
              bottom: 0,
              backgroundColor: "rgba(0, 0, 0, 0.5)",
              display: "flex",
              alignItems: "center",
              justifyContent: "center",
              zIndex: 1000,
              backdropFilter: "blur(4px)",
            }}
          >
            <motion.div
              initial={{ opacity: 0, scale: 0.95, y: 20 }}
              animate={{ opacity: 1, scale: 1, y: 0 }}
              exit={{ opacity: 0, scale: 0.95, y: 20 }}
              transition={{ duration: 0.3 }}
              style={{
                background: "var(--color-surface)",
                borderRadius: "var(--radius-lg)",
                padding: "var(--space-3xl) var(--space-2xl)",
                boxShadow: "var(--shadow-xl)",
                maxWidth: 520,
                width: "90%",
                textAlign: "center",
              }}
            >
              <div style={{ marginBottom: "var(--space-2xl)" }}>
                <motion.div
                  animate={{ rotate: 360 }}
                  transition={{ duration: 2, repeat: Infinity, ease: "linear" }}
                  style={{
                    display: "inline-block",
                    marginBottom: "var(--space-lg)",
                  }}
                >
                  <Loader2
                    size={48}
                    color="var(--color-primary)"
                    style={{ animation: "spin 2s linear infinite" }}
                  />
                </motion.div>
              </div>

              <h2
                className="font-display"
                style={{
                  fontSize: "1.5rem",
                  fontWeight: 700,
                  marginBottom: "var(--space-md)",
                  color: "var(--color-text)",
                }}
              >
                Analyzing {files.length} Candidate{files.length !== 1 ? "s" : ""}
              </h2>

              {/* Progress message */}
              <p
                style={{
                  fontSize: "1rem",
                  color: "var(--color-text-secondary)",
                  marginBottom: "var(--space-lg)",
                  lineHeight: 1.6,
                  minHeight: "1.6em",
                }}
              >
                {progressMessage || "Initializing pipeline..."}
              </p>

              {/* Progress bar */}
              {progressTotal > 0 && (
                <div
                  style={{
                    marginBottom: "var(--space-lg)",
                    padding: "0 var(--space-md)",
                  }}
                >
                  <div
                    style={{
                      width: "100%",
                      height: 6,
                      borderRadius: 3,
                      background: "var(--color-surface-alt)",
                      overflow: "hidden",
                    }}
                  >
                    <motion.div
                      initial={{ width: 0 }}
                      animate={{
                        width: `${Math.min(100, (progressCurrent / progressTotal) * 100)}%`,
                      }}
                      transition={{ duration: 0.3, ease: "easeOut" }}
                      style={{
                        height: "100%",
                        borderRadius: 3,
                        background: "linear-gradient(90deg, var(--color-primary), var(--color-accent))",
                      }}
                    />
                  </div>
                  <p
                    style={{
                      fontSize: "0.75rem",
                      color: "var(--color-text-muted)",
                      marginTop: 6,
                    }}
                  >
                    {progressCurrent} / {progressTotal}
                  </p>
                </div>
              )}

              {/* Stage steps */}
              <div
                style={{
                  padding: "var(--space-lg)",
                  background: "var(--color-surface-alt)",
                  borderRadius: "var(--radius-md)",
                  border: "1px solid var(--color-border-subtle)",
                  textAlign: "left",
                }}
              >
                <p
                  style={{
                    fontSize: "0.75rem",
                    fontWeight: 600,
                    color: "var(--color-text-muted)",
                    textTransform: "uppercase",
                    letterSpacing: "0.05em",
                    marginBottom: "var(--space-sm)",
                  }}
                >
                  Pipeline Progress
                </p>
                {[
                  { key: "uploading", label: "Uploading files" },
                  { key: "parsing", label: "Parsing CVs" },
                  { key: "extracting", label: "Extracting profiles" },
                  { key: "embedding", label: "Creating embeddings" },
                  { key: "jd_parsing", label: "Analyzing job description" },
                  { key: "evaluating", label: "AI evaluation & scoring" },
                ].map((step) => {
                  const stages = ["uploading", "parsing", "extracting", "splitting", "embedding", "jd_parsing", "retrieving", "evaluating"];
                  const currentIdx = stages.indexOf(progressStage);
                  const stepIdx = stages.indexOf(step.key);
                  const isDone = currentIdx > stepIdx;
                  const isActive = progressStage === step.key;

                  return (
                    <div
                      key={step.key}
                      style={{
                        display: "flex",
                        alignItems: "center",
                        gap: 8,
                        padding: "4px 0",
                        fontSize: "0.8125rem",
                        color: isDone
                          ? "var(--color-yes)"
                          : isActive
                          ? "var(--color-accent)"
                          : "var(--color-text-muted)",
                        fontWeight: isActive ? 600 : 400,
                        transition: "all 0.3s ease",
                      }}
                    >
                      <span style={{ width: 18, textAlign: "center" }}>
                        {isDone ? "✓" : isActive ? "⟳" : "○"}
                      </span>
                      {step.label}
                    </div>
                  );
                })}
              </div>

              <p
                style={{
                  fontSize: "0.75rem",
                  color: "var(--color-text-muted)",
                  marginTop: "var(--space-lg)",
                }}
              >
                Please don&apos;t close this window
              </p>
            </motion.div>
          </motion.div>
        )}
      </AnimatePresence>

      {/* Spin animation for loader */}
      <style jsx global>{`
        @keyframes spin {
          from { transform: rotate(0deg); }
          to { transform: rotate(360deg); }
        }
      `}</style>
    </>
  );
}
