from pydantic import BaseModel
from typing import List, Optional, Dict
from pydantic import Field

"""
Pydantic models for the book and page data structures.
These are used for type-checking and serialisation — FastAPI
automatically validates request/response data against these schemas.
Note: AcademicBook is imported by book_service; however, the actual book information is 
sourced from JSON and not from Pydantic instances.
This means that AcademicBook primarily functions as documentation for the data structure 
rather than getting instantiated during runtime.
"""

class Page(BaseModel):
    """A single page extracted from a PDF."""
    number: int
    content: str
    has_figure: bool = False
    has_table: bool = False
    is_chapter_start: bool = False
    chapter_title: Optional[str] = None

class Chapter(BaseModel):
    """Model for a textbook chapter (metadata only)"""
    number: int
    title: str
    start_page: int
    end_page: int
    page_count: int

class AcademicBook(BaseModel):
    """
    Full book schema including chapter list.
    Pages are stored separately (in data/pages/) and loaded lazily
    to avoid pulling the entire corpus into memory at startup.
    """
    id: str
    title: str
    author: str
    description: str
    total_pages: int
    processed_pages: int
    subject_area: str
    difficulty: str
    chapters: List[Chapter]  # Metadata for navigation
    
    class Config:
        json_schema_extra = {
            "example": {
                "id": "thinkjava2",
                "title": "Think Java 2nd Edition",
                "author": "Allen B. Downey",
                "description": "Introduction to Java programming",
                "total_pages": 366,
                "processed_pages": 366,
                "subject_area": "Computer Science",
                "difficulty": "Beginner",
                "chapters": []
            }
        }

class PageResponse(BaseModel):
    """Response for a single page request"""
    book_id: str
    book_title: str
    page_number: int
    total_pages: int
    content: str
    chapter_title: Optional[str] = None
    next_page: Optional[int] = None
    prev_page: Optional[int] = None

class BookNavigation(BaseModel):
    """Navigation info for a book"""
    book_id: str
    title: str
    total_pages: int
    current_page: int
    chapters: List[Chapter]
    current_chapter: Optional[Chapter] = None