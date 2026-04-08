from fastapi import FastAPI, HTTPException, Query, Body
from fastapi.middleware.cors import CORSMiddleware
from typing import Optional, List, Literal
from services.book_service import book_service
from services.local_summarizer import summarizer
from services.flashcard_service import flashcard_service
from services.storygraph_service import storygraph_service
from models.flashcard_models import FlashcardRequest, Flashcard
import datetime
import time

# Main FASTAPI app
app = FastAPI(
    title="InkSight Academic API - Enhanced Educational Features",
    description="AI-powered reading assistant with pedagogical summaries and Bloom's taxonomy flashcards",
    version="3.0.0"
)

# Allow the frontend to talk to this API from any origin
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# ============ BOOK ENDPOINTS ============

# Root just returns a quick info object so you can confirm the server is running
@app.get("/")
def home():
    return {
        "service": "InkSight - AI Reading Assistant",
        "version": "3.0.0",
        "features": [
            "Real page content",
            "Chapter navigation", 
            "Educational AI summaries with learning objectives",
            "Bloom's taxonomy flashcards",
            "Pedagogical distractors",
            "Concept relationship mapping"
        ],
        "citation": "Based on dissertation approach combining pedagogical summarization and Bloom's taxonomy QG"
    }

# Returns the full list of books loaded from books.json
@app.get("/books")
def get_all_books():
    """Get all books"""
    return book_service.get_all_books()

