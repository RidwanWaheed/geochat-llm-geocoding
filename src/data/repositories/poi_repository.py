from typing import List, Optional, Dict, Any
from uuid import UUID
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, distinct, text, and_, or_
from sqlalchemy.orm import selectinload
from geoalchemy2 import func as geo_func
import structlog

from .base import BaseRepository, POIRepositoryInterface
from database.models.poi import POI, POIEmbedding

logger = structlog.get_logger(__name__)


class POIRepository(BaseRepository, POIRepositoryInterface):
    """POI repository implementation"""
    
    async def create(self, poi_data: Dict[str, Any]) -> POI:
        """Create a new POI"""
        poi = POI(**poi_data)
        self.session.add(poi)
        await self.session.flush()
        await self.session.refresh(poi)
        return poi
    
    async def get_by_id(self, poi_id: UUID) -> Optional[POI]:
        """Get specific POI by ID"""
        stmt = select(POI).where(POI.id == poi_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_by_external_id(self, external_id: str) -> Optional[POI]:
        """Get POI by external ID (from CSV)"""
        stmt = select(POI).where(POI.external_id == external_id)
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def get_all(self, limit: Optional[int] = None, offset: int = 0) -> List[POI]:
        """Get all POIs with pagination"""
        stmt = select(POI).offset(offset)
        if limit:
            stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_by_type(self, poi_type: str, limit: Optional[int] = None) -> List[POI]:
        """Get POIs by type (exact or partial matching)"""
        stmt = select(POI).where(
            or_(
                POI.poi_type.ilike(f"%{poi_type}%"),
                POI.poi_type == poi_type
            )
        )
        if limit:
            stmt = stmt.limit(limit)
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def get_poi_types(self) -> List[str]:
        """Get all unique POI types"""
        stmt = select(distinct(POI.poi_type)).order_by(POI.poi_type)
        result = await self.session.execute(stmt)
        return [row[0] for row in result]
    
    async def count(self) -> int:
        """Get total number of POIs"""
        stmt = select(func.count(POI.id))
        result = await self.session.execute(stmt)
        return result.scalar()
    
    async def search_in_radius(self, lat: float, lon: float, radius_km: float, 
                              limit: Optional[int] = None) -> List[POI]:
        """Get POIs within radius of a center point using PostGIS"""
        # Convert radius from km to meters for PostGIS
        radius_m = radius_km * 1000
        
        # Create point from lat/lon
        point = f"POINT({lon} {lat})"
        
        # Use PostGIS ST_DWithin for efficient spatial query
        stmt = select(
            POI,
            geo_func.ST_Distance(
                POI.location,
                geo_func.ST_GeogFromText(point)
            ).label('distance_m')
        ).where(
            geo_func.ST_DWithin(
                POI.location,
                geo_func.ST_GeogFromText(point),
                radius_m
            )
        ).order_by(text('distance_m'))
        
        if limit:
            stmt = stmt.limit(limit)
            
        result = await self.session.execute(stmt)
        return [row[0] for row in result]
    
    async def search_by_text(self, query: str, limit: Optional[int] = None) -> List[POI]:
        """Full-text search POIs by name and search_text using PostgreSQL features"""
        # Use PostgreSQL ILIKE for pattern matching and similarity
        search_pattern = f"%{query.lower()}%"
        
        stmt = select(POI).where(
            or_(
                POI.name.ilike(search_pattern),
                POI.search_text.ilike(search_pattern),
                POI.poi_type.ilike(search_pattern)
            )
        )
        
        # Order by similarity to query (approximate using length)
        stmt = stmt.order_by(func.length(POI.name))
        
        if limit:
            stmt = stmt.limit(limit)
            
        result = await self.session.execute(stmt)
        return list(result.scalars().all())
    
    async def search_by_text_advanced(self, query: str, limit: Optional[int] = None) -> List[POI]:
        """Advanced full-text search using PostgreSQL trigram similarity"""
        # Use pg_trgm similarity for better text matching
        stmt = select(
            POI,
            func.similarity(POI.search_text, query).label('similarity_score')
        ).where(
            POI.search_text.op('%%')(query)  # trigram similarity operator
        ).order_by(text('similarity_score DESC'))
        
        if limit:
            stmt = stmt.limit(limit)
            
        result = await self.session.execute(stmt)
        return [row[0] for row in result]
    
    async def update(self, poi_id: UUID, update_data: Dict[str, Any]) -> Optional[POI]:
        """Update POI data"""
        poi = await self.get_by_id(poi_id)
        if not poi:
            return None
            
        for key, value in update_data.items():
            if hasattr(poi, key):
                setattr(poi, key, value)
        
        await self.session.flush()
        await self.session.refresh(poi)
        return poi
    
    async def delete(self, poi_id: UUID) -> bool:
        """Delete POI by ID"""
        poi = await self.get_by_id(poi_id)
        if not poi:
            return False
            
        await self.session.delete(poi)
        return True
    
    async def bulk_create(self, pois_data: List[Dict[str, Any]]) -> List[POI]:
        """Bulk create POIs for efficient data import"""
        pois = [POI(**poi_data) for poi_data in pois_data]
        self.session.add_all(pois)
        await self.session.flush()
        
        # Refresh all POIs to get generated IDs
        for poi in pois:
            await self.session.refresh(poi)
            
        logger.info(f"Bulk created {len(pois)} POIs")
        return pois
    
    async def get_with_embeddings(self, poi_id: UUID) -> Optional[POI]:
        """Get POI with its embeddings loaded"""
        stmt = select(POI).where(POI.id == poi_id).options(selectinload(POI.embeddings))
        result = await self.session.execute(stmt)
        return result.scalar_one_or_none()
    
    async def search_combined(self, lat: Optional[float] = None, lon: Optional[float] = None,
                             radius_km: Optional[float] = None, text_query: Optional[str] = None,
                             poi_type: Optional[str] = None, limit: Optional[int] = None) -> List[POI]:
        """Combined search with geographic, text, and type filters"""
        stmt = select(POI)
        conditions = []
        
        # Geographic filter
        if lat is not None and lon is not None and radius_km is not None:
            radius_m = radius_km * 1000
            point = f"POINT({lon} {lat})"
            conditions.append(
                geo_func.ST_DWithin(
                    POI.location,
                    geo_func.ST_GeogFromText(point),
                    radius_m
                )
            )
        
        # Text search filter
        if text_query:
            search_pattern = f"%{text_query.lower()}%"
            conditions.append(
                or_(
                    POI.name.ilike(search_pattern),
                    POI.search_text.ilike(search_pattern)
                )
            )
        
        # Type filter
        if poi_type:
            conditions.append(POI.poi_type.ilike(f"%{poi_type}%"))
        
        # Apply all conditions
        if conditions:
            stmt = stmt.where(and_(*conditions))
        
        # Order by relevance (distance if geographic, otherwise by name length)
        if lat is not None and lon is not None:
            point = f"POINT({lon} {lat})"
            stmt = stmt.order_by(
                geo_func.ST_Distance(
                    POI.location,
                    geo_func.ST_GeogFromText(point)
                )
            )
        else:
            stmt = stmt.order_by(POI.name)
        
        if limit:
            stmt = stmt.limit(limit)
            
        result = await self.session.execute(stmt)
        return list(result.scalars().all())