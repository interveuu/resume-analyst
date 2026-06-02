"""
Recruiter system for shortlisting candidates

1. Upload CVs -> Parse text -> Chunk -> Extract structured data
2. Embed CVs
3. Compare with JD (semantic + LLM scoring)
4. Rank candidates
5. Return shortlist + reasoning
"""

import os
import json
import numpy as np
import re
import html
import hashlib
from dotenv import load_dotenv
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime

from langchain_community.document_loaders import PyPDFLoader, Docx2txtLoader
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langchain_openai import OpenAIEmbeddings, ChatOpenAI
from langchain_community.vectorstores import FAISS
from langchain_core.prompts import PromptTemplate
from langchain_classic.chains import LLMChain

# Entity extraction module (Claude-based structured extraction)
from entity_extractor import (
    extract_candidate_profile,
    extract_profiles_batch,
    parse_jd_profile,
    calculate_dynamic_weights,
    skill_normalization,
)

# Embedding cache for cost-efficient re-processing
from embedding_cache import get_embedding_cache

# Load environment variables
load_dotenv()

# --- CONFIGURATION CONSTANTS ---
CONFIG = {
    "EMBEDDING_MODEL": "text-embedding-3-small",
    "LLM_MODEL": "gpt-4o-mini",
    "LLM_TEMPERATURE": 0,  # Deterministic evaluation
    "CHUNK_SIZE": 1000,
    "CHUNK_OVERLAP": 200,
    "TOP_K_RETRIEVAL": 20,
    "TOP_K_RESULTS": 10,
    "SCORE_WEIGHTS": {
        "embedding_similarity": 0.3,
        "llm_score": 0.7
    },
    "LLM_SCORE_WEIGHTS": {
        "skills": 0.30,
        "experience": 0.25,
        "education": 0.15,
        "soft_skills": 0.15,
        "growth": 0.15
    }
}

# --- Utility Functions ---

def html_to_plain_text(html_str):
    """Convert HTML to plain text, preserving structure."""
    if not html_str:
        return ""
    
    # Decode HTML entities
    text = html.unescape(html_str)
    
    # Replace common HTML tags with line breaks/spaces
    text = re.sub(r'<br\s*/?>', '\n', text)
    text = re.sub(r'</p>', '\n', text)
    text = re.sub(r'<li>', '• ', text)
    text = re.sub(r'</li>', '\n', text)
    
    # Remove all HTML tags
    text = re.sub(r'<[^>]+>', '', text)
    
    # Clean up whitespace
    lines = text.split('\n')
    lines = [line.strip() for line in lines if line.strip()]
    text = '\n'.join(lines)
    
    return text

# --- Functions ---

def load_cvs_from_folder(folder_path, jd_text="", progress_callback=None):
    """Loads all PDF/DOCX CVs from a folder and extracts structured profiles."""
    docs = []
    if not os.path.exists(folder_path):
        os.makedirs(folder_path)
        print(f"Created folder {folder_path}. Please place CVs in this folder.")
        return [], {}

    print(f"Loading CVs from {folder_path}...")
    
    # Count total CV files for progress reporting
    cv_files = [f for f in os.listdir(folder_path) if f.lower().endswith(('.pdf', '.docx'))]
    total_files = len(cv_files)
    loaded_count = 0
    
    for file in os.listdir(folder_path):
        path = os.path.join(folder_path, file)
        loader = None
        
        if file.lower().endswith(".pdf"):
            loader = PyPDFLoader(path)
        elif file.lower().endswith(".docx"):
            loader = Docx2txtLoader(path)
        else:
            continue
        
        try:
            loaded_docs = loader.load()
            # Add metadata for candidate name
            for doc in loaded_docs:
                doc.metadata["candidate_name"] = file
            docs.extend(loaded_docs)
            loaded_count += 1
            print(f"  [OK] Loaded: {file} ({loaded_count}/{total_files})")
            if progress_callback:
                progress_callback("parsing", loaded_count, total_files, f"Loaded {file}")
        except Exception as e:
            print(f"  [ERR] Error loading {file}: {e}")

    # --- Extract structured CandidateProfiles ---
    candidate_profiles = {}
    if docs:
        try:
            candidate_profiles = extract_profiles_batch(docs, jd_text=jd_text, progress_callback=progress_callback)
            print(f"  [EXTRACT] Extracted {len(candidate_profiles)} candidate profiles")
        except Exception as e:
            print(f"  [WARN] Profile extraction failed (non-fatal): {e}")

    return docs, candidate_profiles

