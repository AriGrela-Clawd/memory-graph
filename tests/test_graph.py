"""
Memory Graph - Tests
Simple tests for the graph engine
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from app.models import get_engine, init_db, get_session, Node, Conversation
from app.graph_engine import GraphEngine
from app.concept_extractor import ConceptExtractor

def test_concept_extractor():
    """Test concept extraction"""
    print("Testing ConceptExtractor...")
    
    extractor = ConceptExtractor()
    
    text = """
    Estoy trabajando en un proyecto de machine learning con Python y FastAPI.
    Voy a usar Docker para deployar en AWS. También necesito configurar una
    base de datos PostgreSQL para almacenar los datos de entrenamiento.
    """
    
    concepts = extractor.extract(text)
    
    assert len(concepts) > 0, "Should extract at least one concept"
    
    print(f"✓ Extracted {len(concepts)} concepts:")
    for c in concepts[:5]:
        print(f"  - {c['label']} ({c['type']}, confidence: {c['confidence']})")
    
    return True

def test_graph_engine():
    """Test graph operations"""
    print("\nTesting GraphEngine...")
    
    # Use in-memory database for tests
    engine = get_engine(':memory:')
    init_db(engine)
    session = get_session(engine)
    
    graph = GraphEngine(session)
    
    # Add a conversation
    result = graph.add_conversation(
        title="Test Conversation",
        content="Explorando FastAPI y Python para crear APIs. Docker es útil para deployar.",
        source="test"
    )
    
    assert 'conversation' in result
    assert 'nodes' in result
    assert len(result['nodes']) > 0
    
    print(f"✓ Added conversation with {len(result['nodes'])} nodes")
    
    # Get graph
    graph_data = graph.get_graph()
    assert 'nodes' in graph_data
    assert 'edges' in graph_data
    
    print(f"✓ Graph has {graph_data['stats']['node_count']} nodes and {graph_data['stats']['edge_count']} edges")
    
    # Test suggestions
    suggestions = graph.find_suggestions()
    print(f"✓ Found {len(suggestions)} connection suggestions")
    
    session.close()
    return True

def test_api():
    """Test FastAPI endpoints"""
    print("\nTesting API endpoints...")
    
    from fastapi.testclient import TestClient
    from app.main import app
    
    client = TestClient(app)
    
    # Health check
    response = client.get("/health")
    assert response.status_code == 200
    print("✓ Health endpoint working")
    
    # Add conversation
    response = client.post("/api/conversations", json={
        "title": "API Test",
        "content": "Testing Python and FastAPI integration with Docker containers.",
        "source": "test"
    })
    assert response.status_code == 200
    data = response.json()
    assert 'nodes' in data
    print(f"✓ Conversation API working, extracted {len(data['nodes'])} nodes")
    
    # Get graph
    response = client.get("/api/graph")
    assert response.status_code == 200
    print("✓ Graph API working")
    
    # Get suggestions
    response = client.get("/api/suggestions")
    assert response.status_code == 200
    print("✓ Suggestions API working")
    
    return True

if __name__ == '__main__':
    print("="*50)
    print("Memory Graph - Running Tests")
    print("="*50)
    
    try:
        test_concept_extractor()
        test_graph_engine()
        test_api()
        
        print("\n" + "="*50)
        print("✅ All tests passed!")
        print("="*50)
        
    except Exception as e:
        print(f"\n❌ Test failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
