from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
import torch
import re
import time
from typing import List, Optional

class QuestionGenerator:
    def __init__(self):
        self.model_name = "mrm8488/t5-base-finetuned-question-generation-ap"
        self.tokenizer = None
        self.model = None
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.is_loaded = False
        self.load_time = None
        # load_attempted stops us from retrying a failed load on every request
        self.load_attempted = False
        
        # Fallback question templates organised by Bloom's Taxonomy level
        # These kick in when the T5 model isn't loaded or produces bad output
        self.educational_templates = {
            'remember': [
                "What is the definition of {answer}?",
                "Define the term {answer}.",
                "What does {answer} mean in computer science?",
                "What is {answer} used for?",
                "Describe {answer} in simple terms."
            ],
            'understand': [
                "Explain how {answer} works.",
                "What is the purpose of {answer}?",
                "Why is {answer} important?",
                "What problem does {answer} solve?",
                "How would you describe {answer} to a beginner?"
            ],
            'apply': [
                "Give an example of using {answer}.",
                "How would you implement {answer}?",
                "What is a real-world application of {answer}?",
                "When should you use {answer}?",
                "Write code that demonstrates {answer}."
            ],
            'analyze': [
                "What are the advantages and disadvantages of {answer}?",
                "How does {answer} compare to similar concepts?",
                "What is the time complexity of {answer}?",
                "What are the trade-offs when using {answer}?",
                "Analyze the performance of {answer}."
            ],
            'evaluate': [
                "When would {answer} be a bad choice?",
                "What are the limitations of {answer}?",
                "Evaluate the efficiency of {answer}.",
                "Justify when to use {answer} over alternatives.",
                "Critique the design of {answer}."
            ],
            'create': [
                "Design a solution using {answer}.",
                "How would you improve {answer}?",
                "Create a new application of {answer}.",
                "Propose an extension to {answer}.",
                "Synthesize {answer} with another concept."
            ]
        }
        
    def load(self):
        # Only try to load once, if it fails then we use templates for this session
        if self.model is None and not self.load_attempted:
            self.load_attempted = True
            print(f"\n Loading question generation model: {self.model_name}")
            print(f"   This may take 1-2 minutes on first run (downloading ~500MB)...")
            start_time = time.time()
            
            try:
                # Try to load with proper tokenizer
                self.tokenizer = AutoTokenizer.from_pretrained(
                    self.model_name,
                    use_fast=True
                )
                self.model = AutoModelForSeq2SeqLM.from_pretrained(self.model_name)
                self.model.to(self.device)
                self.model.eval()
                self.is_loaded = True
                
                self.load_time = time.time() - start_time
                print(f" QG model loaded on {self.device} in {self.load_time:.2f} seconds")
                print(f"   Model ready for educational question generation!")
            except Exception as e:
                print(f" Could not load T5 model: {e}")
                print("   Will use enhanced educational templates instead")
    
    def generate_question(self, context: str, answer: str, max_length: int = 64, 
                          blooms_level: str = "understand") -> str:
        """
        Generate a question given context and answer
        Enhanced with Bloom's taxonomy levels
        """
        # Clean inputs
        context = self._clean_text(context)
        answer = self._clean_text(answer)
        
        # Try T5 model if loaded
        if self.is_loaded and self.model:
            try:
                # Truncate context if too long
                if len(context) > 1000:
                    # Try to find answer in context for better context window
                    answer_pos = context.lower().find(answer.lower())
                    if answer_pos != -1:
                        start = max(0, answer_pos - 350)
                        end = min(len(context), answer_pos + len(answer) + 350)
                        context = context[start:end]
                    else:
                        context = context[:1000]
                
                # Format input for T5 QG model
                input_text = f"answer: {answer} context: {context}"
                
                # Tokenize
                inputs = self.tokenizer(
                    input_text,
                    max_length=512,
                    truncation=True,
                    return_tensors="pt",
                    padding=True
                ).to(self.device)
                
                # Generate question
                with torch.no_grad():
                    outputs = self.model.generate(
                        inputs["input_ids"],
                        max_length=max_length,
                        min_length=8,
                        num_beams=6,  # Increased beams for better quality
                        temperature=0.7,
                        do_sample=True,
                        early_stopping=True,
                        no_repeat_ngram_size=3,
                        num_return_sequences=1
                    )
                
                # Decode
                question = self.tokenizer.decode(outputs[0], skip_special_tokens=True)
                question = self._clean_question(question)
                
                # Only return the model output if it looks like a proper question
                if self._is_good_question(question, answer):
                    return question
                    
            except Exception as e:
                print(f" T5 generation error: {e}")
        
        # Fallback to educational templates
        return self._generate_educational_question(answer, blooms_level)
    
    def _generate_educational_question(self, answer: str, blooms_level: str = "understand") -> str:
        """
        Picks a template from the Bloom's level templates and fills it in.
        Also adjusts the level based on what the answer looks like.
        """
        answer_clean = answer.strip()
        
        # Determine appropriate Bloom's level based on answer characteristics
        if len(answer_clean.split()) > 5:
            blooms_level = "understand"
        elif any(word in answer_clean.lower() for word in ['algorithm', 'complexity', 'performance']):
            blooms_level = "analyze"
        elif any(word in answer_clean.lower() for word in ['design', 'create', 'implement']):
            blooms_level = "apply"
        
        # Get templates for the level
        templates = self.educational_templates.get(blooms_level, self.educational_templates['understand'])
        
        # Pick a template and format
        import random
        template = random.choice(templates)
        
        # Format the question
        question = template.format(answer=answer_clean)
        
        # Ensure proper capitalization and question mark
        if question and question[0].islower():
            question = question[0].upper() + question[1:]
        if not question.endswith('?'):
            question += '?'
        
        return question
    
    def _is_good_question(self, question: str, answer: str) -> bool:
        # Rejects model output that doesn't look like a real question
        if not question:
            return False
        
        # Must end with question mark
        if not question.endswith('?'):
            return False
        
        # If the question is just the answer repeated back, reject it
        if question.lower().strip().rstrip('?') == answer.lower():
            return False
        
        # Should have reasonable length
        if len(question) < 10 or len(question) > 150:
            return False
        
        # Should contain question words or be a question structure
        q_words = ['what', 'when', 'where', 'who', 'why', 'how', 'which', 
                   'is', 'are', 'was', 'were', 'does', 'do', 'did', 
                   'can', 'could', 'would', 'should', 'explain', 'describe',
                   'define', 'identify', 'list', 'compare', 'contrast']
        
        q_lower = question.lower()
        has_q_word = any(q_word + ' ' in q_lower or q_lower.startswith(q_word) 
                        for q_word in q_words)
        
        return has_q_word
    
    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        # Remove extra whitespace
        text = ' '.join(text.split())
        # Remove special characters but keep punctuation
        text = re.sub(r'[^\w\s.,;:!?-]', '', text)
        return text.strip()
    
    def _clean_question(self, question: str) -> str:
        if not question:
            return ""
        
        # Remove extra spaces
        question = ' '.join(question.split())
        
        # Remove any special tokens
        question = re.sub(r'<[^>]+>', '', question)
        
        # Remove duplicate punctuation
        question = re.sub(r'\?+', '?', question)
        
        # Capitalize first letter
        if question and question[0].islower():
            question = question[0].upper() + question[1:]
        
        # Ensure question ends with ?
        if not question.endswith('?'):
            question += '?'
        
        return question
    
    def get_model_info(self):
        
        return {
            "name": self.model_name,
            "type": "T5-base-finetuned-question-generation",
            "device": self.device,
            "loaded": self.is_loaded,
            "load_time": self.load_time,
            "using_fallback": not self.is_loaded,
            "citation": "Pan, L., et al. (2020). Recent Advances in Neural Question Generation.",
            "educational_features": [
                "Bloom's Taxonomy question levels",
                "Context-aware generation",
                "Quality validation"
            ]
        }

# Global instance
qg_model = QuestionGenerator()