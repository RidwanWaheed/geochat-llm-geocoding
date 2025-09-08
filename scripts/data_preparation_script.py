#!/usr/bin/env python3
"""
Data preparation script for GeoChat
Loads and processes Karlsruhe POI data
"""

import pandas as pd
import numpy as np
from pathlib import Path
import sys
import os

# Add src to path
sys.path.append(str(Path(__file__).parent.parent / "src"))

def check_data_files():
    """Check if raw data files exist"""
    data_dir = Path("data/raw")
    required_files = [
        "2019_KAR_POI_NAME.csv",
        "2019_KAR_POI_TABLE.csv", 
        "2019_KAR_POI_ADDRESS.csv"
    ]
    
    missing_files = []
    for file in required_files:
        if not (data_dir / file).exists():
            missing_files.append(file)
    
    if missing_files:
        print("Missing required data files:")
        for file in missing_files:
            print(f"   - data/raw/{file}")
        print("\nPlease copy your Karlsruhe CSV files to data/raw/")
        return False
    
    print("All required data files found")
    return True

def load_and_merge_data():
    """Load and merge POI data from CSV files"""
    print("Loading POI data...")
    
    try:
        # Load individual CSV files
        poi_names = pd.read_csv('data/raw/2019_KAR_POI_NAME.csv')
        poi_types = pd.read_csv('data/raw/2019_KAR_POI_TABLE.csv')
        poi_addresses = pd.read_csv('data/raw/2019_KAR_POI_ADDRESS.csv')
        
        print(f"   - POI Names: {len(poi_names)} records")
        print(f"   - POI Types: {len(poi_types)} records")
        print(f"   - POI Addresses: {len(poi_addresses)} records")
        
        # Merge data on POI_ID
        print("Merging datasets...")
        merged = poi_names.merge(poi_types, on='POI_ID', how='left', suffixes=('_name', '_type'))
        merged = merged.merge(poi_addresses, on='POI_ID', how='left')
        
        # Clean coordinates
        initial_count = len(merged)
        merged = merged.dropna(subset=['LAT', 'LON'])
        final_count = len(merged)
        
        if initial_count != final_count:
            print(f"Removed {initial_count - final_count} records with missing coordinates")
        
        # Create search text for embeddings
        merged['search_text'] = (
            merged['NAME'].fillna('') + ' ' + 
            merged['POI_TYPE'].fillna('') + ' ' +
            merged['STREET_NAME'].fillna('')
        ).str.strip()
        
        # Clean up column names (use LAT/LON from poi_names if conflicts)
        if 'LAT_name' in merged.columns:
            merged['LAT'] = merged['LAT_name']
            merged['LON'] = merged['LON_name']
            merged = merged.drop(columns=['LAT_name', 'LON_name', 'LAT_type', 'LON_type'], errors='ignore')
        
        print(f"Merged dataset: {len(merged)} POIs")
        
        # Show POI type distribution
        poi_types_count = merged['POI_TYPE'].value_counts().head()
        print("Top POI types:")
        for poi_type, count in poi_types_count.items():
            print(f"   - {poi_type}: {count}")
        
        return merged
        
    except Exception as e:
        print(f"Error loading data: {e}")
        return None

def save_processed_data(merged_data):
    """Save processed data to CSV"""
    output_path = Path("data/processed/poi_master.csv")
    output_path.parent.mkdir(parents=True, exist_ok=True)
    
    merged_data.to_csv(output_path, index=False)
    print(f"Saved processed data to {output_path}")
    
    # Show sample data
    print("\nSample data:")
    sample_cols = ['POI_ID', 'NAME', 'POI_TYPE', 'LAT', 'LON', 'STREET_NAME']
    available_cols = [col for col in sample_cols if col in merged_data.columns]
    print(merged_data[available_cols].head())
    
    return output_path

def create_embeddings():
    """Create embeddings for the POI data"""
    try:
        from sentence_transformers import SentenceTransformer
        
        print("Creating embeddings...")
        
        # Load processed data
        poi_data = pd.read_csv('data/processed/poi_master.csv')
        
        # Initialize model
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Create embeddings for search text
        search_texts = poi_data['search_text'].fillna('').tolist()
        print(f"Encoding {len(search_texts)} search texts...")
        embeddings = model.encode(search_texts, show_progress_bar=True)
        
        # Save embeddings
        embeddings_path = Path("data/cache/poi_embeddings.npy")
        embeddings_path.parent.mkdir(parents=True, exist_ok=True)
        np.save(embeddings_path, embeddings)
        
        print(f"Created embeddings: {embeddings.shape}")
        print(f"Saved embeddings to {embeddings_path}")
        
        return embeddings_path
        
    except ImportError:
        print("sentence-transformers not installed. Run: pip install sentence-transformers")
        return None
    except Exception as e:
        print(f"Error creating embeddings: {e}")
        return None

def main():
    """Main data preparation workflow"""
    print("GeoChat Data Preparation")
    print("=" * 50)
    
    # Check if raw data files exist
    if not check_data_files():
        return False
    
    # Load and merge data
    merged_data = load_and_merge_data()
    if merged_data is None:
        return False
    
    # Save processed data
    save_processed_data(merged_data)
    
    # Create embeddings
    embeddings_path = create_embeddings()
    
    if embeddings_path:
        print("\nData preparation complete!")
        print("Next steps:")
        print("1. Run: python scripts/test_data_loading.py")
        print("2. Run: python src/main.py")
        print("3. Visit: http://localhost:8000/docs")
    else:
        print("\nData preparation completed (without embeddings)")
        print("Fix sentence-transformers installation and re-run")
    
    return True

if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)