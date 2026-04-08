from pydantic import BaseModel
from typing import List, Optional, Dict

"""
flashcard_models.py
Pydantic models for flashcard request and response data.
Flashcard includes Bloom's Taxonomy level and an optional explanation
so the frontend can show the student why the correct answer is right.
"""

class Flashcard(BaseModel):
    """Model for a single flashcard with pedagogical enhancements"""
    question: str
    correct_answer: str
    distractors: List[str]  # 3 incorrect options
    context: Optional[str] = None  # Original text context
    difficulty: Optional[str] = "medium"  # easy/medium/hard
    blooms_level: Optional[str] = "remember"  # Bloom's taxonomy level
    explanation: Optional[str] = None  # Explanation of the concept
    study_tip: Optional[str] = None  # Study tip for this card
    
    class Config:
        json_schema_extra = {
            "example": {
                "question": "What is the primary characteristic of a stack data structure?",
                "correct_answer": "Last In, First Out (LIFO)",
                "distractors": [
                    "First In, First Out (FIFO)",
                    "Random access order",
                    "Priority-based ordering"
                ],
                "context": "A stack is a linear data structure that follows the LIFO principle...",
                "difficulty": "medium",
                "blooms_level": "remember",
                "explanation": "Stacks operate like a stack of plates - you can only access the top plate",
                "study_tip": "Think of a stack of trays in a cafeteria"
            }
        }

class FlashcardRequest(BaseModel):
    """Request model for generating flashcards"""
    text: str
    num_flashcards: int = 5
    difficulty: str = "medium"  # easy/medium/hard/mixed
    blooms_focus: Optional[str] = None  # remember/understand/apply/analyze/evaluate/create
    include_explanations: bool = True
    
    class Config:
        json_schema_extra = {
            "example": {
                "text": "A stack is a linear data structure...",
                "num_flashcards": 5,
                "difficulty": "medium",
                "blooms_focus": "analyze",
                "include_explanations": True
            }
        }

class FlashcardResponse(BaseModel):
    """Response model for generated flashcards"""
    flashcards: List[Flashcard]
    original_length: int     # character count of the source text
    processing_time: float   # seconds taken to generate
    model_used: str
    quality_metrics: Optional[Dict] = None
    blooms_distribution: Optional[Dict[str, int]] = None   # how many cards at each level
    study_recommendations: Optional[List[str]] = None
    
    class Config:
        json_schema_extra = {
            "example": {
                "flashcards": [],
                "original_length": 500,
                "processing_time": 2.5,
                "model_used": "t5-qg + sentence-bert (pedagogical)",
                "quality_metrics": {
                    "avg_question_length": 18.5,
                    "blooms_variety": 80,
                    "distractor_quality": 92,
                    "overall_score": 85
                },
                "blooms_distribution": {
                    "remember": 2,
                    "understand": 2,
                    "apply": 1
                },
                "study_recommendations": [
                    "Review difficult cards twice as often as easy ones",
                ]
            }
        }