def split_docs(docs):
    """Splits documents into smaller chunks."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=CONFIG["CHUNK_SIZE"],
        chunk_overlap=CONFIG["CHUNK_OVERLAP"]
    )
    return splitter.split_documents(docs)

def create_vectorstore(chunks, progress_callback=None):
    """Creates a vectorstore from document chunks with embedding caching.
    
    Uses EmbeddingCache to avoid re-embedding previously seen text chunks.
    Only new/unseen chunks are sent to the OpenAI API.
    """
    if not chunks:
        return None
    
    cache = get_embedding_cache()
    embeddings_model = OpenAIEmbeddings(model=CONFIG["EMBEDDING_MODEL"])
    
    # Extract texts and metadata
    texts = [chunk.page_content for chunk in chunks]
    metadatas = [chunk.metadata for chunk in chunks]
    
    print(f"Creating embeddings for {len(texts)} chunks (checking cache)...")
    if progress_callback:
        progress_callback("embedding", 0, len(texts), "Checking embedding cache...")
    
    # Use cache-aware batch embedding
    vectors = cache.get_or_embed_batch(
        texts, embeddings_model, model_name=CONFIG["EMBEDDING_MODEL"]
    )
    
    if progress_callback:
        progress_callback("embedding", len(texts), len(texts), cache.get_stats_summary())
    
    # Build FAISS index from pre-computed vectors
    text_embedding_pairs = list(zip(texts, [v.tolist() for v in vectors]))
    vectorstore = FAISS.from_embeddings(
        text_embedding_pairs,
        embeddings_model,
        metadatas=metadatas,
    )
    
    print(f"  {cache.get_stats_summary()}")
    return vectorstore

def load_jd(file_path):
    """Loads the Job Description and parses it into a JDProfile with dynamic weights."""
    if not os.path.exists(file_path):
        with open(file_path, "w") as f:
            f.write("Software Engineer with 5 years of experience in Python, AI, and Machine Learning.")
        print(f"Created dummy JD at {file_path}. Please update it.")
    
    jd_text = open(file_path, "r", encoding='utf-8', errors='ignore').read()

    # --- NEW: Parse JD into structured JDProfile ---
    jd_profile = None
    try:
        jd_profile = parse_jd_profile(jd_text)
        emphasis = jd_profile.get("emphasis_type", "balanced")
        dw = jd_profile.get("dynamic_weights", {})
        print(f"  [JD] JD emphasis: {emphasis}")
        print(f"  [JD] Dynamic weights: {json.dumps(dw)}")
    except Exception as e:
        print(f"  [WARN] JD parsing failed (non-fatal): {e}")

    return jd_text, jd_profile

def retrieve(vectorstore, query, k=None):
    """Retrieves the top chunk for each candidate based on JD."""
    if not vectorstore:
        return []
    
    try:
        # Retrieve all chunks from the vector store sorted by similarity
        num_docs = len(vectorstore.docstore._dict)
    except Exception:
        num_docs = 1000
        
    print(f"Retrieving top matches from vectorstore of size {num_docs}...")
    all_matched = vectorstore.similarity_search(query, k=num_docs)
    
    # Keep only the best chunk per candidate to ensure all candidates are evaluated
    seen_candidates = set()
    best_docs = []
    for doc in all_matched:
        name = doc.metadata.get("candidate_name", "Unknown")
        if name not in seen_candidates:
            seen_candidates.add(name)
            best_docs.append(doc)
            
    print(f"Retrieved best chunk for each of the {len(best_docs)} candidates.")
    return best_docs

def evaluate_candidates(matched_docs, jd_text, jd_profile=None, candidate_profiles=None, progress_callback=None):
    """Evaluates candidates using LLM and Embeddings with concurrent processing.

    When a jd_profile is provided, its dynamic_weights replace the static
    CONFIG['LLM_SCORE_WEIGHTS'] so that scoring adapts to role emphasis.
    
    Uses ThreadPoolExecutor for concurrent LLM calls and embedding cache
    for cost-efficient embedding similarity calculation.
    """
    if not matched_docs:
        return []

    # Determine scoring weights: dynamic (from JDProfile) or static fallback
    if jd_profile and "dynamic_weights" in jd_profile:
        llm_score_weights = jd_profile["dynamic_weights"]
        print(f"Using dynamic weights ({jd_profile.get('emphasis_type', 'balanced')})")
    else:
        llm_score_weights = CONFIG["LLM_SCORE_WEIGHTS"]
        print("Using static weights (no JD profile)")

    print(f"Evaluating {len(matched_docs)} candidate chunks with LLM ({CONFIG['LLM_MODEL']})...")
    llm = ChatOpenAI(
        model=CONFIG["LLM_MODEL"],
        temperature=CONFIG["LLM_TEMPERATURE"]
    )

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

    # Inject dynamic weight percentages into the prompt template
    # Using .replace() instead of .format() to avoid collapsing {{ }} braces
    template = template.replace("{skills_w}", str(int(llm_score_weights.get("skills", 0.30) * 100)))
    template = template.replace("{exp_w}", str(int(llm_score_weights.get("experience", 0.25) * 100)))
    template = template.replace("{edu_w}", str(int(llm_score_weights.get("education", 0.15) * 100)))
    template = template.replace("{soft_w}", str(int(llm_score_weights.get("soft_skills", 0.15) * 100)))
    template = template.replace("{growth_w}", str(int(llm_score_weights.get("growth", 0.15) * 100)))

    prompt = PromptTemplate(
        input_variables=["cv_text", "jd_text"],
        template=template
    )

    chain = LLMChain(llm=llm, prompt=prompt)

    # Use embedding cache for JD embedding
    cache = get_embedding_cache()
    embeddings = OpenAIEmbeddings(model=CONFIG["EMBEDDING_MODEL"])
    
    # Embed JD once (cached)
    jd_cached = cache.get_embedding(jd_text)
    if jd_cached is not None:
        jd_embedding = jd_cached
        print("  [CACHE] JD embedding loaded from cache")
    else:
        try:
            jd_embedding = np.array(embeddings.embed_query(jd_text))
            cache.store_embedding(jd_text, jd_embedding, CONFIG["EMBEDDING_MODEL"])
        except Exception as e:
            print(f"Error embedding JD: {e}")
            return []

    # Helper for cosine similarity
    def cosine_similarity(v1, v2):
        dot_product = np.dot(v1, v2)
        norm_v1 = np.linalg.norm(v1)
        norm_v2 = np.linalg.norm(v2)
        return dot_product / (norm_v1 * norm_v2) if norm_v1 > 0 and norm_v2 > 0 else 0

    # --- Worker function for concurrent evaluation ---
    def evaluate_single(doc, doc_index):
        """Evaluate a single document chunk. Runs in a thread."""
        candidate_name = doc.metadata.get("candidate_name", "Unknown")
        cv_text = doc.page_content
        
        try:
            # Calculate embedding similarity (cache-aware)
            cv_cached = cache.get_embedding(cv_text)
            if cv_cached is not None:
                cv_embedding = cv_cached
            else:
                cv_embedding = np.array(embeddings.embed_query(cv_text))
                cache.store_embedding(cv_text, cv_embedding, CONFIG["EMBEDDING_MODEL"])
            
            emb_sim = cosine_similarity(cv_embedding, jd_embedding)

            # LLM Evaluation
            res_text = chain.invoke({
                "cv_text": cv_text,
                "jd_text": jd_text
            })
            
            # Parse JSON output
            output_text = res_text['text'].strip()
            # Clean possible markdown block
            if output_text.startswith("```json"):
                output_text = output_text[7:]
            if output_text.startswith("```"):
                output_text = output_text[3:]
            if output_text.endswith("```"):
                output_text = output_text[:-3]
            output_text = output_text.strip()
            
            llm_result = json.loads(output_text)
            
            # Precise weighted LLM score calculation
            calc_llm_score = (
                (llm_result.get("skills_score", 0) * llm_score_weights.get("skills", 0.30)) +
                (llm_result.get("experience_score", 0) * llm_score_weights.get("experience", 0.25)) +
                (llm_result.get("education_score", 0) * llm_score_weights.get("education", 0.15)) +
                (llm_result.get("soft_skills_score", 0) * llm_score_weights.get("soft_skills", 0.15)) +
                (llm_result.get("growth_potential_score", 0) * llm_score_weights.get("growth", 0.15))
            )
            llm_result["overall_score"] = calc_llm_score
            
            # Attach candidate profile metadata if available
            profile_data = None
            if candidate_profiles and candidate_name in candidate_profiles:
                profile_data = candidate_profiles[candidate_name]

            return {
                "candidate_name": candidate_name,
                "raw_llm_score": calc_llm_score,
                "llm_result": llm_result,
                "embedding_similarity": emb_sim,
                "chunk_snippet": cv_text[:100] + "...",
                "candidate_profile": profile_data,
                "doc_index": doc_index,
            }
            
        except json.JSONDecodeError as e:
            print(f"JSON Parsing error for {candidate_name}: {e}")
            return None
        except Exception as e:
            print(f"Error evaluating chunk for {candidate_name}: {e}")
            return None

    # --- Concurrent evaluation ---
    max_workers = min(10, len(matched_docs))
    raw_results = []
    completed = 0
    
    if progress_callback:
        progress_callback("evaluating", 0, len(matched_docs), f"Starting evaluation with {max_workers} workers...")
    
    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = {
            executor.submit(evaluate_single, doc, i): i
            for i, doc in enumerate(matched_docs)
        }
        for future in as_completed(futures):
            result = future.result()
            if result is not None:
                raw_results.append(result)
            completed += 1
            if progress_callback:
                progress_callback("evaluating", completed, len(matched_docs),
                                  f"Evaluated {completed}/{len(matched_docs)} chunks")
            if completed % 5 == 0 or completed == len(matched_docs):
                print(f"  [EVAL] {completed}/{len(matched_docs)} chunks evaluated")
    
    if not raw_results:
        return []
    
    # --- IMPROVED SCORING: Relative normalization across all candidates ---
    # Collect all embedding similarities for min-max normalization
    all_emb_sims = [r["embedding_similarity"] for r in raw_results]
    emb_min = min(all_emb_sims)
    emb_max = max(all_emb_sims)
    emb_range = emb_max - emb_min if emb_max > emb_min else 1.0
    
    final_scores = []
    for r in raw_results:
        calc_llm_score = r["raw_llm_score"]
        emb_sim = r["embedding_similarity"]
        
        # 1. Relative normalization of embedding similarity
        #    Maps the best candidate to 1.0 and worst to 0.0
        #    This ensures top candidates get maximum embedding credit
        norm_emb_sim = 1.0 if emb_max == emb_min else (emb_sim - emb_min) / emb_range
        
        # 2. Confidence-weighted LLM score
        #    Apply a gentle sigmoid curve that rewards scores above 7 more aggressively
        #    while keeping lower scores proportional (no artificial inflation)
        if calc_llm_score >= 7.0:
            # Sigmoid boost: smoothly scales 7->7.0, 8->8.3, 9->9.5, 10->10
            boost_factor = 1.0 + 0.08 * (calc_llm_score - 7.0)
            boosted_llm_score = min(10.0, calc_llm_score * boost_factor)
        else:
            boosted_llm_score = calc_llm_score
        
        # 3. Final weighted score
        final_score = (
            CONFIG["SCORE_WEIGHTS"]["embedding_similarity"] * norm_emb_sim * 10 +
            CONFIG["SCORE_WEIGHTS"]["llm_score"] * boosted_llm_score
        )
        final_score = min(10.0, max(0.0, final_score))
        
        # 4. Determine recommendation based on final score
        if final_score >= 8.0:
            rec = "STRONG_MATCH"
        elif final_score >= 6.0:
            rec = "MATCH"
        elif final_score >= 4.0:
            rec = "WEAK_MATCH"
        else:
            rec = "NOT_A_FIT"
        r["llm_result"]["recommendation"] = rec
        
        rec_emoji = {
            "STRONG_MATCH": "***",
            "MATCH": "**",
            "WEAK_MATCH": "*",
            "NOT_A_FIT": "X"
        }.get(rec, "?")
        print(f"Scored {r['candidate_name']} (Score: {final_score:.2f}) {rec_emoji}")
        
        final_scores.append({
            "candidate_name": r["candidate_name"],
            "final_score": final_score,
            "llm_result": r["llm_result"],
            "embedding_similarity": emb_sim,
            "chunk_snippet": r["chunk_snippet"],
            "recommendation": rec,
            "candidate_profile": r["candidate_profile"],
        })
    
    return final_scores

def rank(scores):
    """Sorts candidates by final score."""
    # Grouping by candidate:
    candidate_best_scores = {}
    for item in scores:
        name = item['candidate_name']
        if name not in candidate_best_scores or item['final_score'] > candidate_best_scores[name]['final_score']:
            candidate_best_scores[name] = item
    
    sorted_candidates = sorted(candidate_best_scores.values(), key=lambda x: x["final_score"], reverse=True)
    return sorted_candidates

def export_results(ranking, jd=None, jd_profile=None, output_dir="results"):
    """Exports evaluation results to JSON and summary files."""
    # Since this is in backend/, we need results to be at parent/results or root/results.
    # We resolve the path relative to this file
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    target_output_dir = os.path.join(base_dir, output_dir)
    
    if not os.path.exists(target_output_dir):
        os.makedirs(target_output_dir)
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    
    # Export full results as JSON
    export_data = {
        "timestamp": timestamp,
        "jd_preview": jd[:200] + "..." if jd else None,
        "jd_profile": jd_profile,
        "total_candidates": len(ranking),
        "candidates": []
    }
    
    for r in ranking:
        export_data["candidates"].append({
            "name": r['candidate_name'],
            "final_score": round(r['final_score'], 2),
            "recommendation": r.get('recommendation', 'NOT_A_FIT'),
            "details": r.get('llm_result', {}),
            "embedding_similarity": round(r['embedding_similarity'], 3),
            "candidate_profile": r.get('candidate_profile'),
        })
    
    output_file = os.path.join(target_output_dir, f"evaluation_{timestamp}.json")
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(export_data, f, indent=2, ensure_ascii=False)
    print(f"[OK] Results exported to: {output_file}")

def main():
    print("--- Recruiter Agent Started ---")
    
    # Check API Keys
    if not os.getenv("OPENAI_API_KEY"):
        print("Error: OPENAI_API_KEY not found in .env file.")
        print("Please add 'OPENAI_API_KEY=sk-...' to your .env file.")
        return

    # --- Step 1: Load JD + parse into JDProfile ---
    jd, jd_profile = load_jd("jd.txt")

    # --- Step 2: Load CVs + extract structured profiles using JD ---
    docs, candidate_profiles = load_cvs_from_folder("cvs/", jd_text=jd)
    if not docs:
        print("No CVs loaded. Exiting.")
        return

    chunks = split_docs(docs)
    print(f"Total document chunks: {len(chunks)}")

    vectorstore = create_vectorstore(chunks)
    
    top_docs = retrieve(vectorstore, jd)
    print(f"Found {len(top_docs)} relevant matches.")

    # --- Step 3: Evaluate with dynamic weights ---
    scores = evaluate_candidates(
        top_docs, jd,
        jd_profile=jd_profile,
        candidate_profiles=candidate_profiles,
    )
    
    ranking = rank(scores)
    
    # --- Display JD Profile summary ---
    if jd_profile:
        print("\n" + "-"*80)
        print(" JOB DESCRIPTION ANALYSIS ".center(80, "-"))
        print("-"*80)
        print(f"  Emphasis Type   : {jd_profile.get('emphasis_type', 'N/A')}")
        print(f"  Must-Have Skills: {', '.join(jd_profile.get('must_have_skills', []))}")
        print(f"  Nice-to-Have    : {', '.join(jd_profile.get('nice_to_have_skills', []))}")
        print(f"  Experience      : {jd_profile.get('min_years_experience', 'N/A')}-{jd_profile.get('ideal_years_experience', 'N/A')} years")
        print(f"  Education       : {jd_profile.get('preferred_education', 'N/A')}")
        dw = jd_profile.get('dynamic_weights', {})
        print(f"  Dynamic Weights : skills={dw.get('skills',0):.0%} exp={dw.get('experience',0):.0%} "
              f"edu={dw.get('education',0):.0%} soft={dw.get('soft_skills',0):.0%} growth={dw.get('growth',0):.0%}")

    print("\n" + "="*80)
    print(" CANDIDATE RANKING - DETAILED EVALUATION REPORT ".center(80))
    print("="*80)
    
    for i, r in enumerate(ranking[:CONFIG["TOP_K_RESULTS"]]):
        llm_result = r.get('llm_result', {})
        profile = r.get('candidate_profile')
        rec_emoji = {
            "STRONG_MATCH": "[+++] STRONG_MATCH",
            "MATCH": "[++] MATCH",
            "WEAK_MATCH": "[+] WEAK_MATCH",
            "NOT_A_FIT": "[X] NOT_A_FIT"
        }.get(r.get('recommendation', 'NOT_A_FIT'), "[?] UNKNOWN")
        
        print(f"\n{i+1}. {r['candidate_name'].ljust(40)}")
        print("-" * 80)
        print(f"   Recommendation: {rec_emoji}")
        print(f"   Overall Score: {llm_result.get('overall_score', 'N/A')}/10 | Final Score: {r['final_score']:.2f}/10")

        # Display extracted profile summary
        if profile:
            tech = ', '.join(profile.get('technical_skills', [])[:8])
            soft = ', '.join(profile.get('soft_skills', [])[:4])
            yoe = profile.get('years_of_experience', 'N/A')
            edu_list = profile.get('education', [])
            edu_str = ', '.join(f"{e.get('degree','')} {e.get('field','')}" for e in edu_list[:2])
            certs = ', '.join(profile.get('certifications', [])[:3])
            gaps = profile.get('employment_gaps_months', 0)
            print(f"   [PROFILE] {yoe} yrs exp | Gap: {gaps} mo")
            print(f"      Tech Skills : {tech or 'N/A'}")
            print(f"      Soft Skills : {soft or 'N/A'}")
            print(f"      Education   : {edu_str or 'N/A'}")
            if certs:
                print(f"      Certs       : {certs}")

        print(f"   Breakdown:")
        print(f"     - Technical Skills: {llm_result.get('skills_score', 'N/A')}/10")
        print(f"     - Experience Relevance: {llm_result.get('experience_score', 'N/A')}/10")
        print(f"     - Educational Fit: {llm_result.get('education_score', 'N/A')}/10")
        print(f"     - Soft Skills: {llm_result.get('soft_skills_score', 'N/A')}/10")
        print(f"     - Growth Potential: {llm_result.get('growth_potential_score', 'N/A')}/10")
        
        # Display strengths
        strengths = llm_result.get('strengths', [])
        if strengths:
            print(f"   [+] Strengths:")
            for strength in strengths[:3]:  # Show top 3
                print(f"     - {strength}")
        
        # Display gaps
        gaps = llm_result.get('gaps', [])
        if gaps:
            print(f"   [-] Gaps:")
            for gap in gaps[:2]:  # Show top 2
                print(f"     - {gap}")
        
        # Display risk factors
        risk_factors = llm_result.get('risk_factors', [])
        if risk_factors:
            print(f"   [!] Risk Factors:")
            for risk in risk_factors[:2]:  # Show top 2
                print(f"     - {risk}")
        
        # Display reasoning
        reasoning = llm_result.get('reasoning', '')
        if reasoning:
            print(f"   Summary: {reasoning}")
        
        print(f"   Similarity Score: {r['embedding_similarity']:.3f}")
    
    # Export results to JSON (now includes profiles & JD analysis)
    export_results(ranking, jd=jd, jd_profile=jd_profile)
    
    print("\n" + "="*80)
    print("EVALUATION COMPLETE")
    print("="*80)

if __name__ == "__main__":
    main()
