"""
FastAPI Backend — Interveuu CV Analyzer

This module exposes the ML pipeline from main.py and entity_extractor.py
as REST API endpoints for the Next.js frontend to consume.

Endpoints:
  GET  /api/health          → Health check
  POST /api/analyze          → Run full analysis pipeline (JD + CVs)
  GET  /api/results          → List saved evaluation results
  GET  /api/results/{id}     → Fetch a specific evaluation result
  POST /api/parse-jd         → Parse JD only (quick preview)
"""

import os
import sys
import json
import tempfile
import glob
from datetime import datetime
from typing import List

import asyncio

from fastapi import FastAPI, UploadFile, File, Form, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, StreamingResponse
from dotenv import load_dotenv

# Add parent directory to path so we can import main.py & entity_extractor.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

load_dotenv(os.path.join(os.path.dirname(__file__), "..", ".env"))

from backend.models import (
    HealthResponse,
    AnalysisResult,
    JDProfile,
)

# ──────────────────────────────────────────────────────────────────────────────
# App initialization
# ──────────────────────────────────────────────────────────────────────────────

app = FastAPI(
    title="Interveuu CV Analyzer API",
    description="AI-powered CV screening and candidate evaluation",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:3001",
        "http://127.0.0.1:3001",
        "http://localhost:3002",
        "http://127.0.0.1:3002",
        "http://localhost:3003",
        "http://127.0.0.1:3003",
        "http://localhost:3004",
        "http://127.0.0.1:3004",
        "http://localhost:3005",
        "http://127.0.0.1:3005",
        "http://localhost:3006",
        "http://127.0.0.1:3006",
        "http://localhost:3007",
        "http://127.0.0.1:3007",
        "http://localhost:3008",
        "http://127.0.0.1:3008",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ──────────────────────────────────────────────────────────────────────────────
# Lazy-import pipeline modules (they depend on API keys)
# ──────────────────────────────────────────────────────────────────────────────

_pipeline_modules = None


def _get_pipeline():
    """Lazy-load the ML pipeline modules to avoid import errors on startup."""
    global _pipeline_modules
    if _pipeline_modules is not None:
        return _pipeline_modules

    try:
        from backend.main import (
            load_cvs_from_folder,
            split_docs,
            create_vectorstore,
            retrieve,
            evaluate_candidates,
            rank,
            html_to_plain_text,
        )
        from backend.entity_extractor import parse_jd_profile

        _pipeline_modules = {
            "load_cvs_from_folder": load_cvs_from_folder,
            "split_docs": split_docs,
            "create_vectorstore": create_vectorstore,
            "retrieve": retrieve,
            "evaluate_candidates": evaluate_candidates,
            "rank": rank,
            "parse_jd_profile": parse_jd_profile,
            "html_to_plain_text": html_to_plain_text,
        }
        return _pipeline_modules
    except Exception as e:
        print(f"[WARN] Failed to load pipeline modules: {e}")
        return None


# ──────────────────────────────────────────────────────────────────────────────
# Results directory
# ──────────────────────────────────────────────────────────────────────────────

RESULTS_DIR = os.path.join(os.path.dirname(__file__), "..", "results")


# ──────────────────────────────────────────────────────────────────────────────
# Endpoints
# ──────────────────────────────────────────────────────────────────────────────

@app.get("/api/health", response_model=HealthResponse)
def health_check():
    """Health check endpoint."""
    pipeline = _get_pipeline()
    return HealthResponse(
        status="ok",
        version="1.0.0",
        backend_available=pipeline is not None,
    )


@app.post("/api/analyze")
async def run_analysis(
    jd_text: str = Form(..., description="Full job description text"),
    job_title: str = Form(..., description="Job title"),
    cvs: List[UploadFile] = File(..., description="CV files (PDF/DOCX)"),
):
    """
    Run the full CV analysis pipeline.

    Accepts a job description (as form text) and multiple CV files,
    processes them through the LangChain pipeline, and returns
    ranked evaluation results.
    """
    pipeline = _get_pipeline()
    if pipeline is None:
        raise HTTPException(
            status_code=503,
            detail="ML pipeline is not available. Check API keys and dependencies.",
        )

    # Extract plain text from HTML (if jd_text contains HTML from rich editor)
    # Keep the original HTML for display, but use plain text for processing
    jd_text_display = jd_text
    jd_text_plain = pipeline["html_to_plain_text"](jd_text)
    
    if not jd_text_plain or len(jd_text_plain.strip()) < 20:
        raise HTTPException(status_code=400, detail="Job description is too short.")

    if not cvs:
        raise HTTPException(status_code=400, detail="At least one CV file is required.")

    # Validate file types
    allowed_extensions = {".pdf", ".docx"}
    for cv in cvs:
        ext = os.path.splitext(cv.filename or "")[1].lower()
        if ext not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {cv.filename}. Only PDF and DOCX are allowed.",
            )

    try:
        with tempfile.TemporaryDirectory() as temp_dir:
            # Save uploaded files to temp directory
            for cv in cvs:
                file_path = os.path.join(temp_dir, cv.filename)
                content = await cv.read()
                with open(file_path, "wb") as f:
                    f.write(content)

            # Run pipeline
            docs, candidate_profiles = pipeline["load_cvs_from_folder"](
                temp_dir, jd_text=jd_text_plain
            )
            if not docs:
                raise HTTPException(
                    status_code=422,
                    detail="Could not extract text from the uploaded CVs.",
                )

            chunks = pipeline["split_docs"](docs)
            vectorstore = pipeline["create_vectorstore"](chunks)
            jd_profile = pipeline["parse_jd_profile"](jd_text_plain)

            retrieved_docs = pipeline["retrieve"](vectorstore, jd_text_plain, k=20)
            final_scores = pipeline["evaluate_candidates"](
                retrieved_docs, jd_text_plain, jd_profile, candidate_profiles
            )
            ranking = pipeline["rank"](final_scores)

            # Format output
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            data = {
                "timestamp": timestamp,
                "job_title": job_title,
                "jd_text": jd_text_display,
                "jd_preview": jd_text_plain[:200] + "...",
                "jd_profile": jd_profile,
                "total_candidates": len(ranking),
                "candidates": [],
            }
            for r in ranking:
                data["candidates"].append(
                    {
                        "name": r["candidate_name"],
                        "final_score": round(r["final_score"], 2),
                        "recommendation": r.get("recommendation", "NOT_A_FIT"),
                        "details": r.get("llm_result", {}),
                        "embedding_similarity": round(r["embedding_similarity"], 3),
                        "candidate_profile": r.get("candidate_profile", {}),
                    }
                )

            # Also save to results directory
            os.makedirs(RESULTS_DIR, exist_ok=True)
            output_file = os.path.join(RESULTS_DIR, f"evaluation_{timestamp}.json")
            with open(output_file, "w", encoding="utf-8") as f:
                json.dump(data, f, indent=2, ensure_ascii=False)

            return JSONResponse(content=data)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Analysis failed: {str(e)}")


