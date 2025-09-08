from abc import ABC, abstractmethod
from typing import List, Optional, Dict, Any
from uuid import UUID
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession

# Import SQLAlchemy models
from database.models.poi import POI, POIEmbedding


class BaseRepository:
    """Base repository class with common database operations"""
    
    def __init__(self, session: AsyncSession):
        self.session = session


class POIRepositoryInterface(ABC):
    """Abstract interface for POI data access"""
    
    @abstractmethod
    async def create(self, poi_data: Dict[str, Any]) -> POI:
        """Create a new POI"""
        pass
    
    @abstractmethod
    async def get_by_id(self, poi_id: UUID) -> Optional[POI]:
        """Get specific POI by ID"""
        pass
    
    @abstractmethod
    async def get_by_external_id(self, external_id: str) -> Optional[POI]:
        """Get POI by external ID (from CSV)"""
        pass
    
    @abstractmethod
    async def get_all(self, limit: Optional[int] = None, offset: int = 0) -> List[POI]:
        """Get all POIs with pagination"""
        pass
    
    @abstractmethod
    async def get_by_type(self, poi_type: str, limit: Optional[int] = None) -> List[POI]:
        """Get POIs by type (exact or partial matching)"""
        pass
    
    @abstractmethod
    async def get_poi_types(self) -> List[str]:
        """Get all unique POI types"""
        pass
    
    @abstractmethod
    async def count(self) -> int:
        """Get total number of POIs"""
        pass
    
    @abstractmethod
    async def search_in_radius(self, lat: float, lon: float, radius_km: float, 
                              limit: Optional[int] = None) -> List[POI]:
        """Get POIs within radius of a center point"""
        pass
    
    @abstractmethod
    async def search_by_text(self, query: str, limit: Optional[int] = None) -> List[POI]:
        """Full-text search POIs by name and search_text"""
        pass
    
    @abstractmethod
    async def update(self, poi_id: UUID, update_data: Dict[str, Any]) -> Optional[POI]:
        """Update POI data"""
        pass
    
    @abstractmethod
    async def delete(self, poi_id: UUID) -> bool:
        """Delete POI by ID"""
        pass
    
    @abstractmethod
    async def bulk_create(self, pois_data: List[Dict[str, Any]]) -> List[POI]:
        """Bulk create POIs for efficient data import"""
        pass


class EmbeddingRepositoryInterface(ABC):
    """Abstract interface for embedding data access"""
    
    @abstractmethod
    async def create(self, poi_id: UUID, embedding_vector: np.ndarray, 
                    model_name: str) -> POIEmbedding:
        """Create a new embedding"""
        pass
    
    @abstractmethod
    async def get_by_poi_id(self, poi_id: UUID, model_name: str) -> Optional[POIEmbedding]:
        """Get embedding for specific POI and model"""
        pass
    
    @abstractmethod
    async def get_embeddings_for_model(self, model_name: str) -> List[POIEmbedding]:
        """Get all embeddings for a specific model"""
        pass
    
    @abstractmethod
    async def get_embedding_vectors(self, model_name: str) -> Dict[UUID, np.ndarray]:
        """Get all embedding vectors as POI_ID -> vector mapping"""
        pass
    
    @abstractmethod
    async def bulk_create(self, embeddings_data: List[Dict[str, Any]]) -> List[POIEmbedding]:
        """Bulk create embeddings"""
        pass
    
    @abstractmethod
    async def update_embedding(self, poi_id: UUID, model_name: str, 
                              embedding_vector: np.ndarray) -> Optional[POIEmbedding]:
        """Update existing embedding"""
        pass
    
    @abstractmethod
    async def delete_for_poi(self, poi_id: UUID) -> int:
        """Delete all embeddings for a POI, returns count deleted"""
        pass
    
    @abstractmethod
    async def delete_for_model(self, model_name: str) -> int:
        """Delete all embeddings for a model, returns count deleted"""
        pass
    
    @abstractmethod
    async def count_by_model(self, model_name: str) -> int:
        """Count embeddings for a specific model"""
        pass