from dataclasses import dataclass
from typing import Optional
import numpy as np

@dataclass
class POIEntity:
    """Core POI data entity"""
    poi_id: str
    name: str
    poi_type: str
    latitude: float
    longitude: float
    street_name: Optional[str] = None
    house_number: Optional[str] = None
    postal_code: Optional[str] = None
    
    @property
    def search_text(self) -> str:
        """Generate search text for embeddings"""
        parts = [self.name, self.poi_type]
        if self.street_name:
            parts.append(self.street_name)
        return " ".join(filter(None, parts))
    
    @property
    def full_address(self) -> str:
        """Generate full address string"""
        parts = []
        if self.street_name:
            parts.append(self.street_name)
        if self.house_number:
            parts.append(self.house_number)
        if self.postal_code:
            parts.append(self.postal_code)
        return ", ".join(filter(None, parts))
    
    @property
    def coordinates(self) -> tuple[float, float]:
        """Get coordinates as (lat, lon) tuple"""
        return (self.latitude, self.longitude)

@dataclass
class ProcessedQuery:
    """Processed query entity"""
    original_text: str
    cleaned_text: str
    extracted_entities: dict
    poi_categories: list
    embedding: Optional[np.ndarray] = None
    
    def __post_init__(self):
        """Validate the processed query"""
        if not self.original_text.strip():
            raise ValueError("Original text cannot be empty")
        if not isinstance(self.extracted_entities, dict):
            raise ValueError("Extracted entities must be a dictionary")
        if not isinstance(self.poi_categories, list):
            raise ValueError("POI categories must be a list")

@dataclass
class SearchResult:
    """Search result entity"""
    poi: POIEntity
    similarity_score: float
    confidence_percentage: int
    distance_meters: int
    ranking_score: float
    
    def __post_init__(self):
        """Validate search result"""
        if not 0 <= self.similarity_score <= 1:
            raise ValueError("Similarity score must be between 0 and 1")
        if not 0 <= self.confidence_percentage <= 100:
            raise ValueError("Confidence percentage must be between 0 and 100")
        if self.distance_meters < 0:
            raise ValueError("Distance cannot be negative")

@dataclass
class EmbeddingCacheEntry:
    """Cache entry for embeddings"""
    poi_id: str
    embedding: np.ndarray
    created_at: str
    
    def __post_init__(self):
        """Validate embedding cache entry"""
        if self.embedding.ndim != 1:
            raise ValueError("Embedding must be 1-dimensional array")
        if len(self.embedding) == 0:
            raise ValueError("Embedding cannot be empty")