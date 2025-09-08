# GeoChat Portfolio Project - Technical Design Document
*Natural Language Geocoding System with PostgreSQL*

---

## **1. System Overview**

### **Project Goals**
Build a production-ready natural language geocoding system that demonstrates:
- Clean monolithic architecture with clear separation of concerns
- PostgreSQL database design with spatial capabilities
- ML engineering with semantic search
- RESTful API design
- German/English multilingual processing

### **Core Functionality**
- **Input**: Natural language queries ("coffee shop near train station")
- **Processing**: Semantic search using embeddings + geographic filtering
- **Output**: Ranked POI results with confidence scores and distances

### **Non-Goals (Avoiding Over-Engineering)**
- Microservices architecture
- Real-time streaming
- Complex ML training pipelines
- Multi-tenant architecture

---

## **2. Technology Stack**

### **Backend**
- **Framework**: FastAPI (async support, auto-documentation)
- **Database**: PostgreSQL 15+ with PostGIS extension
- **ORM**: SQLAlchemy 2.0 (async support)
- **ML**: sentence-transformers, spaCy
- **Spatial**: PostGIS, geopy

### **Infrastructure**
- **Containerization**: Docker + Docker Compose
- **Migration**: Alembic
- **Testing**: pytest + pytest-asyncio
- **Documentation**: FastAPI auto-docs + custom docs

### **Development**
- **Language**: Python 3.11+
- **Package Management**: pip + requirements.txt
- **Code Quality**: black, isort, flake8
- **Version Control**: Git

---

## **3. Database Design**

### **Schema Overview**
```sql
-- Core POI table
CREATE TABLE pois (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    external_id VARCHAR(50) UNIQUE NOT NULL,  -- Original POI_ID from CSV
    name VARCHAR(255) NOT NULL,
    poi_type VARCHAR(100) NOT NULL,
    location GEOMETRY(POINT, 4326) NOT NULL,  -- PostGIS spatial column
    street_name VARCHAR(255),
    house_number VARCHAR(20),
    postal_code VARCHAR(20),
    search_text TEXT NOT NULL,  -- Combined searchable text
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- Spatial index for geographic queries
CREATE INDEX idx_pois_location ON pois USING GIST (location);
CREATE INDEX idx_pois_poi_type ON pois (poi_type);
CREATE INDEX idx_pois_search_text ON pois USING GIN (to_tsvector('german', search_text));

-- Embedding storage (separate table for flexibility)
CREATE TABLE poi_embeddings (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    poi_id UUID REFERENCES pois(id) ON DELETE CASCADE,
    embedding_vector REAL[] NOT NULL,  -- Store as array
    model_name VARCHAR(100) NOT NULL,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE UNIQUE INDEX idx_poi_embeddings_unique ON poi_embeddings (poi_id, model_name);
```

### **Data Migration Strategy**
```python
# CSV to PostgreSQL migration
class CSVToDatabaseMigrator:
    def migrate_pois(self, csv_files: List[str]) -> None:
        # 1. Load and merge CSV data
        # 2. Transform to database format
        # 3. Bulk insert with conflict resolution
        # 4. Generate and store embeddings
```

---

## **4. System Architecture**

### **Layered Architecture**
```
┌─────────────────────────────────────────────────────────┐
│                    API Layer                            │
│  FastAPI endpoints, request/response models             │
├─────────────────────────────────────────────────────────┤
│                 Business Layer                          │
│  Search orchestration, ranking algorithms               │
├─────────────────────────────────────────────────────────┤
│                 Service Layer                           │
│  Query processing, semantic search, geographic ops      │
├─────────────────────────────────────────────────────────┤
│                  Data Layer                             │
│  Repository pattern, database abstractions              │
├─────────────────────────────────────────────────────────┤
│                Infrastructure                           │
│  PostgreSQL + PostGIS, connection pooling               │
└─────────────────────────────────────────────────────────┘
```

### **Key Components**

#### **Repository Layer**
```python
class POIRepository:
    async def get_pois_in_radius(self, center: Point, radius_km: float) -> List[POI]
    async def search_by_text(self, query: str) -> List[POI]
    async def get_by_type(self, poi_type: str) -> List[POI]

class EmbeddingRepository:
    async def get_embeddings(self, model_name: str) -> np.ndarray
    async def store_embeddings(self, embeddings: Dict[UUID, np.ndarray]) -> None
```

#### **Service Layer**
```python
class QueryProcessingService:
    def process_query(self, text: str) -> ProcessedQuery
    def extract_entities(self, text: str) -> Dict
    def classify_intent(self, query: ProcessedQuery) -> Intent

class SemanticSearchService:
    async def search(self, query: ProcessedQuery) -> List[SearchResult]
    async def calculate_similarities(self, query_embedding: np.ndarray) -> List[float]

class GeographicService:
    def calculate_distances(self, results: List[SearchResult], reference: Point) -> List[SearchResult]
    def filter_by_radius(self, results: List[SearchResult], radius: float) -> List[SearchResult]
```

---

## **5. API Design**

### **Core Endpoints**

