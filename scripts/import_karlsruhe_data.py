#!/usr/bin/env python3
"""
CSV to PostgreSQL import script for Karlsruhe POI data
Merges multiple CSV files and imports them into PostgreSQL database
"""

import asyncio
import pandas as pd
from pathlib import Path
from typing import Dict, List, Optional
import structlog
import sys
from datetime import datetime

# Add src to Python path
sys.path.append(str(Path(__file__).parent.parent / "src"))

from core.database import init_database, get_async_session
from core.config import get_settings
from data.repositories.poi_repository import POIRepository
from geoalchemy2 import func as geo_func

logger = structlog.get_logger(__name__)


class KarlsruheDataImporter:
    """Imports Karlsruhe CSV data into PostgreSQL database"""
    
    def __init__(self, data_dir: Path):
        self.data_dir = data_dir
        self.raw_dir = data_dir / "raw"
        self.processed_dir = data_dir / "processed"
        
        # Ensure processed directory exists
        self.processed_dir.mkdir(exist_ok=True)
        
        # CSV file mappings
        self.csv_files = {
            'poi_table': '2019_KAR_POI_TABLE.csv',
            'poi_name': '2019_KAR_POI_NAME.csv',
            'poi_address': '2019_KAR_POI_ADDRESS.csv',
            'poi_restaurant': '2019_KAR_POI_RESTAURANT.csv',
        }
    
    def load_csv_data(self) -> Dict[str, pd.DataFrame]:
        """Load all CSV files into DataFrames"""
        logger.info("Loading CSV files", raw_dir=str(self.raw_dir))
        
        dataframes = {}
        for key, filename in self.csv_files.items():
            file_path = self.raw_dir / filename
            if file_path.exists():
                try:
                    df = pd.read_csv(file_path)
                    # Remove BOM if present
                    df.columns = df.columns.str.replace('﻿', '')
                    dataframes[key] = df
                    logger.info(f"Loaded {key}", rows=len(df), file=filename)
                except Exception as e:
                    logger.error(f"Failed to load {key}", error=str(e), file=filename)
            else:
                logger.warning(f"File not found: {filename}")
        
        return dataframes
    
    def merge_poi_data(self, dataframes: Dict[str, pd.DataFrame]) -> pd.DataFrame:
        """Merge POI data from multiple tables"""
        logger.info("Merging POI data")
        
        # Start with the main POI table
        if 'poi_table' not in dataframes:
            raise ValueError("POI_TABLE.csv is required")
        
        merged_df = dataframes['poi_table'].copy()
        logger.info(f"Base POI table has {len(merged_df)} records")
        
        # Merge with names
        if 'poi_name' in dataframes:
            name_df = dataframes['poi_name'][['POI_ID', 'NAME']].drop_duplicates('POI_ID')
            merged_df = merged_df.merge(name_df, on='POI_ID', how='left')
            logger.info(f"After merging names: {len(merged_df)} records")
        
        # Merge with addresses
        if 'poi_address' in dataframes:
            address_df = dataframes['poi_address'][
                ['POI_ID', 'STREET_NAME', 'HOUSE_NUMBER', 'POSTAL_CODE']
            ].drop_duplicates('POI_ID')
            merged_df = merged_df.merge(address_df, on='POI_ID', how='left')
            logger.info(f"After merging addresses: {len(merged_df)} records")
        
        return merged_df
    
    def clean_and_validate_data(self, df: pd.DataFrame) -> pd.DataFrame:
        """Clean and validate the merged data"""
        logger.info("Cleaning and validating data", initial_rows=len(df))
        
        # Remove rows with invalid coordinates
        initial_count = len(df)
        df = df.dropna(subset=['LAT', 'LON'])
        df = df[(df['LAT'] != 0) | (df['LON'] != 0)]
        
        if len(df) != initial_count:
            logger.info(f"Removed {initial_count - len(df)} rows with invalid coordinates")
        
        # Validate coordinate ranges (rough bounds for Germany)
        df = df[
            (df['LAT'] >= 47.0) & (df['LAT'] <= 55.0) &
            (df['LON'] >= 5.0) & (df['LON'] <= 15.0)
        ]
        
        # Fill missing values
        df['NAME'] = df['NAME'].fillna('Unnamed POI')
        df['POI_TYPE'] = df['POI_TYPE'].fillna('Unknown')
        df['STREET_NAME'] = df['STREET_NAME'].fillna('')
        df['HOUSE_NUMBER'] = df['HOUSE_NUMBER'].fillna('')
        df['POSTAL_CODE'] = df['POSTAL_CODE'].fillna('')
        
        # Create search text
        df['search_text'] = (
            df['NAME'].astype(str) + ' ' +
            df['POI_TYPE'].astype(str) + ' ' +
            df['STREET_NAME'].astype(str) + ' ' +
            df['HOUSE_NUMBER'].astype(str) + ' ' +
            df['POSTAL_CODE'].astype(str)
        ).str.strip()
        
        # Ensure POI_ID is string
        df['POI_ID'] = df['POI_ID'].astype(str)
        
        logger.info("Data cleaning completed", final_rows=len(df))
        return df
    
    def save_processed_data(self, df: pd.DataFrame) -> Path:
        """Save processed data to CSV"""
        output_path = self.processed_dir / "karlsruhe_pois_processed.csv"
        df.to_csv(output_path, index=False)
        logger.info(f"Saved processed data to {output_path}")
        return output_path
    
    def prepare_database_records(self, df: pd.DataFrame) -> List[Dict]:
        """Convert DataFrame to database records format"""
        logger.info("Preparing database records")
        
        records = []
        for _, row in df.iterrows():
            record = {
                'external_id': str(row['POI_ID']),
                'name': str(row['NAME'])[:255],  # Ensure length limit
                'poi_type': str(row['POI_TYPE'])[:100],
                'location': f"POINT({row['LON']} {row['LAT']})",  # PostGIS WKT format
                'street_name': str(row['STREET_NAME'])[:255] if pd.notna(row['STREET_NAME']) else None,
                'house_number': str(row['HOUSE_NUMBER'])[:20] if pd.notna(row['HOUSE_NUMBER']) else None,
                'postal_code': str(row['POSTAL_CODE'])[:20] if pd.notna(row['POSTAL_CODE']) else None,
                'search_text': str(row['search_text'])
            }
            records.append(record)
        
        logger.info(f"Prepared {len(records)} database records")
        return records
    
    async def import_to_database(self, records: List[Dict]) -> None:
        """Import records to PostgreSQL database"""
        logger.info("Starting database import", record_count=len(records))
        
        async with get_async_session() as session:
            poi_repo = POIRepository(session)
            
            # Check if data already exists
            existing_count = await poi_repo.count()
            if existing_count > 0:
                logger.info(f"Database already contains {existing_count} POIs")
                
                # Ask for confirmation to proceed
                response = input(f"Database contains {existing_count} POIs. Continue? (y/N): ")
                if response.lower() != 'y':
                    logger.info("Import cancelled by user")
                    return
            
            try:
                # Convert WKT strings to PostGIS geometry
                for record in records:
                    if isinstance(record['location'], str):
                        # Convert WKT to PostGIS geometry using raw SQL
                        record['location'] = geo_func.ST_GeogFromText(record['location'])
                
                # Use batch size for large imports
                batch_size = 1000
                total_imported = 0
                
                for i in range(0, len(records), batch_size):
                    batch = records[i:i + batch_size]
                    imported_pois = await poi_repo.bulk_create(batch)
                    total_imported += len(imported_pois)
                    
                    logger.info(f"Imported batch {i // batch_size + 1}", 
                               batch_size=len(batch), 
                               total_imported=total_imported)
                
                # Commit the transaction
                await session.commit()
                
                logger.info("Database import completed successfully", 
                           total_imported=total_imported)
                
            except Exception as e:
                await session.rollback()
                logger.error("Database import failed", error=str(e))
                raise
    
    async def run_import(self) -> None:
        """Run the complete import process"""
        start_time = datetime.now()
        logger.info("Starting Karlsruhe data import")
        
        try:
            # Load CSV data
            dataframes = self.load_csv_data()
            if not dataframes:
                raise ValueError("No CSV files loaded")
            
            # Merge data
            merged_df = self.merge_poi_data(dataframes)
            
            # Clean and validate
            cleaned_df = self.clean_and_validate_data(merged_df)
            
            # Save processed data
            self.save_processed_data(cleaned_df)
            
            # Prepare database records
            records = self.prepare_database_records(cleaned_df)
            
            # Import to database
            await self.import_to_database(records)
            
            duration = datetime.now() - start_time
            logger.info("Import completed successfully", 
                       duration=str(duration),
                       total_records=len(records))
            
        except Exception as e:
            logger.error("Import failed", error=str(e))
            raise


async def main():
    """Main entry point"""
    # Initialize logging
    structlog.configure(
        processors=[
            structlog.stdlib.filter_by_level,
            structlog.stdlib.add_logger_name,
            structlog.stdlib.add_log_level,
            structlog.stdlib.PositionalArgumentsFormatter(),
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer()
        ],
        wrapper_class=structlog.stdlib.BoundLogger,
        logger_factory=structlog.stdlib.LoggerFactory(),
        level="INFO",
    )
    
    # Initialize database
    init_database()
    
    # Get data directory
    settings = get_settings()
    data_dir = Path(settings.data_dir)
    
    # Create importer and run
    importer = KarlsruheDataImporter(data_dir)
    await importer.run_import()


if __name__ == "__main__":
    asyncio.run(main())