# Returns metadata + chapter list for one specific book
@app.get("/books/{book_id}")
def get_book(book_id: str):
    """Get book with chapter info"""
    book = book_service.get_book(book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    return book

# Returns the content of a single page, plus prev/next navigation pointers
@app.get("/books/{book_id}/pages/{page_number}")
def get_page(book_id: str, page_number: int):
    """Get a specific page with actual content"""
    page = book_service.get_page(book_id, page_number)
    if not page:
        raise HTTPException(status_code=404, detail="Page not found")
    return page

# Returns the chapter list and which chapter the current page sits in
@app.get("/books/{book_id}/navigation")
def get_navigation(book_id: str, current_page: int = Query(1)):
    """Get navigation info including chapters"""
    nav = book_service.get_navigation(book_id, current_page)
    if not nav:
        raise HTTPException(status_code=404, detail="Book not found")
    return nav

# Returns every page in a chapter — used by the summariser and flashcard generator
@app.get("/books/{book_id}/chapters/{chapter_number}/pages")
def get_chapter_pages(book_id: str, chapter_number: int):
    """Get all pages for a chapter"""
    result = book_service.get_chapter_pages(book_id, chapter_number)
    if not result:
        raise HTTPException(status_code=404, detail="Chapter not found")
    return result

# ============ SUMMARY ENDPOINTS ============

# Summarises a single page — grabs the page before and after as context
@app.get("/summarize/page/{book_id}/{page_number}")
def summarize_page(
    book_id: str, 
    page_number: int, 
    level: str = Query("university", pattern="^(highschool|university|graduate)$"),
    format_output: bool = Query(False, description="Return formatted text for display")
):
    # Pull the target page plus one page either side for context
    pages = []
    for p in [page_number - 1, page_number, page_number + 1]:
        if p > 0:
            page_data = book_service.get_page(book_id, p)
            if page_data and page_data['content']:
                pages.append(page_data['content'])
    
    if not pages:
        raise HTTPException(status_code=404, detail="No content to summarize")
    
    text = "\n\n".join(pages)
    # Cap at 4000 chars so the model doesn't time out on a page request
    if len(text) > 4000:
        text = text[:4000]
    
    try:
        result = summarizer.generate_educational_summary(
            text, 
            max_length=200, 
            academic_level=level
        )
        
        response = {
            "book_id": book_id,
            "page": page_number,
            "summary": result["summary"],
            "learning_objectives": result["learning_objectives"],
            "definitions": result["definitions"],
            "examples": result["examples"],
            "applications": result["applications"],
            "key_concepts": result["key_concepts"],
            "model_used": "t5-small (educational)",
            "academic_level": level,
            "components": result["components"]
        }
        
        # Add formatted version if requested
        if format_output:
            response["formatted"] = summarizer.format_for_learning(result)
        
        return response
        
    except Exception as e:
         # Return a soft error so the frontend doesn't break completely 
        return {
            "book_id": book_id,
            "page": page_number,
            "summary": "Summary generation failed",
            "error": str(e)
        }

# Summarises an entire chapter and joins all pages then runs the chunk-merge pipeline
@app.get("/summarize/chapter/{book_id}/{chapter_number}")
def summarize_chapter(
    book_id: str,
    chapter_number: int,
    level: str = Query("university", pattern="^(highschool|university|graduate)$")
):
    
    chapter_data = book_service.get_chapter_pages(book_id, chapter_number)
    if not chapter_data:
        raise HTTPException(status_code=404, detail="Chapter not found")
    
    # Join all non-empty pages into one block of text
    all_text = "\n\n".join([p['content'] for p in chapter_data['pages'] if p['content']])
    
    if len(all_text) < 200:
        raise HTTPException(status_code=400, detail="Chapter content too short")
    
     # Cap at 8000 chars — beyond this the model quality drops anyway
    if len(all_text) > 8000:
        all_text = all_text[:8000]
    
    result = summarizer.generate_educational_summary(
        all_text,
        max_length=300,
        academic_level=level
    )
    
    return {
        "book_id": book_id,
        "book_title": chapter_data['book_title'],
        "chapter": chapter_data['chapter'],
        "summary": result["summary"],
        "learning_objectives": result["learning_objectives"],
        "definitions": result["definitions"],
        "examples": result["examples"],
        "applications": result["applications"],
        "key_concepts": result["key_concepts"],
        "pages_analysed": len(chapter_data['pages']),
        "components": result["components"]
    }

# ============ FLASHCARD ENDPOINTS ============

# Takes raw text directly and generates flashcards from it

@app.post("/flashcards/generate")
def generate_flashcards(
    text: str = Query(..., description="Text to generate flashcards from"),
    num_flashcards: int = Query(5, ge=1, le=20, description="Number of flashcards"),
    difficulty: Literal["easy", "medium", "hard", "mixed"] = Query("medium", description="Difficulty level"),
    blooms_focus: Optional[str] = Query(None, description="Focus on specific Bloom's level"),
    include_explanations: bool = Query(True, description="Include concept explanations")
):
    
    if len(text) < 150:
        raise HTTPException(status_code=400, detail="Text too short (min 150 chars)")
    
    # Cap input to avoid extremely slow generation
    if len(text) > 20000:
        text = text[:20000]
    
    request = FlashcardRequest(
        text=text,
        num_flashcards=num_flashcards,
        difficulty=difficulty,
        blooms_focus=blooms_focus,
        include_explanations=include_explanations
    )
    
    result = flashcard_service.generate_flashcards(request)
    
    return {
        "success": len(result.flashcards) > 0,
        "flashcards": [f.dict() for f in result.flashcards],
        "total_generated": len(result.flashcards),
        "original_length": result.original_length,
        "processing_time": result.processing_time,
        "model_used": result.model_used,
        "quality_metrics": result.quality_metrics,
        "blooms_distribution": result.blooms_distribution,
        "study_recommendations": result.study_recommendations,
        "approach": "Pedagogical Flashcard Generation with Bloom's Taxonomy"
    }

# Generates flashcards for a single page, also grabs neighbouring pages for context
@app.get("/flashcards/page/{book_id}/{page_number}")
def get_flashcards_for_page(
    book_id: str,
    page_number: int,
    num_flashcards: int = Query(5, ge=1, le=10),
    blooms_focus: Optional[str] = Query(None)
):

    result = flashcard_service.generate_for_page(book_id, page_number, num_flashcards)
    
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    
    return result

# Generates flashcards for a whole chapter
@app.get("/flashcards/chapter/{book_id}/{chapter_number}")
def get_flashcards_for_chapter(
    book_id: str,
    chapter_number: int,
    num_flashcards: int = Query(10, ge=3, le=20),
    blooms_focus: Optional[str] = Query(None)
):
    
    result = flashcard_service.generate_for_chapter(book_id, chapter_number, num_flashcards)
    
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    
    return result

# Generates flashcards for any custom page range
@app.get("/flashcards/range/{book_id}")
def get_flashcards_for_range(
    book_id: str,
    start_page: int = Query(..., ge=1, description="Starting page"),
    end_page: int = Query(..., ge=1, description="Ending page"),
    num_flashcards: int = Query(8, ge=3, le=15)
):
    if start_page > end_page:
        raise HTTPException(status_code=400, detail="start_page must be <= end_page")
    
    result = flashcard_service.generate_for_page_range(book_id, start_page, end_page, num_flashcards)
    
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    
    return result

# Builds a full study session object
# metadata like estimated time, difficulty breakdown, and a study guide
@app.post("/flashcards/study-session")
def create_study_session(
    book_id: str = Query(...),
    chapter_number: Optional[int] = Query(None),
    page_range: Optional[str] = Query(None, description="Format: 'start-end' e.g., '1-10'"),
    num_flashcards: int = Query(10, ge=3, le=20),
    session_name: Optional[str] = Query(None),
    blooms_focus: Optional[str] = Query(None)
):
    
    book = book_service.get_book(book_id)
    if not book:
        raise HTTPException(status_code=404, detail="Book not found")
    
    # Work out the source, the chapter takes priority over page range
    if chapter_number:
        result = flashcard_service.generate_for_chapter(book_id, chapter_number, num_flashcards)
        source_type = "chapter"
        source_desc = f"Chapter {chapter_number}"
    elif page_range:
        try:
            start, end = map(int, page_range.split('-'))
            result = flashcard_service.generate_for_page_range(book_id, start, end, num_flashcards)
            source_type = "page_range"
            source_desc = f"Pages {start}-{end}"
        except ValueError:
            raise HTTPException(status_code=400, detail="Invalid page_range format. Use 'start-end'")
    else:
        # Default to first 5 pages
        result = flashcard_service.generate_for_page_range(book_id, 1, 5, num_flashcards)
        source_type = "preview"
        source_desc = "First 5 pages"
    
    if "error" in result:
        raise HTTPException(status_code=400, detail=result["error"])
    
    # Calculate difficulty distribution
    difficulty_dist = {"easy": 0, "medium": 0, "hard": 0}
    blooms_dist = {}
    
    for card in result.get('flashcards', []):
        diff = card.get('difficulty', 'medium')
        difficulty_dist[diff] = difficulty_dist.get(diff, 0) + 1
        
        blooms = card.get('blooms_level', 'remember')
        blooms_dist[blooms] = blooms_dist.get(blooms, 0) + 1
    
    # Add session-level metadata to the result
    result.update({
        "session_id": f"session_{int(time.time())}",
        "session_name": session_name or f"Study Session - {source_desc}",
        "source_type": source_type,
        "source_description": source_desc,
        "created_at": datetime.datetime.now().isoformat(),
        "estimated_time": f"{len(result.get('flashcards', [])) * 3} minutes",
        "difficulty_distribution": difficulty_dist,
        "blooms_distribution": blooms_dist,
        "quality_score": result.get('quality_metrics', {}).get('overall_score', 0),
        "study_guide": f"""
Study Guide for {source_desc}:

1. Start with 'remember' and 'understand' level cards to establish foundation
2. Move to 'apply' cards to practice using concepts
3. Challenge yourself with 'analyze' and 'evaluate' cards
4. Try to explain each concept without looking at options first
5. For each incorrect answer, identify why the distractor was wrong
        """.strip()
    })
    
    return result

# Checks whether the T5 QG model and Sentence-BERT are loaded and ready
@app.get("/flashcards/models/status")
def get_model_status():
    """Get status of pedagogical AI models"""
    from services.question_generator import qg_model
    from services.distractor_generator import distractor_gen
    
    # Load models if not already loaded
    if not qg_model.is_loaded:
        qg_model.load()
    if not distractor_gen.is_loaded:
        distractor_gen.load()
    
    return {
        "question_generation": {
            "model": qg_model.model_name,
            "type": "T5-base-finetuned-question-generation",
            "loaded": qg_model.is_loaded,
            "device": qg_model.device,
            "citation": "Pan, L., et al. (2020). Recent Advances in Neural Question Generation."
        },
        "distractor_generation": {
            "model": distractor_gen.model_name,
            "type": "Sentence-BERT (all-MiniLM-L6-v2)",
            "loaded": distractor_gen.is_loaded,
            "citation": "Reimers, N., & Gurevych, I. (2019). Sentence-BERT"
        },
        "pedagogical_enhancements": [
            "Bloom's Taxonomy question levels",
            "Conceptual distractor generation",
            "Learning objectives extraction",
            "Quality metrics calculation"
        ],
        "status": "ready" if (qg_model.is_loaded and distractor_gen.is_loaded) else "loading"
    }

# Validates a set of flashcards for basic quality
@app.post("/flashcards/validate")
def validate_flashcard_set(flashcards: List[dict] = Body(...)):
    issues = []
    questions = []
    answers = []
    quality_scores = []
    
    for i, card in enumerate(flashcards):
        q = card.get('question', '').lower()
        a = card.get('correct_answer', '').lower()
        
        # Check duplicates
        if q in questions:
            issues.append(f"Card {i+1}: Duplicate question")
        questions.append(q)
        
        if a in answers:
            issues.append(f"Card {i+1}: Duplicate answer")
        answers.append(a)
        
        # Check distractors
        distractors = card.get('distractors', [])
        if len(distractors) != 3:
            issues.append(f"Card {i+1}: Should have exactly 3 distractors")
        
        # Check distractor quality
        valid_distractors = 0
        for d in distractors:
            if d.lower() == a:
                issues.append(f"Card {i+1}: Distractor matches correct answer")
            elif len(d) < 3:
                issues.append(f"Card {i+1}: Distractor too short")
            else:
                valid_distractors += 1
        
        quality_scores.append(valid_distractors / 3.0 * 100)
        
        # Check Bloom's level
        blooms = card.get('blooms_level', '')
        if blooms not in ['remember', 'understand', 'apply', 'analyze', 'evaluate', 'create']:
            issues.append(f"Card {i+1}: Invalid Bloom's level")
    
    avg_quality = sum(quality_scores) / len(quality_scores) if quality_scores else 0
    
    return {
        "valid": len(issues) == 0,
        "total_cards": len(flashcards),
        "issues": issues,
        "quality_score": round(avg_quality, 1),
        "pedagogical_score": round(max(0, 100 - len(issues) * 5), 1)
    }

# Admin endpoint to reload books.json without restarting the server
@app.post("/admin/reload-books")
def reload_books():
    return book_service.reload_books()

# ============ STORYGRAPH ENDPOINTS ============

# Generates a concept graph for a single page
@app.get("/storygraph/page/{book_id}/{page_number}")
def get_storygraph_for_page(book_id: str, page_number: int):
    result = storygraph_service.generate_for_page(book_id, page_number)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result

# Generates a concept graph for a full chapter
@app.get("/storygraph/chapter/{book_id}/{chapter_number}")
def get_storygraph_for_chapter(
    book_id: str,
    chapter_number: int,
    max_entities: int = Query(25, ge=5, le=50)
):
    result = storygraph_service.generate_for_chapter(book_id, chapter_number, max_entities)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result

# Generates a concept graph for a custom page range
@app.get("/storygraph/range/{book_id}")
def get_storygraph_for_range(
    book_id: str,
    start_page: int = Query(..., ge=1),
    end_page: int = Query(..., ge=1),
    max_entities: int = Query(20, ge=5, le=50)
):
    if start_page > end_page:
        raise HTTPException(status_code=400, detail="start_page must be <= end_page")
    result = storygraph_service.generate_for_page_range(book_id, start_page, end_page, max_entities)
    if "error" in result:
        raise HTTPException(status_code=404, detail=result["error"])
    return result

# Lets you pass arbitrary text and get back a concept graph
# Useful for testing the StoryGraph with custom input
@app.post("/storygraph/text")
def get_storygraph_for_text(
    text: str = Query(..., description="Raw text to analyse"),
    max_entities: int = Query(20, ge=5, le=50)
):
    if len(text) < 100:
        raise HTTPException(status_code=400, detail="Text too short (min 100 chars)")
    result = storygraph_service.generate_storygraph(text[:15000], max_entities=max_entities)
    return result

# Clears the StoryGraph in-memory cache
@app.post("/storygraph/cache/clear")
def clear_storygraph_cache():
    storygraph_service.clear_cache()
    return {"status": "cache cleared"}

# Clears the flashcard in-memory cache
@app.post("/flashcards/cache/clear")
def clear_flashcard_cache():
    flashcard_service.clear_cache()
    return {"status": "cache cleared"}

# Health check — used by the ROUGE evaluation script to confirm the server
# is up and the book service has loaded before starting automated tests
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "books": len(book_service.get_all_books()),
        "summarizer": "Educational T5-small",
        "flashcard_service": "Pedagogical with Bloom's Taxonomy",
        "storygraph_service": "Concept Relationship Mapping",
        "timestamp": datetime.datetime.now().isoformat()
    }