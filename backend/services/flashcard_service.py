"""
FlashcardService — InkSight 
=================================================================
Generates educational multiple-choice flashcards from book-page text.
"""

import re
import time
import random
import hashlib
from typing import List, Dict, Optional, Tuple
from collections import defaultdict, Counter

from models.flashcard_models import Flashcard, FlashcardRequest, FlashcardResponse
from services.question_generator import qg_model
from services.distractor_generator import distractor_gen


class FlashcardService:
    """
    Generates educational multiple-choice flashcards by extracting
    actual educational content from the book text.
    """

    def __init__(self):
        self.model_info = "Educational Flashcard Generator (Dynamic Content Extraction)"
        self._cache: Dict[str, Dict] = {}
        self._cache_max = 50
        
        # Educational patterns to identify important content in the book
        self.important_patterns = [
            # Definition patterns
            (r'\b([A-Z][a-zA-Z\s]{2,30}?)\s+(?:is|are|refers to|means|defined as)\s+([^.!?]{10,150}?)(?:\.|;)', 'definition'),
            (r'\b([A-Z][a-zA-Z\s]{2,30}?)\s+(?:can be|may be|is used for)\s+([^.!?]{10,150}?)(?:\.|;)', 'purpose'),
            
            # Key point indicators
            (r'(?:important|key|critical|essential|fundamental|main)\s+(?:point|concept|idea|feature|aspect)\s+(?:is|are)\s+([^.!?]{20,200}?)(?:\.|;)', 'key_point'),
            (r'(?:note that|notice that|observe that|remember that)\s+([^.!?]{15,150}?)(?:\.|;)', 'note'),
            
            # Cause-effect relationships
            (r'(?:because|since|as a result|therefore|thus|hence)\s+([^.!?]{15,150}?)(?:\.|;)', 'cause_effect'),
            
            # Comparison patterns
            (r'(?:unlike|whereas|in contrast to|compared to|different from)\s+([^.!?]{20,150}?)(?:\.|;)', 'comparison'),
            (r'(?:advantage|benefit|pro)\s+(?:of|is)\s+([^.!?]{15,150}?)(?:\.|;)', 'advantage'),
            (r'(?:disadvantage|drawback|con|limitation)\s+(?:of|is)\s+([^.!?]{15,150}?)(?:\.|;)', 'disadvantage'),
            
            # Example patterns
            (r'(?:for example|for instance|e\.g\.|such as)\s+([^.!?]{15,150}?)(?:\.|;)', 'example'),
            
            # Algorithm/steps patterns
            (r'(?:algorithm|process|procedure|method|technique)\s+(?:works|operates|functions)\s+(?:by|as follows|in the following way):?\s*([^.!?]{20,200}?)(?:\.|;)', 'algorithm'),
            
            # Formula/equation patterns
            (r'(?:complexity|runtime|performance|efficiency)\s+(?:is|of)\s+([^.!?]{10,100}?)(?:\.|;)', 'complexity'),
        ]
        
        # Educational question templates by type (used to format extracted content)
        self.question_templates = {
            'definition': [
                "What is {term}?",
                "How would you define {term}?",
                "What does the term '{term}' refer to?"
            ],
            'purpose': [
                "What is the purpose of {term}?",
                "What is {term} used for?",
                "Why would you use {term}?"
            ],
            'key_point': [
                "What is a key point about {concept}?",
                "What important concept does the text highlight about {context}?",
                "According to the text, what is essential to understand about this topic?"
            ],
            'cause_effect': [
                "Why does {context}?",
                "What is the reason for {context}?",
                "What causes {context}?"
            ],
            'comparison': [
                "How does this differ from {context}?",
                "What is the key difference described?",
                "What distinguishes these concepts?"
            ],
            'advantage': [
                "What is an advantage of {context}?",
                "What benefit does this provide?",
                "Why is this approach beneficial?"
            ],
            'disadvantage': [
                "What is a limitation of {context}?",
                "What drawback is mentioned?",
                "What should you be cautious about?"
            ],
            'example': [
                "What example illustrates {context}?",
                "Which of the following is an example of this concept?",
                "What demonstrates this principle in practice?"
            ],
            'algorithm': [
                "How does the {term} algorithm work?",
                "What is the process described for {term}?",
                "What steps are involved in {term}?"
            ],
            'complexity': [
                "What is the complexity of {term}?",
                "How efficient is {term}?",
                "What performance characteristic does {term} have?"
            ]
        }

    # ------------------------------------------------------------------ #
    # Public API
    # ------------------------------------------------------------------ #

    def generate_flashcards(self, request: FlashcardRequest) -> FlashcardResponse:
        """
        Generate educational flashcards by extracting actual content from the book text
        """
        start = time.time()

        cache_key = self._cache_key(request.text, request.num_flashcards, request.difficulty)
        if cache_key in self._cache:
            return FlashcardResponse(**self._cache[cache_key])

        text = self._clean(request.text)
        if len(text) < 150:
            return FlashcardResponse(
                flashcards=[], original_length=len(request.text),
                processing_time=0.0, model_used=self.model_info,
            )

        # Step 1: Extract educational content from the text
        educational_content = self._extract_educational_content(text)
        
        # Step 2: Generate flashcards from extracted content
        flashcards = self._generate_flashcards_from_content(educational_content, request.num_flashcards, text)
        
        # Step 3: If not enough flashcards, extract important sentences
        if len(flashcards) < request.num_flashcards:
            important_sentences = self._extract_important_sentences(text)
            for sentence in important_sentences:
                if len(flashcards) >= request.num_flashcards:
                    break
                card = self._create_flashcard_from_sentence(sentence, text)
                if card and self._is_educational_quality(card):
                    flashcards.append(card)
        
        # Step 4: Final fallback - extract key terms with definitions
        if len(flashcards) < 3:
            key_terms = self._extract_key_terms_with_context(text)
            for term, context in key_terms:
                if len(flashcards) >= request.num_flashcards:
                    break
                card = self._create_definition_flashcard(term, context, text)
                if card:
                    flashcards.append(card)

        elapsed = round(time.time() - start, 2)
        
        # Calculate quality metrics
        quality_metrics = self._calculate_quality_metrics(flashcards)
        blooms_distribution = self._count_blooms_levels(flashcards)
        
        payload = dict(
            flashcards=flashcards,
            original_length=len(request.text),
            processing_time=elapsed,
            model_used=self.model_info,
            quality_metrics=quality_metrics,
            blooms_distribution=blooms_distribution,
            study_recommendations=self._generate_study_recommendations(flashcards)
        )
        self._store(cache_key, payload)
        return FlashcardResponse(**payload)

    def _extract_educational_content(self, text: str) -> List[Dict]:
        """
        Extract educational snippets from the text with their types
        """
        content_items = []
        
        for pattern, content_type in self.important_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE | re.MULTILINE)
            for match in matches:
                groups = match.groups()
                # Get the meaningful capture group (usually the last one)
                for group in reversed(groups):
                    if group and len(group.strip()) > 15:
                        snippet = group.strip()
                        # Determine term if applicable
                        term = None
                        if content_type in ['definition', 'purpose', 'algorithm', 'complexity']:
                            # Try to extract the term from the first capture group
                            for g in groups:
                                if g and len(g.split()) <= 5 and g != snippet:
                                    term = g.strip()
                                    break
                        
                        content_items.append({
                            'type': content_type,
                            'snippet': snippet,
                            'term': term,
                            'context': text[max(0, match.start()-100):min(len(text), match.end()+100)]
                        })
                        break
        
        # Remove duplicates (similar snippets)
        seen = set()
        unique_items = []
        for item in content_items:
            key = item['snippet'][:100].lower()
            if key not in seen:
                seen.add(key)
                unique_items.append(item)
        
        return unique_items

    def _generate_flashcards_from_content(self, content_items: List[Dict], num_needed: int, full_text: str) -> List[Flashcard]:
        """
        Generate flashcards from extracted educational content
        """
        flashcards = []
        used_terms = set()
        
        for item in content_items:
            if len(flashcards) >= num_needed:
                break
            
            snippet = item['snippet']
            content_type = item['type']
            term = item.get('term')
            
            # Create question based on content type
            question = self._create_question_from_snippet(snippet, content_type, term)
            if not question:
                continue
            
            # Create answer (the snippet itself, cleaned)
            answer = self._clean_answer(snippet)
            
            # Check for duplicates
            answer_key = answer.lower()[:50]
            if answer_key in used_terms:
                continue
            used_terms.add(answer_key)
            
            # Generate distractors based on content
            distractors = self._generate_contextual_distractors(answer, snippet, full_text)
            
            # Ensure we have exactly 3 distractors - NOW PASSES full_text
            if len(distractors) < 3:
                distractors = self._fill_distractors(distractors, answer, full_text)
            
            # Determine difficulty based on content complexity
            difficulty = self._assess_difficulty(snippet, content_type)
            
            # Determine Bloom's level
            blooms_level = self._assess_blooms_level(content_type, snippet)
            
            flashcard = Flashcard(
                question=question,
                correct_answer=answer,
                distractors=distractors[:3],
                context=snippet[:300],
                difficulty=difficulty,
                blooms_level=blooms_level,
                explanation=self._generate_brief_explanation(snippet, answer)
            )
            
            flashcards.append(flashcard)
        
        return flashcards

    def _create_question_from_snippet(self, snippet: str, content_type: str, term: Optional[str]) -> Optional[str]:
        """
        Create an educational question from a snippet based on its type
        """
        templates = self.question_templates.get(content_type, self.question_templates['key_point'])
        
        # Choose appropriate template
        template = random.choice(templates)
        
        # Format the template
        if '{term}' in template and term:
            question = template.format(term=term)
        elif '{concept}' in template:
            # Extract main concept (first few words of snippet)
            concept = ' '.join(snippet.split()[:4]).rstrip(',')
            question = template.format(concept=concept)
        elif '{context}' in template:
            # Use the snippet itself or part of it
            context = snippet[:100] if len(snippet) > 100 else snippet
            question = template.format(context=context)
        else:
            # Generic educational question format
            question = f"According to the text, {snippet[:50].lower()}..."
        
        # Clean and format
        question = question[0].upper() + question[1:] if question else question
        if not question.endswith('?'):
            question += '?'
        
        return question

    def _clean_answer(self, snippet: str) -> str:
        """
        Clean the snippet to be a proper answer
        """
        # Remove leading articles
        answer = re.sub(r'^(a|an|the)\s+', '', snippet, flags=re.IGNORECASE)
        
        # Truncate if too long
        if len(answer) > 120:
            answer = answer[:117] + "..."
        
        # Ensure proper capitalization
        if answer and answer[0].islower():
            answer = answer[0].upper() + answer[1:]
        
        return answer

    def _generate_contextual_distractors(self, correct: str, snippet: str, full_text: str) -> List[str]:
        """
        Generate distractors from the actual book content (not generic lists)
        """
        distractors = []
        seen = {correct.lower()}
        
        # Method 1: Extract other important concepts from nearby text
        # Find sentences around the snippet
        pos = full_text.lower().find(snippet.lower())
        if pos != -1:
            # Get surrounding text
            start = max(0, pos - 300)
            end = min(len(full_text), pos + len(snippet) + 500)
            surrounding = full_text[start:end]
            
            # Extract potential distractor candidates 
            sentences = re.split(r'[.!?]+', surrounding)
            for sent in sentences:
                sent = sent.strip()
                if len(distractors) >= 5:
                    break
                if (15 < len(sent) < 100 and 
                    sent.lower() != correct.lower() and
                    not any(d.lower() in sent.lower() for d in distractors) and
                    sent.lower() not in seen):
                    # Check if this sentence is about a different concept
                    if not any(word in sent.lower() for word in ['also', 'additionally', 'furthermore']):
                        clean_sent = self._clean_answer(sent)
                        if clean_sent not in seen:
                            distractors.append(clean_sent)
                            seen.add(clean_sent.lower())
        
        # Method 2: Extract from other parts of the text
        if len(distractors) < 3:
            sentences = re.split(r'[.!?]+', full_text)
            random.shuffle(sentences)
            for sent in sentences:
                if len(distractors) >= 3:
                    break
                sent = sent.strip()
                if (20 < len(sent) < 100 and 
                    sent.lower() != correct.lower() and
                    sent.lower() not in seen and
                    not any(word in sent.lower() for word in ['figure', 'table', 'example'])):
                    distractors.append(self._clean_answer(sent))
                    seen.add(sent.lower())
        
        return distractors[:3]

    def _fill_distractors(self, distractors: List[str], correct: str, full_text: str = "") -> List[str]:
        """
        Fill missing distractors with Real content from the book 
        """
        # First, try to get more real distractors from the text
        if full_text and len(distractors) < 3:
            # Find important sentences that don't contain the correct answer
            sentences = re.split(r'[.!?]+', full_text)
            random.shuffle(sentences)
            
            for sent in sentences:
                if len(distractors) >= 3:
                    break
                sent = sent.strip()
                if (20 < len(sent) < 100 and 
                    correct.lower() not in sent.lower() and
                    sent not in distractors and
                    not any(d.lower() in sent.lower() for d in distractors)):
                    distractors.append(sent)
        
        # If still need more, use other definitions from the text
        if len(distractors) < 3 and full_text:
            # Extract other definitions
            def_pattern = r'([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\s+(?:is|are)\s+([^.!?]{10,80}?)(?:\.|;)'
            matches = re.findall(def_pattern, full_text, re.IGNORECASE)
            random.shuffle(matches)
            
            for term, definition in matches:
                if len(distractors) >= 3:
                    break
                if term.lower() != correct.lower() and definition not in distractors:
                    distractors.append(definition[:80])
        
        # Last resort - use educational but not generic text
        while len(distractors) < 3:
            educational_fallbacks = [
                "This concept is explained in a different section",
                "The book discusses this elsewhere",
                "This relates to another topic in the chapter"
            ]
            for fb in educational_fallbacks:
                if fb not in distractors:
                    distractors.append(fb)
                    break
        
        return distractors

    def _extract_important_sentences(self, text: str) -> List[str]:
        """
        Extract sentences that contain important educational content
        """
        important_sentences = []
        sentences = re.split(r'[.!?]+', text)
        
        # Keywords that indicate important content
        importance_keywords = [
            'important', 'key', 'critical', 'essential', 'fundamental',
            'significant', 'notable', 'crucial', 'primary', 'main',
            'remember', 'note', 'understand', 'learn', 'concept'
        ]
        
        for sent in sentences:
            sent = sent.strip()
            sent_lower = sent.lower()
            
            # Check for importance indicators
            if any(kw in sent_lower for kw in importance_keywords):
                if 30 < len(sent) < 150:
                    important_sentences.append(sent)
            # Also capture sentences with definitions
            elif any(pattern in sent_lower for pattern in ['is a', 'is an', 'refers to', 'defined as']):
                if 30 < len(sent) < 150:
                    important_sentences.append(sent)
        
        return important_sentences[:10]

    def _extract_key_terms_with_context(self, text: str) -> List[Tuple[str, str]]:
        """
        Extract key terms with their definitions from the text
        """
        terms = []
        
        # Pattern for definitions: "X is a Y" or "X refers to Y"
        def_patterns = [
            r'\b([A-Z][a-zA-Z\s]{2,30}?)\s+(?:is|are)\s+(?:a|an)?\s*([^.!?]{10,100}?)(?:\.|;)',
            r'\b([A-Z][a-zA-Z\s]{2,30}?)\s+refers to\s+([^.!?]{10,100}?)(?:\.|;)',
            r'\b([A-Z][a-zA-Z\s]{2,30}?)\s+means\s+([^.!?]{10,100}?)(?:\.|;)',
        ]
        
        for pattern in def_patterns:
            matches = re.finditer(pattern, text, re.IGNORECASE)
            for match in matches:
                term = match.group(1).strip()
                definition = match.group(2).strip()
                if 3 < len(term) < 40 and 10 < len(definition) < 150:
                    terms.append((term, definition))
        
        return terms[:10]

    def _create_definition_flashcard(self, term: str, definition: str, full_text: str) -> Optional[Flashcard]:
        """
        Create a flashcard from a term and its definition
        """
        question = f"What is {term}?"
        answer = definition
        
        # Generate distractors from other terms in the text
        distractors = []
        other_terms = self._extract_key_terms_with_context(full_text)[:5]
        for other_term, other_def in other_terms:
            if other_term.lower() != term.lower() and other_def not in distractors:
                # Use the other term's definition as a distractor
                short_def = other_def[:80] + "..." if len(other_def) > 80 else other_def
                distractors.append(short_def)
                if len(distractors) >= 3:
                    break
        
        if len(distractors) < 3:
            distractors = self._fill_distractors(distractors, answer, full_text)
        
        return Flashcard(
            question=question,
            correct_answer=answer,
            distractors=distractors[:3],
            context=definition,
            difficulty="medium",
            blooms_level="remember",
            explanation=f"{term} is defined as: {definition}"
        )

    def _create_flashcard_from_sentence(self, sentence: str, full_text: str) -> Optional[Flashcard]:
        """
        Create a flashcard from an important sentence
        """
        # Extract the main concept (first noun phrase)
        concept_match = re.search(r'\b([A-Z][a-zA-Z\s]{2,30}?)\b', sentence)
        if concept_match:
            concept = concept_match.group(1)
            question = f"What does the text say about {concept}?"
        else:
            # Use the first few words as concept
            words = sentence.split()[:4]
            question = f"According to the text, what is important about {' '.join(words)}?"
        
        answer = self._clean_answer(sentence)
        
        # Generate distractors from other sentences
        distractors = []
        sentences = re.split(r'[.!?]+', full_text)
        for sent in sentences:
            sent = sent.strip()
            if len(distractors) >= 3:
                break
            if (20 < len(sent) < 120 and 
                sent.lower() != sentence.lower() and
                sent not in distractors):
                distractors.append(self._clean_answer(sent))
        
        if len(distractors) < 3:
            distractors = self._fill_distractors(distractors, answer, full_text)
        
        return Flashcard(
            question=question,
            correct_answer=answer,
            distractors=distractors[:3],
            context=sentence,
            difficulty="medium",
            blooms_level="understand",
            explanation="This is a key point from the text."
        )

    def _assess_difficulty(self, snippet: str, content_type: str) -> str:
        """
        Assess difficulty based on content complexity
        """
        # Long snippets are harder
        if len(snippet) > 100:
            return "hard"
        elif len(snippet) > 50:
            return "medium"
        
        # Complex content types
        complex_types = ['algorithm', 'complexity', 'comparison']
        if content_type in complex_types:
            return "hard"
        
        # Simple content types
        simple_types = ['definition', 'example']
        if content_type in simple_types:
            return "easy"
        
        return "medium"

    def _assess_blooms_level(self, content_type: str, snippet: str) -> str:
        """
        Assess Bloom's taxonomy level based on content type
        """
        level_mapping = {
            'definition': 'remember',
            'purpose': 'understand',
            'key_point': 'understand',
            'note': 'remember',
            'cause_effect': 'understand',
            'comparison': 'analyze',
            'advantage': 'evaluate',
            'disadvantage': 'evaluate',
            'example': 'apply',
            'algorithm': 'analyze',
            'complexity': 'analyze'
        }
        return level_mapping.get(content_type, 'understand')

    def _generate_brief_explanation(self, snippet: str, answer: str) -> str:
        """
        Generate a brief educational explanation
        """
        if len(snippet) > 100:
            explanation = snippet[:97] + "..."
        else:
            explanation = snippet
        return f"This is directly from the text: {explanation}"

    def _is_educational_quality(self, flashcard: Flashcard) -> bool:
        """
        Check if the flashcard has educational value
        """
        # Question must be a proper question
        if not flashcard.question.endswith('?'):
            return False
        
        # Answer should be meaningful
        if len(flashcard.correct_answer) < 10:
            return False
        
        # Distractors should be distinct
        if len(set(flashcard.distractors)) < 2:
            return False
        
        return True

    def _clean(self, text: str) -> str:
        """Clean text for processing"""
        if not text:
            return ""
        
        text = re.sub(r'---?PAGE_\d+---?', ' ', text)
        text = re.sub(r'\[\d+\]', '', text)
        text = re.sub(r'https?://\S+', '', text)
        text = re.sub(r'\s+', ' ', text)
        return text.strip()

    def _calculate_quality_metrics(self, flashcards: List[Flashcard]) -> Dict:
        """Calculate quality metrics for generated flashcards"""
        if not flashcards:
            return {"overall_score": 0, "educational_value": 0}
        
        scores = []
        for f in flashcards:
            score = 0
            # Question quality
            if f.question.endswith('?'):
                score += 25
            if len(f.question) > 15:
                score += 25
            
            # Answer quality
            if len(f.correct_answer) > 10:
                score += 25
            
            # Distractor quality
            if len(set(f.distractors)) >= 2:
                score += 25
            
            scores.append(score)
        
        return {
            "overall_score": sum(scores) / len(scores) if scores else 0,
            "educational_value": "high" if sum(scores) / len(scores) > 70 else "medium"
        }

    def _count_blooms_levels(self, flashcards: List[Flashcard]) -> Dict[str, int]:
        """Count flashcards by Bloom's level"""
        counts = defaultdict(int)
        for f in flashcards:
            if hasattr(f, 'blooms_level'):
                counts[f.blooms_level] += 1
        return dict(counts)

    def _generate_study_recommendations(self, flashcards: List[Flashcard]) -> List[str]:
        """Generate personalized study recommendations"""
        if not flashcards:
            return []
        
        recommendations = [
            "Review each flashcard and try to recall the answer before looking at options",
            "Pay attention to the context provided - it comes directly from the text",
            "If you get a question wrong, re-read that section in the book"
        ]
        
        # Add Bloom's level specific recommendations
        blooms_counts = self._count_blooms_levels(flashcards)
        if blooms_counts.get('remember', 0) > 2:
            recommendations.append("Try to explain concepts in your own words to deepen understanding")
        if blooms_counts.get('evaluate', 0) > 0:
            recommendations.append("For evaluation questions, think about why certain approaches are better")
        
        return recommendations

    def _cache_key(self, text: str, num: int, diff: str) -> str:
        return hashlib.md5(f"{text[:300]}|{num}|{diff}".encode()).hexdigest()

    def _store(self, key: str, value: Dict):
        if len(self._cache) >= self._cache_max:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = value

    def clear_cache(self):
        self._cache.clear()

    # Convenience wrappers for page/chapter endpoints
    def generate_for_page(self, book_id: str, page_number: int, num_flashcards: int = 5) -> Dict:
        from services.book_service import book_service
        page = book_service.get_page(book_id, page_number)
        if not page:
            return {"error": "Page not found"}

        parts = []
        for pn in [page_number - 1, page_number, page_number + 1]:
            p = book_service.get_page(book_id, pn)
            if p and p.get("content"):
                parts.append(p["content"])
        text = "\n\n".join(parts)

        if len(text) < 80:
            return {"error": "Page content too short", "book_id": book_id, "page": page_number}

        result = self.generate_flashcards(FlashcardRequest(
            text=text, num_flashcards=num_flashcards, difficulty="mixed",
        ))
        return {
            "book_id": book_id,
            "page": page_number,
            "book_title": page.get("book_title", ""),
            "chapter_title": page.get("chapter_title"),
            "flashcards": [f.dict() for f in result.flashcards],
            "total_generated": len(result.flashcards),
            "processing_time": result.processing_time,
            "quality_metrics": result.quality_metrics,
            "blooms_distribution": result.blooms_distribution,
            "study_recommendations": result.study_recommendations
        }

    def generate_for_chapter(self, book_id: str, chapter_number: int, num_flashcards: int = 10) -> Dict:
        from services.book_service import book_service
        chapter_data = book_service.get_chapter_pages(book_id, chapter_number)
        if not chapter_data:
            return {"error": "Chapter not found"}
        text = "\n\n".join(
            p["content"] for p in chapter_data["pages"] if p.get("content")
        )[:15000]
        if len(text) < 100:
            return {"error": "Chapter content too short"}
        result = self.generate_flashcards(FlashcardRequest(
            text=text, num_flashcards=num_flashcards, difficulty="mixed",
        ))
        return {
            "book_id": book_id,
            "book_title": chapter_data["book_title"],
            "chapter": chapter_data["chapter"],
            "flashcards": [f.dict() for f in result.flashcards],
            "total_generated": len(result.flashcards),
            "processing_time": result.processing_time,
            "total_pages_in_chapter": len(chapter_data["pages"]),
            "quality_metrics": result.quality_metrics,
            "blooms_distribution": result.blooms_distribution,
            "study_recommendations": result.study_recommendations
        }

    def generate_for_page_range(self, book_id: str, start_page: int, end_page: int, num_flashcards: int = 8) -> Dict:
        from services.book_service import book_service
        book = book_service.get_book(book_id)
        if not book:
            return {"error": "Book not found"}
        parts, pages_used = [], []
        for pn in range(start_page, end_page + 1):
            p = book_service.get_page(book_id, pn)
            if p and p.get("content"):
                parts.append(p["content"])
                pages_used.append(pn)
        text = "\n\n".join(parts)[:15000]
        if len(text) < 100:
            return {"error": "No content found in page range"}
        result = self.generate_flashcards(FlashcardRequest(
            text=text, num_flashcards=num_flashcards, difficulty="mixed",
        ))
        return {
            "book_id": book_id,
            "book_title": book["title"],
            "page_range": f"{start_page}-{end_page}",
            "pages": pages_used,
            "flashcards": [f.dict() for f in result.flashcards],
            "total_generated": len(result.flashcards),
            "processing_time": result.processing_time,
            "pages_covered": len(pages_used),
            "quality_metrics": result.quality_metrics,
            "blooms_distribution": result.blooms_distribution,
            "study_recommendations": result.study_recommendations
        }


# Global singleton
flashcard_service = FlashcardService()