#### **Search Endpoint**
```python
POST /api/v1/search
{
    "query": "coffee shop near train station",
    "max_results": 10,
    "radius_km": 5.0,
    "reference_point": [49.0075, 8.4044]  # Optional
}

Response:
{
    "query_info": {
        "original": "coffee shop near train station",
        "processed_entities": ["coffee", "shop", "train", "station"],
        "detected_language": "en",
        "processing_time_ms": 145
    },
    "results": [
        {
            "id": "uuid",
            "name": "Café Central",
            "type": "Kaffeehaus",
            "address": "Kaiserstraße 100, 76133 Karlsruhe",
            "coordinates": {"lat": 49.0075, "lon": 8.4044},
            "relevance": {
                "similarity_score": 0.87,
                "confidence_percentage": 87,
                "distance_meters": 150
            }
        }
    ],
    "metadata": {
        "total_results": 5,
        "search_radius_km": 5.0,
        "reference_point": [49.0075, 8.4044]
    }
}
```

#### **Supporting Endpoints**
```python
GET /api/v1/health          # Health check
GET /api/v1/poi-types       # Available POI categories
GET /api/v1/stats           # System statistics
POST /api/v1/admin/reindex  # Regenerate embeddings (admin only)
```

---

## **6. Development Workflow**

### **Project Structure**
```
geochat/
├── src/
│   ├── api/           # FastAPI routes and models
│   ├── business/      # Business logic orchestration
│   ├── services/      # Core services
│   ├── data/          # Repository layer
│   ├── models/        # SQLAlchemy models
│   ├── core/          # Configuration, database setup
│   └── main.py        # Application entry point
├── migrations/        # Alembic database migrations
├── tests/            # Test suite
├── scripts/          # Data migration, admin scripts
├── docs/             # Documentation
├── docker/           # Container definitions
└── requirements.txt
```

### **Database Setup Process**
```bash
# 1. Start PostgreSQL with PostGIS
docker-compose up -d postgres

# 2. Run migrations
alembic upgrade head

# 3. Import CSV data
python scripts/import_karlsruhe_data.py

# 4. Generate embeddings
python scripts/generate_embeddings.py

# 5. Start application
python src/main.py
```

---

## **7. Implementation Plan**

### **Phase 1: Database Foundation (Week 1)**
- PostgreSQL + PostGIS setup
- SQLAlchemy models and migrations
- CSV import script
- Basic repository implementations

### **Phase 2: Core Services (Week 2)**
- Query processing service
- Semantic search with embeddings
- Geographic calculations
- Business orchestration layer

### **Phase 3: API Layer (Week 3)**
- FastAPI endpoints
- Request/response validation
- Error handling and logging
- API documentation

### **Phase 4: Testing & Polish (Week 4)**
- Comprehensive test suite
- Performance optimization
- Docker containerization
- Documentation and README

---

## **8. Testing Strategy**

### **Test Categories**
```python
# Unit Tests
test_query_processing()
test_semantic_search()
test_geographic_calculations()

# Integration Tests  
test_database_operations()
test_api_endpoints()
test_csv_import()

# End-to-End Tests
test_complete_search_workflow()
test_multilingual_queries()
```

### **Test Database**
- Separate test database with sample data
- Isolated test transactions
- Automated test data generation

---

## **9. Performance Considerations**

### **Database Optimization**
- Spatial indexing with PostGIS
- Connection pooling (SQLAlchemy async pool)
- Query optimization for geographic operations
- Embedding storage optimization

### **Caching Strategy**
- In-memory caching for frequent queries
- Redis for distributed caching (future enhancement)
- Embedding cache for repeat calculations

### **Expected Performance**
- Search queries: <500ms (95th percentile)
- Concurrent users: 100+ 
- Database: 10,000+ POIs

---

## **10. Security & Production Readiness**

### **Security Measures**
```python
# Input validation with Pydantic
class SearchRequest(BaseModel):
    query: str = Field(..., min_length=2, max_length=500)
    max_results: int = Field(default=10, ge=1, le=50)

# Rate limiting
@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    # Implement rate limiting logic
```

### **Production Features**
- Structured logging with correlation IDs
- Health checks and metrics
- Environment-based configuration
- Database migration strategy
- Error monitoring and alerting

---

## **11. Deployment Architecture**

### **Container Setup**
```yaml
# docker-compose.yml
services:
  app:
    build: .
    ports: ["8000:8000"]
    depends_on: [postgres]
    environment:
      DATABASE_URL: postgresql+asyncpg://user:pass@postgres:5432/geochat
  
  postgres:
    image: postgis/postgis:15-3.3
    environment:
      POSTGRES_DB: geochat
      POSTGRES_USER: geochat
      POSTGRES_PASSWORD: password
    volumes:
      - postgres_data:/var/lib/postgresql/data
```

### **Environment Configuration**
```python
class Settings(BaseSettings):
    database_url: str
    environment: str = "development"
    log_level: str = "INFO"
    embedding_model: str = "all-MiniLM-L6-v2"
    
    class Config:
        env_file = ".env"
```

---

## **12. Portfolio Highlights**

This project demonstrates:

**Backend Engineering**
- Clean architecture with separation of concerns
- Async Python with FastAPI and SQLAlchemy
- PostgreSQL with spatial extensions
- RESTful API design

**Data Engineering** 
- ETL pipeline for CSV to database migration
- Embedding generation and storage
- Spatial data processing

**ML Engineering**
- Production ML pipeline with semantic search
- Multi-language NLP processing
- Performance optimization for ML inference

**System Design**
- Repository pattern for data abstraction
- Dependency injection and configuration management
- Testing strategy and error handling
- Containerization and deployment

The focused, non-over-engineered approach shows practical engineering judgment while demonstrating sophisticated technical capabilities.