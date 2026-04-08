from sentence_transformers import SentenceTransformer, util
import numpy as np
import re
import time
from typing import List, Set

"""
Generate plausible distractors using Sentence-BERT
"""

class DistractorGenerator:
    def __init__(self):
        # all-MiniLM-L6-v2 is a small but effective SBERT model making it fast on CPU
        self.model_name = "all-MiniLM-L6-v2"
        self.model = None
        self.is_loaded = False
        self.load_attempted = False
        
    def load(self):
        # Same pattern as the QG model
        if self.model is None and not self.load_attempted:
            self.load_attempted = True
            print(f"\n Loading Sentence-BERT model: {self.model_name}")
            start_time = time.time()
            
            try:
                self.model = SentenceTransformer(self.model_name)
                self.is_loaded = True
                load_time = time.time() - start_time
                print(f" Sentence-BERT loaded in {load_time:.2f} seconds")
            except Exception as e:
                print(f" Could not load Sentence-BERT: {e}")
                print("  Will use rule-based distractor generation")
    
    def generate_distractors(self, correct_answer: str, context: str, num_distractors: int = 3) -> List[str]:
        # Load on first use rather than at startup to avoid slowing down boot
        if not self.load_attempted:
            self.load()
        
        # Try semantic similarity if model loaded
        if self.is_loaded:
            distractors = self._generate_semantic_distractors(correct_answer, context, num_distractors)
            if len(distractors) >= num_distractors:
                return distractors[:num_distractors]
        
        # Fallback to rule-based
        return self._generate_rule_based_distractors(correct_answer, num_distractors)
    
    def _generate_semantic_distractors(self, correct_answer: str, context: str, num_distractors: int) -> List[str]:
        """Generates distractors using semantic similarity"""
        try:
            # Extract candidate phrases
            candidates = self._extract_candidates(context, correct_answer)
            
            if len(candidates) < num_distractors + 1:
                return []
            
            # Encode candidates and correct answer together in one batch
            all_texts = candidates + [correct_answer]
            embeddings = self.model.encode(all_texts, convert_to_tensor=True)
            
            correct_emb = embeddings[-1]
            candidate_embs = embeddings[:-1]
            
            # Calculate similarities
            similarities = util.cos_sim(correct_emb, candidate_embs)[0]
            similarities = similarities.cpu().numpy()
            
            # Keep only candidates in the "plausible but wrong" similarity range
            candidates_with_scores = []
            for idx, sim in enumerate(similarities):
                if 0.2 < sim < 0.6:
                    candidates_with_scores.append((candidates[idx], sim))
            
            # Sort by similarity (highest first within range)
            candidates_with_scores.sort(key=lambda x: x[1], reverse=True)
            
            distractors = []
            used = set([correct_answer.lower()])
            
            for cand, _ in candidates_with_scores:
                if cand.lower() not in used and len(cand) > 3:
                    distractors.append(cand)
                    used.add(cand.lower())
                    if len(distractors) >= num_distractors:
                        break
            
            return distractors
            
        except Exception as e:
            print(f"Error in semantic distractor generation: {e}")
            return []
    
    def _extract_candidates(self, text: str, correct_answer: str) -> List[str]:
        """
        Pulls 3-word phrases from the context text as distractor candidates.
        Short and long sentences are filtered out 
        """
        # Split into sentences
        sentences = re.split(r'[.!?]+', text)
        
        candidates = []
        answer_lower = correct_answer.lower()
        
        for sent in sentences:
            sent = sent.strip()
            if len(sent) < 10 or len(sent) > 100:
                continue
            
            # Extract noun phrases 
            words = sent.split()
            for i in range(len(words) - 2):
                phrase = ' '.join(words[i:i+3])
                if (len(phrase) > 5 and 
                    phrase.lower() != answer_lower and
                    answer_lower not in phrase.lower() and
                    phrase[0].isalpha()):
                    candidates.append(phrase)
        
        # Remove duplicates
        seen = set()
        unique = []
        for c in candidates:
            if c.lower() not in seen:
                seen.add(c.lower())
                unique.append(c)
        
        return unique[:20]
    
    def _generate_rule_based_distractors(self, correct_answer: str, num_distractors: int) -> List[str]:
        """Generate rule-based distractors"""
        # Common CS concepts pool
        cs_pool = [
            "binary search algorithm",
            "hash table implementation",
            "linked list structure",
            "recursive function call",
            "dynamic programming",
            "object-oriented programming",
            "functional programming",
            "memory management",
            "garbage collection",
            "thread synchronization",
            "data abstraction",
            "modular design",
            "algorithm complexity",
            "space-time tradeoff",
            "compiler optimization",
            "runtime interpretation",
            "static typing",
            "dynamic typing",
            "exception handling",
            "input validation"
        ]
        
        # Don't include anything that matches the correct answer
        answer_lower = correct_answer.lower()
        suitable = [c for c in cs_pool if c.lower() != answer_lower]
        
        # Return requested number
        return suitable[:num_distractors]
    
    def get_model_info(self):
        return {
            "name": self.model_name,
            "loaded": self.is_loaded,
            "using_fallback": not self.is_loaded
        }

# Global instance
distractor_gen = DistractorGenerator()