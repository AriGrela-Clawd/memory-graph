"""
Memory Graph - Concept Extractor
Extract concepts and entities from text
"""
import re
import json
from typing import List, Dict, Set, Tuple
from collections import Counter

class ConceptExtractor:
    """Extract concepts from text using rule-based NLP"""
    
    # Common Spanish and English stop words
    STOP_WORDS = {
        'el', 'la', 'los', 'las', 'un', 'una', 'unos', 'unas', 'y', 'o', 'pero',
        'de', 'del', 'al', 'a', 'en', 'con', 'por', 'para', 'sobre', 'entre',
        'the', 'a', 'an', 'and', 'or', 'but', 'of', 'to', 'in', 'on', 'at',
        'with', 'by', 'for', 'from', 'as', 'is', 'was', 'are', 'be', 'been',
        'que', 'es', 'son', 'fue', 'está', 'este', 'esta', 'esto', 'eso', 'ese',
        'como', 'más', 'muy', 'todo', 'todos', 'toda', 'todas', 'este', 'esta',
        'mi', 'tu', 'su', 'nos', 'os', 'me', 'te', 'se', 'lo', 'le', 'les'
    }
    
    # Patterns for different entity types
    PATTERNS = {
        'tech': [
            r'\b(?:python|javascript|typescript|react|vue|angular|fastapi|django|flask|node\.?js|docker|kubernetes|aws|gcp|azure|sql|nosql|mongodb|postgresql|mysql|redis|elasticsearch|tensorflow|pytorch|machine learning|deep learning|ai|api|rest|graphql|websocket)\b',
            r'\b(?:frontend|backend|fullstack|devops|database|server|client|framework|library|algorithm|model|training|inference|cloud|serverless)\b'
        ],
        'concept': [
            r'\b(?:sistema|aplicación|proyecto|idea|concepto|teoría|método|proceso|función|módulo|componente|servicio|arquitectura|diseño|patrón)\b',
            r'\b(?:system|application|project|idea|concept|theory|method|process|function|module|component|service|architecture|design|pattern)\b'
        ]
    }
    
    def __init__(self):
        self.min_word_length = 3
        self.max_word_length = 40
        
    def extract(self, text: str) -> List[Dict]:
        """
        Extract concepts from text
        Returns list of dicts with: label, type, confidence, context
        """
        concepts = []
        text_lower = text.lower()
        
        # 1. Extract tech terms
        for pattern in self.PATTERNS['tech']:
            matches = re.finditer(pattern, text_lower, re.IGNORECASE)
            for match in matches:
                concepts.append({
                    'label': match.group().title(),
                    'type': 'tech',
                    'confidence': 0.9,
                    'context': self._get_context(text, match.start(), match.end())
                })
        
        # 2. Extract important noun phrases (simplified)
        noun_phrases = self._extract_noun_phrases(text)
        for phrase in noun_phrases:
            if phrase.lower() not in self.STOP_WORDS and len(phrase) >= self.min_word_length:
                concepts.append({
                    'label': phrase.title(),
                    'type': 'concept',
                    'confidence': 0.7,
                    'context': self._get_context(text, text_lower.find(phrase.lower()), 
                                                  text_lower.find(phrase.lower()) + len(phrase))
                })
        
        # 3. Extract named entities (capitalized words/phrases)
        entities = self._extract_entities(text)
        for entity in entities:
            if entity.lower() not in self.STOP_WORDS:
                concepts.append({
                    'label': entity,
                    'type': 'entity',
                    'confidence': 0.8,
                    'context': self._get_context(text, text.find(entity), text.find(entity) + len(entity))
                })
        
        # Remove duplicates and sort by confidence
        seen = set()
        unique_concepts = []
        for c in sorted(concepts, key=lambda x: x['confidence'], reverse=True):
            key = c['label'].lower()
            if key not in seen:
                seen.add(key)
                unique_concepts.append(c)
        
        return unique_concepts[:15]  # Limit to top 15 concepts
    
    def _extract_noun_phrases(self, text: str) -> List[str]:
        """Extract potential noun phrases"""
        # Simple approach: look for sequences of capitalized or important words
        words = re.findall(r'\b[A-Za-záéíóúñÁÉÍÓÚÑ]+\b', text)
        
        # Filter by frequency and importance
        word_freq = Counter(w.lower() for w in words 
                          if len(w) >= self.min_word_length 
                          and w.lower() not in self.STOP_WORDS)
        
        # Return words that appear multiple times or are longer (likely important)
        important = [w for w, count in word_freq.items() 
                    if count > 1 or len(w) > 6]
        
        return important[:10]
    
    def _extract_entities(self, text: str) -> List[str]:
        """Extract capitalized entities"""
        # Find capitalized word sequences
        pattern = r'\b[A-Z][a-zA-Z]+(?:\s+[A-Z][a-zA-Z]+)*\b'
        matches = re.findall(pattern, text)
        
        # Filter out common false positives
        filtered = [m for m in matches 
                   if m.lower() not in self.STOP_WORDS 
                   and len(m) > 3]
        
        # Count frequency and return unique ones
        freq = Counter(filtered)
        return [item for item, count in freq.most_common(8)]
    
    def _get_context(self, text: str, start: int, end: int, window: int = 50) -> str:
        """Get surrounding context for a match"""
        context_start = max(0, start - window)
        context_end = min(len(text), end + window)
        return text[context_start:context_end].strip()
    
    def calculate_similarity(self, text1: str, text2: str) -> float:
        """Calculate simple similarity between two texts"""
        words1 = set(re.findall(r'\b\w+\b', text1.lower())) - self.STOP_WORDS
        words2 = set(re.findall(r'\b\w+\b', text2.lower())) - self.STOP_WORDS
        
        if not words1 or not words2:
            return 0.0
        
        intersection = words1 & words2
        union = words1 | words2
        
        return len(intersection) / len(union)
    
    def find_related_concepts(self, concept: str, all_concepts: List[str], threshold: float = 0.3) -> List[Tuple[str, float]]:
        """Find concepts related to a given concept"""
        related = []
        for other in all_concepts:
            if other.lower() != concept.lower():
                similarity = self.calculate_similarity(concept, other)
                if similarity >= threshold:
                    related.append((other, similarity))
        
        return sorted(related, key=lambda x: x[1], reverse=True)[:5]