@app.post("/api/analyze-stream")
async def run_analysis_stream(
    jd_text: str = Form(..., description="Full job description text"),
    job_title: str = Form(..., description="Job title"),
    cvs: List[UploadFile] = File(..., description="CV files (PDF/DOCX)"),
):
    """
    Run the full CV analysis pipeline with Server-Sent Events (SSE) progress.
    
    Streams real-time progress updates as the pipeline processes CVs.
    Each SSE event has format: {"stage": str, "current": int, "total": int, "message": str}
    Final event contains the complete analysis result.
    """
    pipeline = _get_pipeline()
    if pipeline is None:
        raise HTTPException(
            status_code=503,
            detail="ML pipeline is not available. Check API keys and dependencies.",
        )

    jd_text_display = jd_text
    jd_text_plain = pipeline["html_to_plain_text"](jd_text)

    if not jd_text_plain or len(jd_text_plain.strip()) < 20:
        raise HTTPException(status_code=400, detail="Job description is too short.")

    if not cvs:
        raise HTTPException(status_code=400, detail="At least one CV file is required.")

    if len(cvs) > 200:
        raise HTTPException(status_code=400, detail="Maximum 200 CV files per analysis.")

    # Validate file types and sizes
    allowed_extensions = {".pdf", ".docx"}
    max_file_size = 10 * 1024 * 1024  # 10MB
    for cv in cvs:
        ext = os.path.splitext(cv.filename or "")[1].lower()
        if ext not in allowed_extensions:
            raise HTTPException(
                status_code=400,
                detail=f"Unsupported file type: {cv.filename}. Only PDF and DOCX are allowed.",
            )

    # Read all files into memory before streaming (to avoid async issues in sync pipeline)
    file_contents = {}
    for cv in cvs:
        content = await cv.read()
        if len(content) > max_file_size:
            raise HTTPException(
                status_code=400,
                detail=f"File too large: {cv.filename} ({len(content) / 1024 / 1024:.1f}MB). Max 10MB.",
            )
        file_contents[cv.filename] = content

    async def event_stream():
        """Generator that yields SSE events as the pipeline progresses."""
        progress_events = []
        
        def progress_callback(stage, current, total, message):
            progress_events.append({
                "stage": stage,
                "current": current,
                "total": total,
                "message": message,
            })
        
        try:
            with tempfile.TemporaryDirectory() as temp_dir:
                # Save files
                progress_callback("uploading", 0, len(file_contents), "Saving uploaded files...")
                for filename, content in file_contents.items():
                    file_path = os.path.join(temp_dir, filename)
                    with open(file_path, "wb") as f:
                        f.write(content)
                progress_callback("uploading", len(file_contents), len(file_contents), "Files saved")
                
                # Yield initial progress
                for evt in progress_events:
                    yield f"data: {json.dumps({'type': 'progress', **evt})}\n\n"
                progress_events.clear()
                
                # Parse CVs
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'parsing', 'current': 0, 'total': len(file_contents), 'message': 'Loading and parsing CVs...'})}\n\n"
                
                loop = asyncio.get_event_loop()
                docs, candidate_profiles = await loop.run_in_executor(
                    None, lambda: pipeline["load_cvs_from_folder"](temp_dir, jd_text=jd_text_plain, progress_callback=progress_callback)
                )
                
                for evt in progress_events:
                    yield f"data: {json.dumps({'type': 'progress', **evt})}\n\n"
                progress_events.clear()
                
                if not docs:
                    yield f"data: {json.dumps({'type': 'error', 'message': 'Could not extract text from CVs.'})}\n\n"
                    return

                # Split & embed
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'splitting', 'current': 0, 'total': 1, 'message': 'Splitting documents into chunks...'})}\n\n"
                chunks = await loop.run_in_executor(None, pipeline["split_docs"], docs)
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'splitting', 'current': 1, 'total': 1, 'message': f'{len(chunks)} chunks created'})}\n\n"
                
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'embedding', 'current': 0, 'total': len(chunks), 'message': 'Creating embeddings (checking cache)...'})}\n\n"
                vectorstore = await loop.run_in_executor(
                    None, lambda: pipeline["create_vectorstore"](chunks, progress_callback=progress_callback)
                )
                
                for evt in progress_events:
                    yield f"data: {json.dumps({'type': 'progress', **evt})}\n\n"
                progress_events.clear()
                
                # Parse JD
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'jd_parsing', 'current': 0, 'total': 1, 'message': 'Analyzing job description...'})}\n\n"
                jd_profile = await loop.run_in_executor(
                    None, pipeline["parse_jd_profile"], jd_text_plain
                )
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'jd_parsing', 'current': 1, 'total': 1, 'message': 'JD analysis complete'})}\n\n"
                
                # Retrieve
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'retrieving', 'current': 0, 'total': 1, 'message': 'Retrieving relevant matches...'})}\n\n"
                retrieved_docs = await loop.run_in_executor(
                    None, lambda: pipeline["retrieve"](vectorstore, jd_text_plain, k=20)
                )
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'retrieving', 'current': 1, 'total': 1, 'message': f'{len(retrieved_docs)} matches found'})}\n\n"
                
                # Evaluate
                yield f"data: {json.dumps({'type': 'progress', 'stage': 'evaluating', 'current': 0, 'total': len(retrieved_docs), 'message': 'Starting AI evaluation...'})}\n\n"
                final_scores = await loop.run_in_executor(
                    None, lambda: pipeline["evaluate_candidates"](
                        retrieved_docs, jd_text_plain, jd_profile, candidate_profiles, progress_callback
                    )
                )
                
                for evt in progress_events:
                    yield f"data: {json.dumps({'type': 'progress', **evt})}\n\n"
                progress_events.clear()
                
                # Rank
                ranking = pipeline["rank"](final_scores)
                
                # Format output
                timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                data = {
                    "timestamp": timestamp,
                    "job_title": job_title,
                    "jd_text": jd_text_display,
                    "jd_preview": jd_text_plain[:200] + "...",
                    "jd_profile": jd_profile,
                    "total_candidates": len(ranking),
                    "candidates": [],
                }
                for r in ranking:
                    data["candidates"].append({
                        "name": r["candidate_name"],
                        "final_score": round(r["final_score"], 2),
                        "recommendation": r.get("recommendation", "NOT_A_FIT"),
                        "details": r.get("llm_result", {}),
                        "embedding_similarity": round(r["embedding_similarity"], 3),
                        "candidate_profile": r.get("candidate_profile", {}),
                    })
                
                # Save results
                os.makedirs(RESULTS_DIR, exist_ok=True)
                output_file = os.path.join(RESULTS_DIR, f"evaluation_{timestamp}.json")
                with open(output_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2, ensure_ascii=False)
                
                yield f"data: {json.dumps({'type': 'complete', 'result': data})}\n\n"
                
        except Exception as e:
            yield f"data: {json.dumps({'type': 'error', 'message': str(e)})}\n\n"

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


