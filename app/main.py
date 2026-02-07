"""
Memory Graph - FastAPI Application
Main API endpoints and web interface
"""
import os
from fastapi import FastAPI, HTTPException, Request, Depends
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List, Optional
from sqlalchemy.orm import Session

from .models import get_engine, init_db, get_session, Node, Conversation
from .graph_engine import GraphEngine
from .concept_extractor import ConceptExtractor

# Initialize FastAPI app
app = FastAPI(
    title="Memory Graph",
    description="Sistema de grafos de conocimiento",
    version="1.0.0"
)

# Get database path
DB_PATH = os.environ.get('MEMORY_GRAPH_DB', 'memory_graph.db')
engine = get_engine(DB_PATH)
init_db(engine)

# Mount static files
static_path = os.path.join(os.path.dirname(__file__), '..', 'static')
app.mount("/static", StaticFiles(directory=static_path), name="static")

# Templates
templates_path = os.path.join(os.path.dirname(__file__), '..', 'templates')
templates = Jinja2Templates(directory=templates_path)

# Dependency to get DB session
def get_db():
    session = get_session(engine)
    try:
        yield session
    finally:
        session.close()


# ============== Pydantic Models ==============

class ConversationInput(BaseModel):
    title: Optional[str] = None
    content: str
    source: str = 'manual'


class ConnectionInput(BaseModel):
    target_id: int
    weight: float = 1.0
    relationship_type: str = 'related'


class SuggestionResponse(BaseModel):
    source: int
    target: int
    source_label: str
    target_label: str
    reason: str
    score: float
    type: str


# ============== Web Routes ==============

@app.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Main web interface"""
    return templates.TemplateResponse("index.html", {"request": request})


# ============== API Routes ==============

@app.post("/api/conversations")
async def add_conversation(data: ConversationInput, db: Session = Depends(get_db)):
    """Add a new conversation and extract concepts"""
    engine = GraphEngine(db)
    result = engine.add_conversation(
        title=data.title,
        content=data.content,
        source=data.source
    )
    return result


@app.get("/api/conversations")
async def list_conversations(db: Session = Depends(get_db)):
    """List all conversations"""
    conversations = db.query(Conversation).order_by(Conversation.created_at.desc()).all()
    return {'conversations': [c.to_dict() for c in conversations]}


@app.get("/api/nodes")
async def list_nodes(type_filter: Optional[str] = None, db: Session = Depends(get_db)):
    """List all nodes, optionally filtered by type"""
    query = db.query(Node)
    if type_filter:
        query = query.filter(Node.node_type == type_filter)
    nodes = query.all()
    return {'nodes': [n.to_dict() for n in nodes]}


@app.get("/api/nodes/search")
async def search_nodes(q: str, db: Session = Depends(get_db)):
    """Search nodes by query"""
    engine = GraphEngine(db)
    results = engine.search_nodes(q)
    return {'results': results}


@app.get("/api/nodes/{node_id}")
async def get_node(node_id: int, db: Session = Depends(get_db)):
    """Get detailed information about a node"""
    engine = GraphEngine(db)
    details = engine.get_node_details(node_id)
    if not details:
        raise HTTPException(status_code=404, detail="Node not found")
    return details


@app.delete("/api/nodes/{node_id}")
async def delete_node(node_id: int, db: Session = Depends(get_db)):
    """Delete a node"""
    engine = GraphEngine(db)
    success = engine.delete_node(node_id)
    if not success:
        raise HTTPException(status_code=404, detail="Node not found")
    return {'success': True}


@app.get("/api/edges")
async def list_edges(db: Session = Depends(get_db)):
    """List all edges"""
    engine = GraphEngine(db)
    graph_data = engine.get_graph()
    return {'edges': graph_data['edges']}


@app.get("/api/graph")
async def get_graph(db: Session = Depends(get_db)):
    """Get complete graph data for visualization"""
    engine = GraphEngine(db)
    return engine.get_graph()


@app.get("/api/suggestions", response_model=List[SuggestionResponse])
async def get_suggestions(db: Session = Depends(get_db)):
    """Get connection suggestions"""
    engine = GraphEngine(db)
    suggestions = engine.find_suggestions(max_suggestions=15)
    return suggestions


@app.post("/api/suggestions/apply")
async def apply_suggestion(source_id: int, target_id: int, db: Session = Depends(get_db)):
    """Apply a suggested connection"""
    engine = GraphEngine(db)
    success = engine.apply_suggestion(source_id, target_id)
    if not success:
        raise HTTPException(status_code=400, detail="Failed to apply suggestion")
    return {'success': True, 'message': 'Connection created'}


@app.post("/api/nodes/{source_id}/connect")
async def create_connection(source_id: int, data: ConnectionInput, db: Session = Depends(get_db)):
    """Manually create a connection between nodes"""
    engine = GraphEngine(db)
    
    # Check if nodes exist
    source = db.query(Node).get(source_id)
    target = db.query(Node).get(data.target_id)
    
    if not source or not target:
        raise HTTPException(status_code=404, detail="Node not found")
    
    edge = engine._create_edge(
        source_id=source_id,
        target_id=data.target_id,
        weight=data.weight,
        rel_type=data.relationship_type,
        is_suggested=False
    )
    
    db.commit()
    
    return {
        'success': True,
        'edge': {
            'source': source_id,
            'target': data.target_id,
            'weight': data.weight,
            'type': data.relationship_type
        }
    }


@app.get("/api/stats")
async def get_stats(db: Session = Depends(get_db)):
    """Get graph statistics"""
    engine = GraphEngine(db)
    
    graph_data = engine.get_graph()
    centrality = engine.get_centrality()
    clusters = engine.get_clusters()
    
    return {
        'nodes': graph_data['stats']['node_count'],
        'edges': graph_data['stats']['edge_count'],
        'top_nodes': centrality[:5] if centrality else [],
        'clusters': len(clusters),
        'cluster_details': clusters[:3] if clusters else []
    }


@app.get("/api/centrality")
async def get_centrality(db: Session = Depends(get_db)):
    """Get centrality metrics for all nodes"""
    engine = GraphEngine(db)
    return {'centrality': engine.get_centrality()}


@app.get("/api/clusters")
async def get_clusters(db: Session = Depends(get_db)):
    """Get detected clusters/communities"""
    engine = GraphEngine(db)
    return {'clusters': engine.get_clusters()}


# Health check
@app.get("/health")
async def health():
    return {'status': 'ok', 'service': 'memory-graph'}
