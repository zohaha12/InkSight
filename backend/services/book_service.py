import json
import os
from typing import List, Optional, Dict
from models.book_models import AcademicBook, Chapter, PageResponse, BookNavigation

"""
    Handles everything to do with loading and serving books and pages.
    Books live in data/books.json (just metadata + chapter info).
    The actual page content is in separate files under data/pages/
    so we don't load the whole corpus into memory at startup.
    """
class PageBasedBookService:
    def __init__(self):
        self.data_dir = "data"
        self.books_file = os.path.join(self.data_dir, "books.json")
        self.pages_dir = os.path.join(self.data_dir, "pages")
        self.books = []
        self.pages_cache = {}  # Cache for pages
        self.load_books()
    
    def load_books(self):
        # Read the books metadata file on startup
        if os.path.exists(self.books_file):
            with open(self.books_file, 'r', encoding='utf-8') as f:
                self.books = json.load(f)
                print(f" Loaded {len(self.books)} books")
        else:
            print(f" No books.json found")
            self.books = []
    
    def load_pages(self, book_id: str) -> List[Dict]:
        # Return from cache if we've already loaded this book's pages
        if book_id in self.pages_cache:
            return self.pages_cache[book_id]
        
        # Find book
        book = self.get_book(book_id)
        if not book:
            return []
        
        # The pages filename is stored in the book metadata
        pages_file = book.get('pages_file', f"{book_id}_pages.json")
        pages_path = os.path.join(self.pages_dir, pages_file)
        
        if not os.path.exists(pages_path):
            # Try alternate naming
            alt_path = os.path.join(self.pages_dir, f"{book_id}_pages.json")
            if os.path.exists(alt_path):
                pages_path = alt_path
            else:
                return []
        
        with open(pages_path, 'r', encoding='utf-8') as f:
            pages = json.load(f)
            # Store in cache so the next request is fast
            self.pages_cache[book_id] = pages
            return pages
    
    def get_all_books(self) -> List[Dict]:
        # Return a trimmed version of each book
        return [{
            "id": b["id"],
            "title": b["title"],
            "author": b.get("author", "Academic Author"),
            "subject_area": b.get("subject_area", "Computer Science"),
            "difficulty": b.get("difficulty", "Intermediate"),
            "total_pages": b["total_pages"],
            "chapter_count": len(b.get("chapters", [])),
            "description": b.get("description", "")[:200] + "..."
        } for b in self.books]
    
    def get_book(self, book_id: str) -> Optional[Dict]:
        for book in self.books:
            if book["id"] == book_id:
                return book
        return None
    
    def get_page(self, book_id: str, page_number: int) -> Optional[PageResponse]:
        book = self.get_book(book_id)
        if not book:
            return None
        
        pages = self.load_pages(book_id)
        if not pages or page_number < 1 or page_number > len(pages):
            return None
        
        page_data = pages[page_number - 1]  # 0-based index so substract 1
        
        # Find which chapter this page belongs to
        chapter_title = None
        current_chapter = None
        for ch in book.get('chapters', []):
            if ch['start_page'] <= page_number <= ch['end_page']:
                chapter_title = ch['title']
                current_chapter = ch
                break
        
        return {
            "book_id": book_id,
            "book_title": book["title"],
            "page_number": page_number,
            "total_pages": book["total_pages"],
            "content": page_data['content'],
            "chapter_title": chapter_title,
            "next_page": page_number + 1 if page_number < book["total_pages"] else None,
            "prev_page": page_number - 1 if page_number > 1 else None,
            "has_figure": page_data.get('has_figure', False),
            "has_table": page_data.get('has_table', False)
        }
    
    def get_chapter_pages(self, book_id: str, chapter_number: int) -> Optional[Dict]:
        book = self.get_book(book_id)
        if not book:
            return None
        
        chapters = book.get('chapters', [])
        if chapter_number < 1 or chapter_number > len(chapters):
            return None
        
        # Chapters are stored as a list so we index directly
        chapter = chapters[chapter_number - 1]
        pages = self.load_pages(book_id)
        
        # Get pages in this chapter
        start_idx = chapter['start_page'] - 1
        end_idx = chapter['end_page']
        chapter_pages = pages[start_idx:end_idx]
        
        return {
            "book_id": book_id,
            "book_title": book["title"],
            "chapter": chapter,
            "pages": chapter_pages,
            "total_in_chapter": len(chapter_pages)
        }
    
    def get_navigation(self, book_id: str, current_page: int = 1) -> Optional[BookNavigation]:
        
        book = self.get_book(book_id)
        if not book:
            return None
        
        # Find current chapter
        current_chapter = None
        for ch in book.get('chapters', []):
            if ch['start_page'] <= current_page <= ch['end_page']:
                current_chapter = ch
                break
        
        return {
            "book_id": book_id,
            "title": book["title"],
            "total_pages": book["total_pages"],
            "current_page": current_page,
            "chapters": book.get('chapters', []),
            "current_chapter": current_chapter
        }
    
    def search_books(self, query: str) -> List[Dict]:
        # Basic title/author search
        query = query.lower()
        return [b for b in self.get_all_books() 
                if query in b["title"].lower() or query in b.get("author", "").lower()]
    
    def reload_books(self):
       # Clear everything and re-read from disk
        self.pages_cache.clear()
        self.load_books()
        return {"status": "reloaded", "count": len(self.books)}

# Global instance
book_service = PageBasedBookService()