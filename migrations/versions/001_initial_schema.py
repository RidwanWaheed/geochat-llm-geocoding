"""Initial schema with POIs and embeddings

Revision ID: 001
Revises: 
Create Date: 2024-09-06 21:46:00

"""
from alembic import op
import sqlalchemy as sa
import geoalchemy2
from sqlalchemy.dialects.postgresql import UUID, ARRAY


# revision identifiers, used by Alembic.
revision = '001'
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Create POIs table
    op.create_table('pois',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('external_id', sa.String(50), nullable=False),
        sa.Column('name', sa.String(255), nullable=False),
        sa.Column('poi_type', sa.String(100), nullable=False),
        sa.Column('location', geoalchemy2.Geography('POINT', srid=4326, spatial_index=False), nullable=False),
        sa.Column('street_name', sa.String(255)),
        sa.Column('house_number', sa.String(20)),
        sa.Column('postal_code', sa.String(20)),
        sa.Column('search_text', sa.Text, nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.PrimaryKeyConstraint('id', name='pk_pois'),
        sa.UniqueConstraint('external_id', name='uq_pois_external_id')
    )
    
    # Create POI embeddings table
    op.create_table('poi_embeddings',
        sa.Column('id', UUID(as_uuid=True), primary_key=True),
        sa.Column('poi_id', UUID(as_uuid=True), nullable=False),
        sa.Column('embedding_vector', ARRAY(sa.Float), nullable=False),
        sa.Column('model_name', sa.String(100), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.ForeignKeyConstraint(['poi_id'], ['pois.id'], ondelete='CASCADE', name='fk_poi_embeddings_poi_id_pois'),
        sa.PrimaryKeyConstraint('id', name='pk_poi_embeddings')
    )
    
    # Create indexes
    # Spatial index for location
    op.create_index('idx_pois_location', 'pois', ['location'], postgresql_using='gist')
    
    # Regular indexes
    op.create_index('idx_pois_external_id', 'pois', ['external_id'])
    op.create_index('idx_pois_poi_type', 'pois', ['poi_type'])
    
    # Full-text search index for search_text (requires pg_trgm extension)
    op.create_index('idx_pois_search_text', 'pois', ['search_text'], 
                   postgresql_using='gin',
                   postgresql_ops={'search_text': 'gin_trgm_ops'})
    
    # Unique index for embeddings
    op.create_index('idx_poi_embeddings_unique', 'poi_embeddings', ['poi_id', 'model_name'], unique=True)


def downgrade() -> None:
    # Drop indexes first
    op.drop_index('idx_poi_embeddings_unique', table_name='poi_embeddings')
    op.drop_index('idx_pois_search_text', table_name='pois')
    op.drop_index('idx_pois_poi_type', table_name='pois')
    op.drop_index('idx_pois_external_id', table_name='pois')
    op.drop_index('idx_pois_location', table_name='pois')
    
    # Drop tables
    op.drop_table('poi_embeddings')
    op.drop_table('pois')