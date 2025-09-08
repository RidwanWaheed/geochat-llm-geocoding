#!/usr/bin/env python3
"""
Setup verification script for GeoChat
Tests that all dependencies and components are working
"""

def test_imports():
    """Test that all required libraries can be imported"""
    print("Testing imports...")
    
    try:
        import fastapi
        print(f"  FastAPI: {fastapi.__version__}")
    except ImportError as e:
        print(f"  FastAPI: FAILED - {e}")
        return False
    
    try:
        import pandas as pd
        print(f"  pandas: {pd.__version__}")
    except ImportError as e:
        print(f"  pandas: FAILED - {e}")
        return False
    
    try:
        import numpy as np
        print(f"  numpy: {np.__version__}")
    except ImportError as e:
        print(f"  numpy: FAILED - {e}")
        return False
    
    try:
        from sentence_transformers import SentenceTransformer
        print("  sentence-transformers: OK")
    except ImportError as e:
        print(f"  sentence-transformers: FAILED - {e}")
        return False
    
    try:
        import spacy
        print(f"  spaCy: {spacy.__version__}")
    except ImportError as e:
        print(f"  spaCy: FAILED - {e}")
        return False
    
    try:
        from geopy.distance import geodesic
        print("  geopy: OK")
    except ImportError as e:
        print(f"  geopy: FAILED - {e}")
        return False
    
    try:
        from sklearn.metrics.pairwise import cosine_similarity
        print("  scikit-learn: OK")
    except ImportError as e:
        print(f"  scikit-learn: FAILED - {e}")
        return False
    
    return True

def test_spacy_models():
    """Test that spaCy models are downloaded"""
    print("\nTesting spaCy models...")
    
    import spacy
    
    # Test German model
    try:
        nlp_de = spacy.load('de_core_news_sm')
        print("  German model (de_core_news_sm): OK")
    except OSError:
        print("  German model (de_core_news_sm): MISSING")
        print("    Run: python -m spacy download de_core_news_sm")
        return False
    
    # Test English model
    try:
        nlp_en = spacy.load('en_core_web_sm')
        print("  English model (en_core_web_sm): OK")
    except OSError:
        print("  English model (en_core_web_sm): MISSING")
        print("    Run: python -m spacy download en_core_web_sm")
        return False
    
    return True

def test_sentence_transformers():
    """Test sentence transformers model"""
    print("\nTesting sentence transformers...")
    
    try:
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer('all-MiniLM-L6-v2')
        
        # Test encoding
        test_text = ["This is a test sentence"]
        embeddings = model.encode(test_text)
        
        print(f"  Model loaded: all-MiniLM-L6-v2")
        print(f"  Embedding shape: {embeddings.shape}")
        print("  sentence-transformers: OK")
        return True
        
    except Exception as e:
        print(f"  sentence-transformers: FAILED - {e}")
        return False

def test_fastapi():
    """Test FastAPI application"""
    print("\nTesting FastAPI setup...")
    
    try:
        import sys
        from pathlib import Path
        sys.path.append(str(Path("src")))
        
        from main import app
        print("  FastAPI app creation: OK")
        
        # Test basic app properties
        print(f"  App title: {app.title}")
        print(f"  App version: {app.version}")
        
        return True
        
    except Exception as e:
        print(f"  FastAPI setup: FAILED - {e}")
        return False

def test_project_structure():
    """Test project directory structure"""
    print("\nTesting project structure...")
    
    from pathlib import Path
    
    required_dirs = [
        "src", "src/data", "src/services", "src/business", "src/api",
        "tests", "data/raw", "data/processed", "data/cache",
        "scripts", "logs"
    ]
    
    missing_dirs = []
    for dir_path in required_dirs:
        if not Path(dir_path).exists():
            missing_dirs.append(dir_path)
    
    if missing_dirs:
        print("  Missing directories:")
        for dir_path in missing_dirs:
            print(f"    - {dir_path}")
        return False
    
    print("  All required directories exist: OK")
    return True

def test_config_files():
    """Test configuration files"""
    print("\nTesting configuration files...")
    
    from pathlib import Path
    
    required_files = [
        ".env", ".gitignore", "requirements.txt",
        "src/main.py", "src/core/config.py"
    ]
    
    missing_files = []
    for file_path in required_files:
        if not Path(file_path).exists():
            missing_files.append(file_path)
    
    if missing_files:
        print("  Missing files:")
        for file_path in missing_files:
            print(f"    - {file_path}")
        return False
    
    print("  All required files exist: OK")
    return True

def main():
    """Run all verification tests"""
    print("GeoChat Setup Verification")
    print("=" * 50)
    
    tests = [
        ("Project Structure", test_project_structure),
        ("Configuration Files", test_config_files),
        ("Python Imports", test_imports),
        ("spaCy Models", test_spacy_models),
        ("Sentence Transformers", test_sentence_transformers),
        ("FastAPI Setup", test_fastapi)
    ]
    
    all_passed = True
    for test_name, test_func in tests:
        try:
            result = test_func()
            if not result:
                all_passed = False
        except Exception as e:
            print(f"{test_name}: FAILED - {e}")
            all_passed = False
    
    print("\n" + "=" * 50)
    if all_passed:
        print("Setup verification: PASSED")
        print("\nNext steps:")
        print("1. Copy Karlsruhe CSV files to data/raw/")
        print("2. Run: python scripts/prepare_data.py")
        print("3. Run: python src/main.py")
        print("4. Visit: http://localhost:8000/docs")
    else:
        print("Setup verification: FAILED")
        print("Please fix the issues above before continuing.")
    
    return all_passed

if __name__ == "__main__":
    import sys
    success = main()
    sys.exit(0 if success else 1)