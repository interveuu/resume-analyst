"""
Pydantic models for the Interveuu CV Analyzer API.

These models define the request/response schemas used across all endpoints.
They mirror the data structures from the original Streamlit app but add
strict validation and clear documentation.
"""

from typing import List, Optional, Dict
from pydantic import BaseModel, Field


# ──────────────────────────────────────────────────────────────────────────────
# Education & Profile sub-models
# ──────────────────────────────────────────────────────────────────────────────

class Education(BaseModel):
    degree: str = "Unknown"
    field: str = "Unknown"
    institution: str = "Unknown"


class CandidateProfile(BaseModel):
    """Structured profile extracted from a CV."""
    name: str
    years_of_experience: float = 0
    technical_skills: List[str] = Field(default_factory=list)
    soft_skills: List[str] = Field(default_factory=list)
    education: List[Education] = Field(default_factory=list)
    certifications: List[str] = Field(default_factory=list)
    companies: List[str] = Field(default_factory=list)
    job_titles: List[str] = Field(default_factory=list)
    employment_gaps_months: int = 0
    locations: List[str] = Field(default_factory=list)


# ──────────────────────────────────────────────────────────────────────────────
# Evaluation detail models
# ──────────────────────────────────────────────────────────────────────────────

class EvaluationDetails(BaseModel):
    """LLM-generated evaluation breakdown for a candidate."""
    skills_score: float = 0
    experience_score: float = 0
    education_score: float = 0
    soft_skills_score: float = 0
    growth_potential_score: float = 0
    overall_score: float = 0
    strengths: List[str] = Field(default_factory=list)
    gaps: List[str] = Field(default_factory=list)
    risk_factors: List[str] = Field(default_factory=list)
    recommendation: str = "NOT_A_FIT"
    reasoning: str = ""


class CandidateResult(BaseModel):
    """Full evaluation result for a single candidate."""
    name: str
    final_score: float
    recommendation: str
    details: EvaluationDetails
    embedding_similarity: float
    candidate_profile: Optional[CandidateProfile] = None


# ──────────────────────────────────────────────────────────────────────────────
# JD profile
# ──────────────────────────────────────────────────────────────────────────────

class DynamicWeights(BaseModel):
    skills: float = 0.30
    experience: float = 0.25
    education: float = 0.15
    soft_skills: float = 0.15
    growth: float = 0.15


class JDProfile(BaseModel):
    """Parsed job description profile with dynamic scoring weights."""
    must_have_skills: List[str] = Field(default_factory=list)
    nice_to_have_skills: List[str] = Field(default_factory=list)
    min_years_experience: int = 0
    ideal_years_experience: int = 0
    preferred_education: str = "Not specified"
    emphasis_type: str = "balanced"
    required_certifications: List[str] = Field(default_factory=list)
    dynamic_weights: DynamicWeights = Field(default_factory=DynamicWeights)


# ──────────────────────────────────────────────────────────────────────────────
# Top-level analysis result (the full evaluation JSON)
# ──────────────────────────────────────────────────────────────────────────────

class AnalysisResult(BaseModel):
    """Complete analysis result returned after processing."""
    timestamp: str
    jd_preview: str
    jd_profile: JDProfile
    total_candidates: int
    candidates: List[CandidateResult]


# ──────────────────────────────────────────────────────────────────────────────
# Request models
# ──────────────────────────────────────────────────────────────────────────────

class AnalysisRequest(BaseModel):
    """Request body for starting a new analysis (JD text only — CVs sent as files)."""
    jd_text: str = Field(..., min_length=20, description="Full job description text")


class HealthResponse(BaseModel):
    status: str = "ok"
    version: str = "1.0.0"
    backend_available: bool = True
