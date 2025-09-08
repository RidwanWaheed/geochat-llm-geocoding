from sqlalchemy import Column, String, Text, DateTime, ForeignKey, ARRAY, Float, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from geoalchemy2 import Geography
import uuid

from .base import Base


class POI(Base):
    """Point of Interest model with spatial data"""
    __tablename__ = "pois"

    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Original external ID from CSV
    external_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Basic information
    name = Column(String(255), nullable=False)
    poi_type = Column(String(100), nullable=False, index=True)
    
    # Spatial data (using Geography for real-world coordinates)
    location = Column(Geography('POINT', srid=4326), nullable=False)
    
    # Address components
    street_name = Column(String(255))
    house_number = Column(String(20))
    postal_code = Column(String(20))
    
    # Searchable text field
    search_text = Column(Text, nullable=False)
    
    # Timestamps
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())
    
    # Relationship to embeddings
    embeddings = relationship("POIEmbedding", back_populates="poi", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<POI(id={self.id}, name='{self.name}', type='{self.poi_type}')>"


class POIEmbedding(Base):
    """Storage for POI embeddings from different models"""
    __tablename__ = "poi_embeddings"
    
    # Primary key
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    
    # Foreign key to POI
    poi_id = Column(UUID(as_uuid=True), ForeignKey("pois.id", ondelete="CASCADE"), nullable=False)
    
    # Embedding data
    embedding_vector = Column(ARRAY(Float), nullable=False)
    model_name = Column(String(100), nullable=False)
    
    # Timestamp
    created_at = Column(DateTime(timezone=True), server_default=func.now())
    
    # Relationship to POI
    poi = relationship("POI", back_populates="embeddings")
    
    def __repr__(self):
        return f"<POIEmbedding(id={self.id}, model='{self.model_name}', poi_id={self.poi_id})>"


# Create indexes
Index('idx_pois_location', POI.location, postgresql_using='gist')
Index('idx_pois_search_text', POI.search_text, postgresql_using='gin', 
      postgresql_ops={'search_text': 'gin_trgm_ops'})
Index('idx_poi_embeddings_unique', POIEmbedding.poi_id, POIEmbedding.model_name, unique=True)