from pydantic import BaseModel

class CandidateInput(BaseModel):
    name: str
    text: str

class RetrieveChunksRequest(BaseModel):
    jd_text: str
    candidates: List[CandidateInput]
    k: int = 30

class EvaluateCandidateRequest(BaseModel):
    jd_text: str
    jd_profile: dict
    candidate_name: str
    cv_text: str
    chunk_text: str
    embedding_similarity: float


@app.post("/api/parse-cv")
async def parse_cv(cv: UploadFile = File(...)):
    """
    Parse a single PDF/DOCX CV file and return its raw text.
    """
    allowed_extensions = {".pdf", ".docx"}
    ext = os.path.splitext(cv.filename or "")[1].lower()
    if ext not in allowed_extensions:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type: {cv.filename}. Only PDF and DOCX are allowed.",
        )

    try:
        with tempfile.NamedTemporaryFile(suffix=ext, delete=False) as temp_file:
            content = await cv.read()
            temp_file.write(content)
            temp_file_path = temp_file.name

        try:
            from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader
            if ext == ".pdf":
                loader = PyPDFLoader(temp_file_path)
            else:
                loader = Docx2txtLoader(temp_file_path)

            docs = loader.load()
            text = "\n".join([doc.page_content for doc in docs])
            return {"filename": cv.filename, "text": text}
        finally:
            if os.path.exists(temp_file_path):
                os.remove(temp_file_path)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to parse CV: {str(e)}")


