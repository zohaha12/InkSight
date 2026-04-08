import re
import time
from typing import List, Dict, Optional
import torch

class LocalSummarizer:

    def __init__(self):
        self.model_name = "google/flan-t5-base"
        self.tokenizer = None
        self.model = None
        # Use GPU if available, otherwise CPU
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.is_loaded = False

        print(f"Summarizer will run on: {self.device}")

        # --- Regex patterns for extracting educational components ---
        # These run on the raw text, not the model output, so they're fast

        # Catches sentences like "X is defined as..." or "known as X"
        self.definition_patterns = [
            r'\b([A-Z][a-z]+(?:\s+[A-Z][a-z]+){0,3})\s+(?:is|are|refers to|means|defined as)\s+([^.!?]{10,150}?)(?:\.|;|:)',
            r'(?:called|known as|termed)\s+(?:a|an|the)?\s*([A-Za-z][a-zA-Z\s]{3,40}?)\s+([^.!?]{10,150}?)(?:\.|;|:)',
            r'\b([A-Z][a-zA-Z\s]{2,30}?)\s+can be\s+(?:defined as|described as)\s+([^.!?]{10,150}?)(?:\.|;)',
        ]

        # Catches "for example...", "for instance...", "e.g...."
        self.example_patterns = [
            r'(?:for example|for instance|e\.g\.|such as)\s+([^.!?]{10,150}?)(?:\.|;)',
            r'(?:consider|take|imagine)\s+([^.!?]{10,150}?)(?:\.|;)',
        ]

        # Catches "used in...", "applied to...", "enables..."
        self.application_patterns = [
            r'(?:used in|applied to|useful for|helps to|enables|employed in)\s+([^.!?]{10,150}?)(?:\.|;)',
            r'(?:application|use case|practical|real-world)\s+(?:of|for)?\s*([^.!?]{10,150}?)(?:\.|;)',
        ]

        # Catches chapter intro sentences like "In this chapter we will..."
        self.objective_patterns = [
            r'(?:In this chapter|Here|We will|You will)\s+(?:learn|study|explore|understand|examine)\s+([^.!?]{10,150}?)(?:\.|;)',
            r'(?:objectives?|goals?)(?:\s+are:|\s+include:|\s+to)\s*([^.!?]{20,200}?)(?:\.|;)',
            r'(?:By the end of|After reading this|Upon completing)\s+(?:you will|we will|students will)\s+([^.!?]{10,150}?)(?:\.|;)',
            r'(?:this section|this chapter)\s+(?:aims to|covers|focuses on)\s+([^.!?]{10,150}?)(?:\.|;)',
        ]

        # Catches sentences with "important concept is..." or "main idea is..."
        self.concept_patterns = [
            r'\b(?:important|key|crucial|essential|fundamental|critical)\s+(?:concept|idea|principle|aspect)\s+(?:is|are)\s+([^.!?]{15,150}?)(?:\.|;)',
            r'\b(?:the main|a central|a core)\s+(?:concept|idea)\s+(?:is|involves)\s+([^.!?]{15,150}?)(?:\.|;)',
        ]

         # Words that signal an important sentence — used by the fallback extractor
        self.importance_keywords = [
            'important', 'key', 'critical', 'essential', 'fundamental', 'significant',
            'notable', 'crucial', 'primary', 'main', 'remember', 'note', 'understand',
            'learn', 'concept', 'definition', 'principle'
        ]

        # CS domain terms — used to identify key concepts in technical chapters
        self.cs_terms = {
            'algorithm', 'data structure', 'function', 'class', 'object', 'variable',
            'array', 'list', 'tree', 'graph', 'stack', 'queue', 'heap', 'hash',
            'recursion', 'iteration', 'inheritance', 'polymorphism', 'encapsulation',
            'abstraction', 'interface', 'compiler', 'interpreter', 'complexity',
            'performance', 'optimization', 'memory', 'thread', 'process', 'sorting',
            'searching', 'binary', 'recursive', 'iterative', 'loop', 'condition',
            'pointer', 'reference', 'database', 'query', 'network', 'protocol',
            'encryption', 'authentication', 'framework', 'library', 'api', 'endpoint'
        }

        # Stores the last extraction result
        self.last_extraction = None

    # ── Model loading ─────────────────────────────────────────────────────────

    def load(self):
        # Don't reload if already in memory
        if self.model is not None:
            return
        print(f"\n Loading {self.model_name}...")
        print("   Downloading ~1GB on first run — please wait...")
        start = time.time()
        try:
            from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_name)
            self.model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
            self.model.to(self.device)
            # eval() disables dropout
            self.model.eval()
            self.is_loaded = True
            print(f" Summarizer loaded on {self.device} in {time.time()-start:.1f}s")
        except Exception as e:
            print(f" Failed to load model: {e}")
            self.is_loaded = False
            raise

    # ── Text cleaning ─────────────────────────────────────────────────────────

    def preprocess_text(self, text: str) -> str:
        """
        Deep clean of raw PDF-extracted text.
        Fixes hyphenated line-breaks, removes page markers, bullets,
        footnote numbers, URLs, and excessive whitespace.
        """
        # Fix hyphenated line breaks from PDF extraction (e.g. "technol-\nogy")
        text = re.sub(r'(\w)-\s*\n\s*(\w)', r'\1\2', text)

        # Remove page markers our system adds
        text = re.sub(r'---?\s*PAGE[_\s]\d+\s*---?', ' ', text, flags=re.IGNORECASE)
        text = re.sub(r'---?\s*Page\s*\d+\s*---?', ' ', text, flags=re.IGNORECASE)

        # Remove [Page N] markers from PDF
        text = re.sub(r'\[Page\s*\d+\]', '', text, flags=re.IGNORECASE)

        # Remove footnote numbers like [1], [2], (1), (2)
        text = re.sub(r'\[\d+\]', '', text)
        text = re.sub(r'\(\d+\)', '', text)

        # Remove URLs
        text = re.sub(r'https?://\S+', '', text)
        text = re.sub(r'www\.\S+', '', text)

        # Remove bullet characters and list markers
        text = re.sub(r'^\s*[•·▪▸►\-\*]\s*', ' ', text, flags=re.MULTILINE)
        text = re.sub(r'^\s*\d+\.\s+', ' ', text, flags=re.MULTILINE)

        # Remove non-printable characters
        text = re.sub(r'[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]', ' ', text)

        # Collapse multiple spaces and newlines
        text = re.sub(r'\n{2,}', ' ', text)
        text = re.sub(r'\s{2,}', ' ', text)

        # Remove very short lines that are just page headers/footers
        lines = text.split('\n')
        lines = [l for l in lines if len(l.strip()) > 15]
        text = ' '.join(lines)

        return text.strip()

    # ── Chunk-merge pipeline ───────────────────────────────────────────────

    def _split_into_chunks(self, text: str, max_chars: int = 1800) -> List[str]:
        """
        Split text into sentence-boundary-aligned chunks of max_chars each.
        This is how we get around Flan-T5's 512-token input limit —
        instead of cutting the chapter off, we process it in pieces.
        """
        # Split at sentence boundaries
        sentences = re.split(r'(?<=[.!?])\s+', text)
        chunks = []
        current = ""

        for sent in sentences:
            sent = sent.strip()
            if not sent:
                continue
            if len(current) + len(sent) + 1 <= max_chars:
                current = (current + " " + sent).strip()
            else:
                if current:
                    chunks.append(current)
                # If single sentence is too long, truncate it
                current = sent[:max_chars]

        if current:
            chunks.append(current)

        return chunks

    def _summarise_chunk(self, chunk: str, instruction: str,
                         max_len: int, min_len: int) -> str:
        """
        Summarise one chunk using Flan-T5.
        Uses greedy beam search.
        """
        prompt = f"{instruction}\n\n{chunk}"

        inputs = self.tokenizer(
            prompt,
            max_length=512,
            truncation=True,
            return_tensors="pt",
            padding=False
        ).to(self.device)

        with torch.no_grad():
            outputs = self.model.generate(
                inputs["input_ids"],
                max_new_tokens=max_len,
                min_new_tokens=min_len,
                num_beams=4,            # beam search — deterministic, good quality
                early_stopping=True,
                no_repeat_ngram_size=4, # prevents repeating phrases
                repetition_penalty=1.3, # penalises copying source verbatim
                length_penalty=1.2,     # encourages longer amd more complete summaries
            )

        result = self.tokenizer.decode(outputs[0], skip_special_tokens=True)

        # Clean up any leaked instruction prefix
        for prefix in [instruction, "summarize:", "summary:", "Summarize:"]:
            result = result.replace(prefix, "").strip()

        return result.strip()

    def _generate_ai_summary(self, text: str, academic_level: str,
                             max_length: int) -> str:
        """
        Main summary logic:
        1. Split chapter into chunks 
        2. Summarise each chunk individually
        3. If multiple chunks, merge their summaries into one final summary
        """
        if not self.is_loaded:
            self.load()
        if not self.is_loaded:
            return self._generate_fallback_summary(text, academic_level)

        #  Flan-T5 responds well to clear instructions
        instructions = {
            "highschool": "Summarize this text in simple, clear language suitable for a student:",
            "university": "Write a concise academic summary of the following text, covering the main concepts and their significance:",
            "graduate":   "Provide a detailed technical summary of the following text, highlighting key concepts, methods, and contributions:",
        }
        instruction = instructions.get(academic_level, instructions["university"])

        # Per-chunk generation lengths
        chunk_max = 80
        chunk_min = 25
        final_max = max_length
        final_min = 60

        try:
            chunks = self._split_into_chunks(text, max_chars=1800)

            if not chunks:
                return self._generate_fallback_summary(text, academic_level)

            # Summarise each chunk
            chunk_summaries = []
            for i, chunk in enumerate(chunks[:6]):  # cap at 6 chunks max
                s = self._summarise_chunk(chunk, instruction, chunk_max, chunk_min)
                if s and len(s) > 15:
                    chunk_summaries.append(s)

            if not chunk_summaries:
                return self._generate_fallback_summary(text, academic_level)

            # If only one chunk, return it directly
            if len(chunk_summaries) == 1:
                summary = chunk_summaries[0]
            else:
                # Merge: summarise the combined chunk summaries
                merged_input = " ".join(chunk_summaries)
                merge_instruction = (
                    "Combine these partial summaries into one coherent, "
                    "well-written paragraph summary:"
                )
                summary = self._summarise_chunk(
                    merged_input, merge_instruction, final_max, final_min
                )

                # Fallback: if merge produced garbage, just join them
                if not summary or len(summary) < 30:
                    summary = " ".join(chunk_summaries)
                    if len(summary) > 500:
                        summary = summary[:497] + "..."

            # Make sure the summary ends with proper punctuation
            summary = summary.strip()
            if summary and not summary[-1] in '.!?':
                summary += '.'

            return summary

        except Exception as e:
            print(f" AI summary error: {e}")
            return self._generate_fallback_summary(text, academic_level)

    # ── Fallback (no model) ───────────────────────────────────────────────────

    def _generate_fallback_summary(self, text: str, academic_level: str) -> str:
        """If the model isn't available, pick the most important-sounding
        sentences from the text as a basic extractive summary.
        """
        sentences = re.split(r'[.!?]+', text)
        important = []
        for sent in sentences:
            sent = sent.strip()
            if any(kw in sent.lower() for kw in self.importance_keywords):
                if 20 < len(sent) < 200:
                    important.append(sent)

        if important:
            summary = '. '.join(important[:3]) + '.'
        else:
            # Just take the first few sentences as a last resort
            first = [s.strip() for s in sentences[:3] if len(s.strip()) > 20]
            summary = '. '.join(first) + '.' if first else "Key concepts from this section."

        # High school summaries should be shorter  
        max_len = 150 if academic_level == "highschool" else 350
        if len(summary) > max_len:
            summary = summary[:max_len - 3] + "..."

        return summary

    # ── Educational extraction helpers ───────────────────────────────────────

    def extract_learning_objectives(self, text: str) -> List[str]:
        # Scans for "In this chapter we will..." style sentences
        objectives, seen = [], set()
        for pattern in self.objective_patterns:
            for match in re.findall(pattern, text, re.IGNORECASE):
                cleaned = self._clean_extracted_text(match)
                if 15 < len(cleaned) < 150 and cleaned not in seen:
                    seen.add(cleaned)
                    objectives.append(cleaned)
        return objectives[:3]

    def extract_definitions(self, text: str) -> List[Dict[str, str]]:
        # Scans for "X is defined as..." or "known as X" style sentences
        definitions, seen_terms = [], set()
        for pattern in self.definition_patterns:
            for match in re.findall(pattern, text, re.IGNORECASE):
                if not isinstance(match, tuple) or len(match) < 2:
                    continue
                term = match[0].strip().lower()
                definition = match[1].strip()
                if len(term) < 3 or len(term) > 50:
                    continue
                if len(definition) < 10 or len(definition) > 200:
                    continue
                # Skip generic words that slip through the regex
                if term in ['this', 'that', 'these', 'those', 'the', 'a', 'an', 'it']:
                    continue
                if term not in seen_terms:
                    seen_terms.add(term)
                    definitions.append({
                        'term': term.title(),
                        'definition': self._clean_extracted_text(definition)
                    })
        return definitions[:5]

    def extract_examples(self, text: str) -> List[str]:
        # Scans for "for example..." or "for instance..." sentences
        examples, seen = [], set()
        for pattern in self.example_patterns:
            for match in re.findall(pattern, text, re.IGNORECASE):
                cleaned = self._clean_extracted_text(match)
                cleaned = re.sub(r'^[,;:\s]+', '', cleaned).strip()
                if 10 < len(cleaned) < 150 and cleaned not in seen:
                    if cleaned[0].islower():
                        cleaned = cleaned[0].upper() + cleaned[1:]
                    seen.add(cleaned)
                    examples.append(cleaned)
        return examples[:3]

    def extract_applications(self, text: str) -> List[str]:
        # Scans for "used in..." or "applied to..." sentences
        applications, seen = [], set()
        for pattern in self.application_patterns:
            for match in re.findall(pattern, text, re.IGNORECASE):
                cleaned = self._clean_extracted_text(match)
                if 10 < len(cleaned) < 150 and cleaned not in seen:
                    seen.add(cleaned)
                    applications.append(cleaned)
        return applications[:3]

    def extract_key_concepts(self, text: str, summary: str = "") -> List[Dict[str, str]]:
        """
        Finds CS domain terms from the cs_terms set and pulls the
        sentence that defines them. Falls back to concept_patterns
        if fewer than 3 terms are found.
        """
        concepts, seen = [], set()
        for term in self.cs_terms:
            pattern = rf'([^.!?]*\b{re.escape(term)}\b[^.!?]*?(?:is|are|refers to|means|defined as)[^.!?]*?[.!?])'
            for match in re.findall(pattern, text, re.IGNORECASE):
                if term not in seen and len(match) > 30:
                    seen.add(term)
                    concepts.append({
                        'concept': term.title(),
                        'explanation': self._clean_extracted_text(match[:150])
                    })
                    break
        # Top up with general concept patterns if we didn't find enough CS terms
        if len(concepts) < 3:
            for pattern in self.concept_patterns:
                for match in re.findall(pattern, text, re.IGNORECASE):
                    if isinstance(match, tuple):
                        match = match[0] if match[0] else match[-1]
                    cleaned = self._clean_extracted_text(match)
                    if 20 < len(cleaned) < 150:
                        name = ' '.join(cleaned.split()[:3]).rstrip(',')
                        if name.lower() not in seen:
                            seen.add(name.lower())
                            concepts.append({
                                'concept': name[:30],
                                'explanation': cleaned[:120] + ('...' if len(cleaned) > 120 else '')
                            })
        return concepts[:5]

    def extract_important_sentences(self, text: str) -> List[str]:
        # Generic fallback — pulls sentences that contain importance keywords
        important = []
        for sent in re.split(r'[.!?]+', text):
            sent = sent.strip()
            if any(kw in sent.lower() for kw in self.importance_keywords):
                if 30 < len(sent) < 200:
                    important.append(self._clean_extracted_text(sent))
        return important[:5]

    def _clean_extracted_text(self, text: str) -> str:
        # Removes extra spaces and non-standard characters from extracted snippets
        if not text:
            return ""
        text = ' '.join(text.split())
        text = re.sub(r'[^\w\s.,;:!?\-]', '', text)
        return text.strip()

    # ── Main public method ────────────────────────────────────────────────────

    def generate_educational_summary(self, text: str, max_length: int = 200,
                                     academic_level: str = "university") -> Dict:
        """
        Main entry point. Generates a full educational summary with
        learning objectives, definitions, examples, applications, key concepts.
        """
        if not self.is_loaded:
            try:
                self.load()
            except Exception as e:
                return self._get_fallback_result(text, academic_level, str(e))

        clean_text = self.preprocess_text(text)

        if len(clean_text) < 100:
            return self._get_fallback_result(clean_text, academic_level, "Text too short")

        # Extract educational components (rule-based, fast)
        learning_objectives = self.extract_learning_objectives(clean_text)
        definitions         = self.extract_definitions(clean_text)
        examples            = self.extract_examples(clean_text)
        applications        = self.extract_applications(clean_text)

        # Generate AI summary (chunk-merge pipeline)
        ai_summary = self._generate_ai_summary(clean_text, academic_level, max_length)

        # Extract key concepts
        key_concepts = self.extract_key_concepts(clean_text, ai_summary)

        # If the patterns found no objectives, infer one from what we did find
        if not learning_objectives and definitions:
            learning_objectives = [f"Understand {definitions[0]['term']} and its applications."]
        elif not learning_objectives and key_concepts:
            learning_objectives = [f"Learn about {key_concepts[0]['concept']} and related concepts."]

        # Use important sentences as examples if none found
        if not examples:
            examples = self.extract_important_sentences(clean_text)[:2]

        # Cache extraction results in case get_extraction_summary() is called later
        self.last_extraction = {
            "learning_objectives": learning_objectives,
            "definitions": definitions,
            "examples": examples,
            "applications": applications,
            "key_concepts": key_concepts
        }

        return {
            "summary": ai_summary,
            "learning_objectives": learning_objectives,
            "definitions": definitions,
            "examples": examples,
            "applications": applications,
            "key_concepts": key_concepts,
            "original_length": len(text),
            "summary_length": len(ai_summary),
            "academic_level": academic_level,
            "components": {
                "has_objectives":    len(learning_objectives) > 0,
                "has_definitions":   len(definitions) > 0,
                "has_examples":      len(examples) > 0,
                "has_applications":  len(applications) > 0,
                "has_key_concepts":  len(key_concepts) > 0
            }
        }

    def _get_fallback_result(self, text: str, academic_level: str, error: str) -> Dict:
        # Returns a result using only the rule-based extractors when the model fails
        summary          = self._generate_fallback_summary(text, academic_level)
        clean_text       = self.preprocess_text(text)
        learning_objectives = self.extract_learning_objectives(clean_text)
        definitions      = self.extract_definitions(clean_text)
        examples         = self.extract_examples(clean_text)
        applications     = self.extract_applications(clean_text)
        key_concepts     = self.extract_key_concepts(clean_text)
        return {
            "summary": f"[Note: {error[:100]}] {summary}" if error else summary,
            "learning_objectives": learning_objectives,
            "definitions": definitions,
            "examples": examples,
            "applications": applications,
            "key_concepts": key_concepts,
            "original_length": len(text),
            "summary_length": len(summary),
            "academic_level": academic_level,
            "components": {
                "has_objectives":    len(learning_objectives) > 0,
                "has_definitions":   len(definitions) > 0,
                "has_examples":      len(examples) > 0,
                "has_applications":  len(applications) > 0,
                "has_key_concepts":  len(key_concepts) > 0
            }
        }

    # ── Formatting & info ─────────────────────────────────────────────────────

    def format_for_learning(self, result: Dict) -> str:
        # Formats the summary result as a readable plain-text study sheet
        # Used when the frontend requests format_output=true
        output = [" Summary", result['summary'], ""]
        if result['learning_objectives']:
            output.append("Learning Objectives:")
            for i, obj in enumerate(result['learning_objectives'], 1):
                output.append(f"   {i}. {obj}")
            output.append("")
        if result['key_concepts']:
            output.append(" **Key Concepts:")
            for c in result['key_concepts']:
                output.append(f"   • **{c['concept']}**: {c['explanation']}")
            output.append("")
        if result['definitions']:
            output.append(" Definitions:")
            for d in result['definitions']:
                output.append(f"   • **{d['term']}**: {d['definition']}")
            output.append("")
        if result['examples']:
            output.append(" Examples:")
            for ex in result['examples']:
                output.append(f"   • {ex}")
            output.append("")
        if result['applications']:
            output.append(" Practical Applications")
            for ap in result['applications']:
                output.append(f"   • {ap}")
        return "\n".join(output)

    def get_extraction_summary(self) -> Dict:
        # Returns whatever was extracted in the most recent call
        return self.last_extraction or {"status": "No extraction performed yet"}

    def get_model_info(self) -> Dict:
        return {
            "name":   self.model_name,
            "device": self.device,
            "status": "loaded" if self.is_loaded else "not loaded",
            "type":   "Educational Summarizer — chunk-merge strategy",
        }


# Global instance
summarizer = LocalSummarizer()