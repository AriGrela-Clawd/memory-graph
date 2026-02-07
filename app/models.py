"""
Memory Graph - Database Models
SQLAlchemy models for knowledge graph storage
"""
from sqlalchemy import create_engine, Column, Integer, String, Text, DateTime, Float, ForeignKey, Table
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import relationship, sessionmaker
from datetime import datetime
import json

Base = declarative_base()

# Association table for node relationships
edge_table = Table(
    'edges',
    Base.metadata,
    Column('source_id', Integer, ForeignKey('nodes.id'), primary_key=True),
    Column('target_id', Integer, ForeignKey('nodes.id'), primary_key=True),
    Column('weight', Float, default=1.0),
    Column('relationship_type', String(50), default='related'),
    Column('created_at', DateTime, default=datetime.utcnow),
    Column('is_suggested', Integer, default=0)  # 0=manual, 1=auto-suggested
)

class Node(Base):
    """A concept/idea in the knowledge graph"""
    __tablename__ = 'nodes'
    
    id = Column(Integer, primary_key=True)
    label = Column(String(200), nullable=False)
    node_type = Column(String(50), default='concept')  # concept, person, topic, tag
    description = Column(Text)
    source_text = Column(Text)  # Original text that created this node
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Embedding for similarity calculations (stored as JSON)
    embedding = Column(Text)
    
    # Relationships
    outgoing_edges = relationship(
        'Node',
        secondary=edge_table,
        primaryjoin=id == edge_table.c.source_id,
        secondaryjoin=id == edge_table.c.target_id,
        backref='incoming_edges'
    )
    
    def to_dict(self):
        return {
            'id': self.id,
            'label': self.label,
            'type': self.node_type,
            'description': self.description,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def __repr__(self):
        return f"<Node({self.id}: {self.label})>"


class Conversation(Base):
    """Original conversation/text that generated nodes"""
    __tablename__ = 'conversations'
    
    id = Column(Integer, primary_key=True)
    title = Column(String(200))
    content = Column(Text, nullable=False)
    source = Column(String(100))  # 'manual', 'import', etc.
    created_at = Column(DateTime, default=datetime.utcnow)
    
    # JSON list of node IDs extracted from this conversation
    extracted_nodes = Column(Text, default='[]')
    
    def to_dict(self):
        return {
            'id': self.id,
            'title': self.title,
            'content': self.content[:200] + '...' if len(self.content) > 200 else self.content,
            'source': self.source,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'node_count': len(json.loads(self.extracted_nodes)) if self.extracted_nodes else 0
        }


class Edge(Base):
    """Explicit edge model for querying"""
    __tablename__ = 'edges_view'
    
    source_id = Column(Integer, ForeignKey('nodes.id'), primary_key=True)
    target_id = Column(Integer, ForeignKey('nodes.id'), primary_key=True)
    weight = Column(Float, default=1.0)
    relationship_type = Column(String(50), default='related')
    created_at = Column(DateTime, default=datetime.utcnow)
    is_suggested = Column(Integer, default=0)


def get_engine(db_path='memory_graph.db'):
    """Create database engine"""
    return create_engine(f'sqlite:///{db_path}', echo=False)


def init_db(engine):
    """Initialize database tables"""
    Base.metadata.create_all(engine)


def get_session(engine):
    """Create a database session"""
    Session = sessionmaker(bind=engine)
    return Session()