@app.post("/api/retrieve-top-chunks")
def retrieve_top_chunks(req: RetrieveChunksRequest):
    """
    Split CV texts into chunks, embed them, and retrieve top chunks.
    Uses exact cosine similarity via numpy for serverless compatibility.
    """
    pipeline = _get_pipeline()
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not loaded")

    if not req.candidates:
        return {"chunks": []}

    try:
        from langchain_core.documents import Document
        from langchain_openai import OpenAIEmbeddings
        from backend.embedding_cache import get_embedding_cache
        import numpy as np

        docs = []
        for candidate in req.candidates:
            doc = Document(page_content=candidate.text, metadata={"candidate_name": candidate.name})
            # We split each document individually using recursive splitter logic
            docs.extend(pipeline["split_docs"]([doc]))

        if not docs:
            return {"chunks": []}

        cache = get_embedding_cache()
        embeddings_model = OpenAIEmbeddings(model="text-embedding-3-small")

        jd_embedding = cache.get_embedding(req.jd_text)
        if jd_embedding is None:
            jd_embedding = np.array(embeddings_model.embed_query(req.jd_text))
            cache.store_embedding(req.jd_text, jd_embedding, "text-embedding-3-small")

        chunk_texts = [c.page_content for c in docs]
        chunk_embeddings = cache.get_or_embed_batch(
            chunk_texts, embeddings_model, model_name="text-embedding-3-small"
        )

        similarities = []
        for i, vec in enumerate(chunk_embeddings):
            dot_product = np.dot(vec, jd_embedding)
            norm_vec = np.linalg.norm(vec)
            norm_jd = np.linalg.norm(jd_embedding)
            sim = dot_product / (norm_vec * norm_jd) if norm_vec > 0 and norm_jd > 0 else 0
            
            docs[i].metadata["embedding_similarity"] = float(sim)
            similarities.append((float(sim), docs[i]))

        similarities.sort(key=lambda x: x[0], reverse=True)

        # Ensure we get the best chunk for each candidate to evaluate everyone
        seen_candidates = set()
        best_chunks = []
        for sim, chunk in similarities:
            name = chunk.metadata.get("candidate_name", "Unknown")
            if name not in seen_candidates:
                seen_candidates.add(name)
                best_chunks.append((sim, chunk))

        result_chunks = []
        for sim, chunk in best_chunks:
            result_chunks.append({
                "candidate_name": chunk.metadata.get("candidate_name", "Unknown"),
                "chunk_text": chunk.page_content,
                "embedding_similarity": sim
            })

        return {"chunks": result_chunks}
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Retrieval failed: {str(e)}")


