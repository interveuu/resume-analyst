/**
 * API client for the Interveuu FastAPI backend.
 *
 * All calls go through this module so the base URL, error handling,
 * and response typing are centralized in one place.
 */

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "";

/* ─── Types ─── */

export interface Education {
  degree: string;
  field: string;
  institution: string;
}

export interface CandidateProfile {
  name: string;
  years_of_experience: number;
  technical_skills: string[];
  soft_skills: string[];
  education: Education[];
  certifications: string[];
  companies: string[];
  job_titles: string[];
  employment_gaps_months: number;
  locations: string[];
}

export interface EvaluationDetails {
  skills_score: number;
  experience_score: number;
  education_score: number;
  soft_skills_score: number;
  growth_potential_score: number;
  overall_score: number;
  strengths: string[];
  gaps: string[];
  risk_factors: string[];
  recommendation: string;
  reasoning: string;
}

export interface CandidateResult {
  name: string;
  final_score: number;
  recommendation: string;
  details: EvaluationDetails;
  embedding_similarity: number;
  candidate_profile: CandidateProfile | null;
}

export interface DynamicWeights {
  skills: number;
  experience: number;
  education: number;
  soft_skills: number;
  growth: number;
}

export interface JDProfile {
  must_have_skills: string[];
  nice_to_have_skills: string[];
  min_years_experience: number;
  ideal_years_experience: number;
  preferred_education: string;
  emphasis_type: string;
  required_certifications: string[];
  dynamic_weights: DynamicWeights;
}

export interface AnalysisResult {
  timestamp: string;
  job_title: string;
  jd_text: string;
  jd_preview: string;
  jd_profile: JDProfile;
  total_candidates: number;
  candidates: CandidateResult[];
}

export interface ResultSummary {
  id: string;
  timestamp: string;
  job_title: string;
  total_candidates: number;
  jd_preview: string;
}

/* ─── API functions ─── */

export async function checkHealth(): Promise<{
  status: string;
  version: string;
  backend_available: boolean;
}> {
  const res = await fetch(`${API_BASE}/api/health`);
  if (!res.ok) throw new Error("Backend unreachable");
  return res.json();
}

export async function runAnalysis(
  jdText: string,
  jobTitle: string,
  files: File[]
): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append("jd_text", jdText);
  formData.append("job_title", jobTitle);
  files.forEach((file) => formData.append("cvs", file));

  const res = await fetch(`${API_BASE}/api/analyze`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(err.detail || `Analysis failed (${res.status})`);
  }

  return res.json();
}

export interface ProgressEvent {
  type: 'progress' | 'complete' | 'error';
  stage?: string;
  current?: number;
  total?: number;
  message?: string;
  result?: AnalysisResult;
}

export async function runAnalysisStream(
  jdText: string,
  jobTitle: string,
  files: File[],
  onProgress: (event: ProgressEvent) => void
): Promise<AnalysisResult> {
  const formData = new FormData();
  formData.append("jd_text", jdText);
  formData.append("job_title", jobTitle);
  files.forEach((file) => formData.append("cvs", file));

  const res = await fetch(`${API_BASE}/api/analyze-stream`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({ detail: "Unknown error" }));
    throw new Error(err.detail || `Analysis failed (${res.status})`);
  }

  const reader = res.body?.getReader();
  if (!reader) throw new Error("Stream not available");

  const decoder = new TextDecoder();
  let buffer = "";
  let finalResult: AnalysisResult | null = null;

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split("\n");
    buffer = lines.pop() || "";

    for (const line of lines) {
      if (line.startsWith("data: ")) {
        try {
          const event: ProgressEvent = JSON.parse(line.slice(6));
          onProgress(event);
          if (event.type === "complete" && event.result) {
            finalResult = event.result;
          }
          if (event.type === "error") {
            throw new Error(event.message || "Analysis failed");
          }
        } catch (e) {
          if (e instanceof Error && e.message !== "Analysis failed") {
            console.warn("Failed to parse SSE event:", line);
          } else {
            throw e;
          }
        }
      }
    }
  }

  if (!finalResult) {
    throw new Error("Stream ended without result. Falling back to standard analysis.");
  }

  return finalResult;
}

export async function parseJD(jdText: string): Promise<JDProfile> {
  const formData = new FormData();
  formData.append("jd_text", jdText);

  const res = await fetch(`${API_BASE}/api/parse-jd`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) throw new Error("JD parsing failed");
  return res.json();
}

export async function parseCV(file: File): Promise<{ filename: string; text: string }> {
  const formData = new FormData();
  formData.append("cv", file);

  const res = await fetch(`${API_BASE}/api/parse-cv`, {
    method: "POST",
    body: formData,
  });

  if (!res.ok) throw new Error(`CV parsing failed for ${file.name}`);
  return res.json();
}

export interface CandidateInput {
  name: string;
  text: string;
}

export interface ChunkMatch {
  candidate_name: string;
  chunk_text: string;
  embedding_similarity: number;
}

export async function retrieveTopChunks(
  jdText: string,
  candidates: CandidateInput[],
  k: number = 30
): Promise<{ chunks: ChunkMatch[] }> {
  const res = await fetch(`${API_BASE}/api/retrieve-top-chunks`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ jd_text: jdText, candidates, k }),
  });

  if (!res.ok) throw new Error("Semantic chunk retrieval failed");
  return res.json();
}

export async function evaluateCandidate(
  jdText: string,
  jdProfile: JDProfile,
  candidateName: string,
  cvText: string,
  chunkText: string,
  embeddingSimilarity: number
): Promise<CandidateResult> {
  const res = await fetch(`${API_BASE}/api/evaluate-candidate`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      jd_text: jdText,
      jd_profile: jdProfile,
      candidate_name: candidateName,
      cv_text: cvText,
      chunk_text: chunkText,
      embedding_similarity: embeddingSimilarity,
    }),
  });

  if (!res.ok) throw new Error(`Evaluation failed for ${candidateName}`);
  return res.json();
}

export function saveResultToHistory(result: AnalysisResult): void {
  if (typeof window === "undefined") return;
  try {
    const history = JSON.parse(localStorage.getItem("cv_analyzer_history") || "[]");
    const filtered = history.filter((item: any) => item.timestamp !== result.timestamp);
    filtered.unshift(result);
    localStorage.setItem("cv_analyzer_history", JSON.stringify(filtered.slice(0, 50)));
  } catch (e) {
    console.error("Failed to save evaluation to local storage", e);
  }
}

export async function listResults(): Promise<ResultSummary[]> {
  if (typeof window === "undefined") return [];
  try {
    const history = JSON.parse(localStorage.getItem("cv_analyzer_history") || "[]");
    return history.map((item: any) => ({
      id: item.timestamp,
      timestamp: item.timestamp,
      job_title: item.job_title,
      total_candidates: item.total_candidates,
      jd_preview: item.jd_preview || "",
    }));
  } catch (e) {
    console.error("Failed to load results from local storage", e);
    return [];
  }
}

export async function getResult(resultId: string): Promise<AnalysisResult> {
  if (typeof window === "undefined") throw new Error("Client side only");
  const history = JSON.parse(localStorage.getItem("cv_analyzer_history") || "[]");
  const found = history.find((item: any) => item.timestamp === resultId);
  if (!found) throw new Error("Result not found in history");
  return found;
}
