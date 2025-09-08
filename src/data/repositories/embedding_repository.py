from typing import List, Optional, Dict, Any
from uuid import UUID
import numpy as np
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, delete, func, and_
import structlog

from .base import BaseRepository, EmbeddingRepositoryInterface
from database.models.poi import POI, POIEmbedding

logger = structlog.get_logger(__name__)


class EmbeddingRepository(BaseRepository, EmbeddingRepositoryInterface):
    """PostgreSQL-based embedding repository implementation"""
    
    async def create(self, poi_id: UUID, embedding_vector: np.ndarray, 
                    model_name: str) -> POIEmbedding:
        """Create a new embedding"""
        # Convert numpy array to Python list for PostgreSQL ARRAY storage
        embedding_list = embedding_vector.tolist()
        
        embedding = POIEmbedding(
            poi_id=poi_id,
            embedding_vector=embedding_list,
            model_name=model_name
        )
        
        self.session.add(embedding)
        await self.session.flush()
        await self.session.refresh(embedding)
        return embedding
    
    async def get_by_poi_id(self, poi_id: UUID, model_name: str) -> Optional[POIEmbedding]:
        """Get embedding for specific POI and model"""
        stmt = select(POIEmbedding).where(
            and_(
                POIEmbedding.poi_id == poi_id,
                POIEmbedding.model_name == model_name
            )
        )
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_embeddings_for_model(self, model_name: str) -> List[POIEmbedding]:
        """Get all embeddings for a specific model"""
        stmt = select(POIEmbedding).where(POIEmbedding.model_name == model_name)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_embedding_vectors(self, model_name: str) -> Dict[UUID, np.ndarray]:
        """Get all embedding vectors as POI_ID -> vector mapping"""
        stmt = select(POIEmbedding.poi_id, POIEmbedding.embedding_vector).where(
            POIEmbedding.model_name == model_name
        )
        result = await self.session.execute(stmt)
        
        vectors = {}
        for poi_id, embedding_list in result:
            # Convert Python list back to numpy array
            vectors[poi_id] = np.array(embedding_list, dtype=np.float32)
        
        logger.info(f"Retrieved {len(vectors)} embedding vectors for model {model_name}")
        return vectors
    
    async def get_all_vectors_matrix(self, model_name: str) -> tuple[List[UUID], np.ndarray]:
        """Get all embedding vectors as a matrix for efficient similarity computations"""
        stmt = select(POIEmbedding.poi_id, POIEmbedding.embedding_vector).where(
            POIEmbedding.model_name == model_name
        ).order_by(POIEmbedding.poi_id)
        
        result = await self.session.execute(stmt)
        
        poi_ids = []
        vectors = []
        
        for poi_id, embedding_list in result:
            poi_ids.append(poi_id)
            vectors.append(np.array(embedding_list, dtype=np.float32))
        
        if vectors:
            # Stack into a single matrix for efficient computation
            vectors_matrix = np.vstack(vectors)
        else:
            vectors_matrix = np.array([]).reshape(0, 0)
        
        logger.info(f"Retrieved {len(poi_ids)} vectors as matrix for model {model_name}")
        return poi_ids, vectors_matrix
    
    async def bulk_create(self, embeddings_data: List[Dict[str, Any]]) -> List[POIEmbedding]:
        """Bulk create embeddings"""
        embeddings = []
        
        for embedding_data in embeddings_data:
            # Convert numpy array to list if needed
            if isinstance(embedding_data.get('embedding_vector'), np.ndarray):
                embedding_data['embedding_vector'] = embedding_data['embedding_vector'].tolist()
            
            embedding = POIEmbedding(**embedding_data)
            embeddings.append(embedding)
        
        self.session.add_all(embeddings)
        await self.session.flush()
        
        # Refresh all embeddings to get generated IDs
        for embedding in embeddings:
            await self.session.refresh(embedding)
        
        logger.info(f"Bulk created {len(embeddings)} embeddings")
        return embeddings
    
    async def bulk_upsert_embeddings(self, poi_embeddings: Dict[UUID, np.ndarray], 
                                    model_name: str) -> int:
        """Bulk upsert embeddings for efficient batch operations"""
        created_count = 0
        
        for poi_id, vector in poi_embeddings.items():
            # Check if embedding already exists
            existing = await self.get_by_poi_id(poi_id, model_name)
            
            if existing:
                # Update existing
                existing.embedding_vector = vector.tolist()
                await self.session.flush()
            else:
                # Create new
                await self.create(poi_id, vector, model_name)
                created_count += 1
        
        logger.info(f"Upserted embeddings: {created_count} created, {len(poi_embeddings) - created_count} updated")
        return created_count
    
    async def update_embedding(self, poi_id: UUID, model_name: str, 
                              embedding_vector: np.ndarray) -> Optional[POIEmbedding]:
        """Update existing embedding"""
        embedding = await self.get_by_poi_id(poi_id, model_name)
        if not embedding:
            return None
        
        embedding.embedding_vector = embedding_vector.tolist()
        await self.session.flush()
        await self.session.refresh(embedding)
        return embedding
    
    async def delete_for_poi(self, poi_id: UUID) -> int:
        """Delete all embeddings for a POI, returns count deleted"""
        stmt = delete(POIEmbedding).where(POIEmbedding.poi_id == poi_id)
        result = await self.session.execute(stmt)
        deleted_count = result.rowcount
        
        logger.info(f"Deleted {deleted_count} embeddings for POI {poi_id}")
        return deleted_count
    
    async def delete_for_model(self, model_name: str) -> int:
        """Delete all embeddings for a model, returns count deleted"""
        stmt = delete(POIEmbedding).where(POIEmbedding.model_name == model_name)
        result = await self.session.execute(stmt)
        deleted_count = result.rowcount
        
        logger.info(f"Deleted {deleted_count} embeddings for model {model_name}")
        return deleted_count
    
    async def count_by_model(self, model_name: str) -> int:
        """Count embeddings for a specific model"""
        stmt = select(func.count(POIEmbedding.id)).where(POIEmbedding.model_name == model_name)
        result = await self.session.execute(stmt)
        return result.scalar()
    
    async def get_models(self) -> List[str]:
        """Get all available model names"""
        stmt = select(POIEmbedding.model_name.distinct()).order_by(POIEmbedding.model_name)
        result = await self.session.execute(stmt)
        return [row[0] for row in result]
    
    async def get_embedding_stats(self) -> Dict[str, Any]:
        """Get statistics about embeddings"""
        # Count by model
        stmt = select(
            POIEmbedding.model_name,
            func.count(POIEmbedding.id).label('count'),
            func.avg(func.array_length(POIEmbedding.embedding_vector, 1)).label('avg_dimension')
        ).group_by(POIEmbedding.model_name)
        
        result = await self.session.execute(stmt)
        
        stats = {
            'models': {},
            'total_embeddings': 0
        }
        
        for model_name, count, avg_dim in result:
            stats['models'][model_name] = {
                'count': count,
                'avg_dimension': int(avg_dim) if avg_dim else 0
            }
            stats['total_embeddings'] += count
        
        return stats