@app.post("/api/evaluate-candidate")
def evaluate_candidate(req: EvaluateCandidateRequest):
    """
    Run LLM profile extraction and detailed evaluation for a single candidate.
    """
    pipeline = _get_pipeline()
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not loaded")

    try:
        from backend.entity_extractor import extract_candidate_profile
        from langchain_openai import ChatOpenAI
        from langchain_core.messages import SystemMessage, HumanMessage
        import json

        # 1. Extract profile
        candidate_profile = extract_candidate_profile(
            cv_text=req.cv_text,
            candidate_name=req.candidate_name,
            jd_text=req.jd_text
        )

        # 2. Run LLM evaluation
        llm = ChatOpenAI(model="gpt-4o-mini", temperature=0)
        llm_score_weights = req.jd_profile.get("dynamic_weights", {
            "skills": 0.30,
            "experience": 0.25,
            "education": 0.15,
            "soft_skills": 0.15,
            "growth": 0.15
        })

        template = """You are an expert technical recruiter with 15+ years of experience in talent acquisition and hiring decisions.

Your task is to evaluate a candidate CV against a specific Job Description using a comprehensive, data-driven approach.

---

## EVALUATION FRAMEWORK

### Job Description Context:
{jd_text}

### Candidate CV Extract:
{cv_text}

---

## SCORING INSTRUCTIONS

Analyze the candidate systematically across the following dimensions:

### 1. TECHNICAL SKILLS MATCH (0-10)
**Scoring Rubric:**
- 9-10: Exact match with most required technologies. Deep expertise evident.
- 7-8: Strong match with 80%+ of core skills. Some secondary skills missing.
- 5-6: Moderate match. 50-70% of required skills present.
- 3-4: Limited match. Only 30-50% of skills aligned.
- 1-2: Minimal relevance. Few required skills evident.
- 0: No relevant technical skills mentioned.

**Evaluation Focus:**
- Programming languages mentioned in JD
- Relevant frameworks and tools
- Database and infrastructure technologies
- Evidence of hands-on experience (projects, roles)

### 2. PROFESSIONAL EXPERIENCE RELEVANCE (0-10)
**Scoring Rubric:**
- 9-10: 8+ years directly relevant experience with clear progression in similar roles.
- 7-8: 5-8 years relevant experience with demonstrated expertise.
- 5-6: 2-5 years relevant experience with some adjacent exposure.
- 3-4: Some relevant experience mixed with other domains (>30% relevant).
- 1-2: Minimal relevant experience (<20% of career relevant).
- 0: No relevant work history.

**Evaluation Focus:**
- Years in similar roles/companies
- Industry alignment (SaaS, fintech, enterprise, startup, etc.)
- Demonstrated impact and responsibilities
- Career progression and growth trajectory

### 3. EDUCATIONAL FIT (0-10)
**Scoring Rubric:**
- 9-10: Degree in Computer Science/Engineering/related field + relevant certifications/advanced degrees.
- 7-8: Degree in Computer Science or related technical field.
- 5-6: Degree in STEM field or equivalent demonstrated experience.
- 3-4: Some formal education + significant self-taught/bootcamp credentials.
- 1-2: Non-technical background with some certifications/courses.
- 0: No formal technical education mentioned.

**Evaluation Focus:**
- Academic credentials (BS, MS, PhD, bootcamps)
- Relevant certifications (AWS, GCP, etc.)
- Continuous learning (courses, training)

### 4. CULTURAL & SOFT SKILLS (0-10)
**Scoring Rubric:**
- 9-10: Evidence of leadership, teamwork, communication in complex environments.
- 7-8: Strong evidence of collaboration and communication skills.
- 5-6: Moderate evidence of soft skills; mostly technical focus.
- 3-4: Limited evidence of teamwork or communication.
- 1-2: Minimal evidence of soft skills.
- 0: No evidence.

**Evaluation Focus:**
- Team collaboration and cross-functional work
- Communication and presentation skills
- Leadership or mentoring experience
- Problem-solving approach and initiative

### 5. GROWTH POTENTIAL (0-10)
**Scoring Rubric:**
- 9-10: Clear pattern of rapid skill acquisition and career progression.
- 7-8: Consistent growth; takes on increasingly complex challenges.
- 5-6: Stable career with occasional skill development.
- 3-4: Limited growth trajectory; stays in similar roles.
- 1-2: Stagnant career profile.
- 0: Unclear or negative trajectory.

**Evaluation Focus:**
- Career progression timeline
- Diverse experience and skill expansion
- Evidence of learning new technologies
- Ambition and drive

---

## REASONING PROCESS

Before providing scores, outline your analysis:
1. [STRENGTHS] What specific aspects make this candidate suitable?
2. [GAPS] What required qualifications are missing?
3. [RISK FACTORS] Any concerns or red flags?
4. [OVERALL ASSESSMENT] Synthesize into a hiring recommendation

---

## OUTPUT FORMAT

Return ONLY a valid JSON object (no markdown formatting) with this exact structure:

{{
  "skills_score": <0-10>,
  "experience_score": <0-10>,
  "education_score": <0-10>,
  "soft_skills_score": <0-10>,
  "growth_potential_score": <0-10>,
  "overall_score": <1-10>,
  "strengths": ["specific strength 1", "specific strength 2", "specific strength 3"],
  "gaps": ["specific gap 1", "specific gap 2"],
  "risk_factors": ["risk factor 1", "risk factor 2"],
  "recommendation": "STRONG_MATCH|MATCH|WEAK_MATCH|NOT_A_FIT",
  "reasoning": "2-3 sentence executive summary explaining the overall assessment"
}}

**Scoring Notes:**
- Provide your best estimation for overall_score - it will be recalculated and verified precisely by the final engine incorporating {skills_w}% skills + {exp_w}% experience + {edu_w}% education + {soft_w}% soft skills + {growth_w}% growth
- Base recommendation on your estimation: 8+ = STRONG_MATCH, 6-7.9 = MATCH, 4-5.9 = WEAK_MATCH, <4 = NOT_A_FIT
- Be objective and specific; avoid generic statements
- All fields are required; do not omit any field
- Use lowercase for all JSON keys

---

CRITICAL: Return ONLY valid JSON. No additional text before or after."""

        template = template.replace("{skills_w}", str(int(llm_score_weights.get("skills", 0.30) * 100)))
        template = template.replace("{exp_w}", str(int(llm_score_weights.get("experience", 0.25) * 100)))
        template = template.replace("{edu_w}", str(int(llm_score_weights.get("education", 0.15) * 100)))
        template = template.replace("{soft_w}", str(int(llm_score_weights.get("soft_skills", 0.15) * 100)))
        template = template.replace("{growth_w}", str(int(llm_score_weights.get("growth", 0.15) * 100)))

        prompt_val = template.format(
            cv_text=req.chunk_text,
            jd_text=req.jd_text
        )

        res = llm.invoke([
            SystemMessage(content="You are an expert technical recruiter and system scorer. Return valid JSON only."),
            HumanMessage(content=prompt_val)
        ])

        output_text = res.content.strip()
        if output_text.startswith("```json"):
            output_text = output_text[7:]
        if output_text.startswith("```"):
            output_text = output_text[3:]
        if output_text.endswith("```"):
            output_text = output_text[:-3]
        output_text = output_text.strip()

        llm_result = json.loads(output_text)
        
        # Calculate raw_llm_score
        calc_llm_score = (
            (llm_result.get("skills_score", 0) * llm_score_weights.get("skills", 0.30)) +
            (llm_result.get("experience_score", 0) * llm_score_weights.get("experience", 0.25)) +
            (llm_result.get("education_score", 0) * llm_score_weights.get("education", 0.15)) +
            (llm_result.get("soft_skills_score", 0) * llm_score_weights.get("soft_skills", 0.15)) +
            (llm_result.get("growth_potential_score", 0) * llm_score_weights.get("growth", 0.15))
        )
        llm_result["overall_score"] = calc_llm_score

        return {
            "name": req.candidate_name,
            "final_score": 0.0, # Placeholder, will be normalized and recalculated on client side
            "recommendation": llm_result.get("recommendation", "NOT_A_FIT"),
            "details": llm_result,
            "embedding_similarity": req.embedding_similarity,
            "candidate_profile": candidate_profile
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Candidate evaluation failed: {str(e)}")


@app.post("/api/parse-jd")
def parse_jd(jd_text: str = Form(...)):
    """
    Quick JD parsing — returns the structured JDProfile without running
    the full evaluation pipeline. Useful for previewing weights and
    required skills before uploading CVs.
    """
    pipeline = _get_pipeline()
    if pipeline is None:
        raise HTTPException(status_code=503, detail="Pipeline not available.")

    try:
        # Extract plain text from HTML if needed
        jd_text_plain = pipeline["html_to_plain_text"](jd_text)
        jd_profile = pipeline["parse_jd_profile"](jd_text_plain)
        return JSONResponse(content=jd_profile)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"JD parsing failed: {str(e)}")


