"""
PDF to Page-Based Converter - Extracts actual book pages with chapter detection
"""

import os
import PyPDF2
import json
import re
from pathlib import Path
from typing import List, Dict, Tuple, Optional

class PageBasedPDFConverter:
    def __init__(self):
        self.base_dir = Path(__file__).parent.parent
        self.pdf_dir = self.base_dir / 'pdfs'
        self.books_file = self.base_dir / 'books.json'
        self.pages_dir = self.base_dir / 'pages'  # Store pages separately
        
        self.pages_dir.mkdir(exist_ok=True)
        
        print(f" PDF Directory: {self.pdf_dir}")
        print(f" Pages Directory: {self.pages_dir}")
    
    def detect_chapter_boundaries(self, all_pages: List[Dict]) -> List[Dict]:
        """
        Detect chapter starts by analyzing page content
        Returns list of chapters with start/end pages
        """
        chapters = []
        chapter_patterns = [
            r'^(?:Chapter|CHAPTER)\s+(\d+|[IVXLCDM]+)[\.\s:;-]+(.+?)$',
            r'^(?:Lecture|LECTURE)\s+(\d+)[\.\s:;-]+(.+?)$',
            r'^(?:Unit|UNIT)\s+(\d+)[\.\s:;-]+(.+?)$',
            r'^(?:Part|PART)\s+([IVXLCDM]+)[\.\s:;-]+(.+?)$',
            r'^(?:Module|MODULE)\s+(\d+)[\.\s:;-]+(.+?)$',
        ]
        
        current_chapter_num = 0
        
        for i, page in enumerate(all_pages):
            content = page['content']
            lines = content.split('\n')
            
            for line in lines[:10]:  # Check first 10 lines of each page
                line = line.strip()
                if not line:
                    continue
                
                for pattern in chapter_patterns:
                    match = re.match(pattern, line, re.IGNORECASE)
                    if match:
                        current_chapter_num += 1
                        num = match.group(1)
                        title = match.group(2).strip() if match.group(2) else f"Chapter {num}"
                        
                        # Mark page as chapter start
                        page['is_chapter_start'] = True
                        page['chapter_title'] = title
                        
                        # Close previous chapter
                        if chapters:
                            chapters[-1]['end_page'] = i
                            chapters[-1]['page_count'] = i - chapters[-1]['start_page'] + 1
                        
                        chapters.append({
                            'number': current_chapter_num,
                            'title': title,
                            'start_page': i + 1,  # 1-based
                            'end_page': len(all_pages),  # Will be updated
                            'page_count': 1
                        })
                        break
                
                if page.get('is_chapter_start'):
                    break
        
        # Close last chapter
        if chapters:
            chapters[-1]['end_page'] = len(all_pages)
            chapters[-1]['page_count'] = len(all_pages) - chapters[-1]['start_page'] + 1
        
        # If no chapters detected, create sections every 30 pages
        if not chapters and len(all_pages) > 0:
            section_size = 30
            for i in range(0, len(all_pages), section_size):
                start = i + 1
                end = min(i + section_size, len(all_pages))
                chapters.append({
                    'number': len(chapters) + 1,
                    'title': f"Pages {start}-{end}",
                    'start_page': start,
                    'end_page': end,
                    'page_count': end - start + 1
                })
        
        return chapters
    
    def clean_page_content(self, text: str) -> str:
        """Clean extracted page text"""
        if not text:
            return ""
        
        # Remove excessive whitespace
        lines = text.split('\n')
        cleaned_lines = []
        
        for line in lines:
            line = line.strip()
            # Skip page numbers alone
            if re.match(r'^\d+$', line):
                continue
            # Skip running headers/footers (repeated short text)
            if len(line) < 50 and line.isupper():
                continue
            cleaned_lines.append(line)
        
        # Join with proper spacing
        content = '\n'.join(cleaned_lines)
        
        # Remove multiple consecutive newlines
        content = re.sub(r'\n{3,}', '\n\n', content)
        
        return content.strip()
    
    def extract_all_pages(self, pdf_path: Path) -> Tuple[List[Dict], int]:
        """Extract all pages from PDF with their actual content"""
        print(f"   Opening: {pdf_path.name}")
        
        try:
            with open(pdf_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                total_pages = len(pdf_reader.pages)
                
                print(f"  Total pages: {total_pages}")
                print(f"  Extracting content from all pages...")
                
                pages = []
                for page_num in range(total_pages):
                    try:
                        page = pdf_reader.pages[page_num]
                        raw_text = page.extract_text() or ""
                        
                        cleaned = self.clean_page_content(raw_text)
                        
                        pages.append({
                            'number': page_num + 1,  # 1-based
                            'content': cleaned,
                            'has_figure': 'figure' in cleaned.lower() or 'fig.' in cleaned.lower(),
                            'has_table': 'table' in cleaned.lower(),
                            'is_chapter_start': False,
                            'chapter_title': None
                        })
                        
                        if (page_num + 1) % 50 == 0:
                            print(f" Extracted {page_num + 1}/{total_pages} pages...")
                            
                    except Exception as e:
                        print(f"  Error on page {page_num + 1}: {e}")
                        pages.append({
                            'number': page_num + 1,
                            'content': f"[Error extracting page {page_num + 1}]",
                            'has_figure': False,
                            'has_table': False,
                            'is_chapter_start': False,
                            'chapter_title': None
                        })
                
                return pages, total_pages
                
        except Exception as e:
            print(f" Error reading PDF: {e}")
            return [], 0
    
    def convert_single_pdf(self, pdf_path: Path) -> Optional[Dict]:
        """Convert a single PDF to page-based format"""
        print(f"\n{'='*60}")
        print(f" Processing: {pdf_path.name}")
        print('='*60)
        
        # Extract all pages
        pages, total_pages = self.extract_all_pages(pdf_path)
        
        if not pages:
            print(" No pages extracted")
            return None
        
        # Detect chapters
        print(" Detecting chapters...")
        chapters = self.detect_chapter_boundaries(pages)
        print(f" Found {len(chapters)} chapters/sections")
        
        # Save pages to separate file (one per book for performance)
        pages_file = self.pages_dir / f"{pdf_path.stem}_pages.json"
        with open(pages_file, 'w', encoding='utf-8') as f:
            json.dump(pages, f, indent=2)
        print(f"   Saved {len(pages)} pages to: {pages_file.name}")
        
        # Create book metadata
        book = {
            "id": pdf_path.stem.lower().replace(' ', '_').replace('-', '_'),
            "title": pdf_path.stem.replace('_', ' ').replace('-', ' ').title(),
            "author": "Academic Author",
            "description": f"A {total_pages}-page Computer Science textbook with {len(chapters)} chapters.",
            "total_pages": total_pages,
            "processed_pages": total_pages,
            "subject_area": "Computer Science",
            "difficulty": self._estimate_difficulty(pdf_path.stem),
            "chapters": chapters,
            "pages_file": str(pages_file.name)  # Reference to pages file
        }
        
        # Show chapter summary
        print(f"\n   Chapter Summary:")
        for ch in chapters[:5]:  # Show first 5
            print(f"     Ch {ch['number']}: {ch['title'][:50]} (p.{ch['start_page']}-{ch['end_page']})")
        if len(chapters) > 5:
            print(f"     ... and {len(chapters) - 5} more")
        
        return book
    
    def convert_all_pdfs(self):
        """Convert all PDFs to page-based format"""
        print("\n" + "="*70)
        print(" INKSIGHT PAGE-BASED PDF CONVERTER")
        print("="*70)
        
        pdf_files = list(self.pdf_dir.glob("*.pdf"))
        
        if not pdf_files:
            print(" No PDF files found in data/pdfs/")
            return
        
        print(f"\n Found {len(pdf_files)} PDF files")
        print(f" Extracting ALL pages with actual content\n")
        
        books = []
        
        for pdf_path in pdf_files:
            book = self.convert_single_pdf(pdf_path)
            if book:
                books.append(book)
        
        # Save books metadata
        with open(self.books_file, 'w', encoding='utf-8') as f:
            json.dump(books, f, indent=2)
        
        print("\n" + "="*70)
        print(f" SUCCESS! Processed {len(books)} textbooks")
        print(f" books.json updated")
        print(f" Pages saved in: {self.pages_dir}")
        print("="*70)
        
        print("\n SUMMARY:")
        total_pages_all = 0
        for book in books:
            total_pages_all += book['total_pages']
            print(f"  • {book['title'][:45]:<45} | {book['total_pages']:>3} pages | {len(book['chapters'])} ch")
        print(f"\n  TOTAL: {total_pages_all} pages across {len(books)} books")
        print("="*70)
        
        return books
    
    def _estimate_difficulty(self, filename: str) -> str:
        fname = filename.lower()
        if any(word in fname for word in ['intro', 'fundamental', 'basic', 'primer']):
            return "Beginner"
        elif any(word in fname for word in ['advanced', 'graduate']):
            return "Advanced"
        return "Intermediate"

if __name__ == "__main__":
    converter = PageBasedPDFConverter()
    converter.convert_all_pdfs()