@app.get("/api/results")
def list_results():
    """List all saved evaluation results (metadata only)."""
    if not os.path.exists(RESULTS_DIR):
        return JSONResponse(content=[])

    results = []
    for filepath in sorted(
        glob.glob(os.path.join(RESULTS_DIR, "evaluation_*.json")), reverse=True
    ):
        try:
            with open(filepath, "r", encoding="utf-8") as f:
                data = json.load(f)
            results.append(
                {
                    "id": os.path.basename(filepath).replace(".json", ""),
                    "timestamp": data.get("timestamp", ""),
                    "job_title": data.get("job_title", "Unknown Job"),
                    "total_candidates": data.get("total_candidates", 0),
                    "jd_preview": data.get("jd_preview", "")[:100],
                }
            )
        except Exception:
            continue

    return JSONResponse(content=results)


@app.get("/api/results/{result_id}")
def get_result(result_id: str):
    """Fetch a specific evaluation result by ID."""
    filepath = os.path.join(RESULTS_DIR, f"{result_id}.json")
    if not os.path.exists(filepath):
        raise HTTPException(status_code=404, detail="Result not found.")

    try:
        with open(filepath, "r", encoding="utf-8") as f:
            data = json.load(f)
        return JSONResponse(content=data)
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Failed to read result: {str(e)}")
