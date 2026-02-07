"""
Memory Graph - Graph Engine
Core logic for graph operations, analysis and suggestions
"""
import networkx as nx
import numpy as np
from typing import List, Dict, Tuple, Optional, Set
from collections import defaultdict
import json
from sqlalchemy.orm import Session
from .models import Node, Conversation, edge_table, get_session
from .concept_extractor import ConceptExtractor

class GraphEngine:
    """Core engine for knowledge graph operations"""
    
    def __init__(self, session: Session):
        self.session = session
        self.extractor = ConceptExtractor()
        self.graph = None  # NetworkX graph cache
        
    def add_conversation(self, title: str, content: str, source: str = 'manual') -> Dict:
        """
        Add a conversation and extract concepts
        Returns dict with conversation and extracted nodes
        """
        # Create conversation
        conv = Conversation(
            title=title or content[:50] + '...',
            content=content,
            source=source
        )
        self.session.add(conv)
        self.session.flush()  # Get ID
        
        # Extract concepts
        concepts = self.extractor.extract(content)
        
        # Create nodes for each concept
        node_ids = []
        nodes_created = []
        
        for concept in concepts:
            # Check if node already exists
            existing = self.session.query(Node).filter(
                Node.label.ilike(concept['label'])
            ).first()
            
            if existing:
                node_ids.append(existing.id)
                nodes_created.append(existing)
            else:
                node = Node(
                    label=concept['label'],
                    node_type=concept['type'],
                    description=concept['context'],
                    source_text=content
                )
                self.session.add(node)
                self.session.flush()
                node_ids.append(node.id)
                nodes_created.append(node)
        
        # Create edges between concepts from same conversation
        edges_created = []
        for i, node1 in enumerate(nodes_created):
            for node2 in nodes_created[i+1:]:
                edge = self._create_edge(node1.id, node2.id, weight=0.7, 
                                        rel_type='co-occurs', is_suggested=False)
                if edge:
                    edges_created.append(edge)
        
        # Update conversation with extracted nodes
        conv.extracted_nodes = json.dumps(node_ids)
        
        self.session.commit()
        self._invalidate_cache()
        
        return {
            'conversation': conv.to_dict(),
            'nodes': [n.to_dict() for n in nodes_created],
            'edges_created': len(edges_created)
        }
    
    def _create_edge(self, source_id: int, target_id: int, weight: float = 1.0,
                     rel_type: str = 'related', is_suggested: bool = False) -> Optional[Dict]:
        """Create an edge between two nodes"""
        # Check if edge already exists
        existing = self.session.execute(
            edge_table.select().where(
                (edge_table.c.source_id == source_id) & 
                (edge_table.c.target_id == target_id)
            )
        ).fetchone()
        
        if existing:
            return None
        
        # Insert edge
        self.session.execute(
            edge_table.insert().values(
                source_id=source_id,
                target_id=target_id,
                weight=weight,
                relationship_type=rel_type,
                is_suggested=1 if is_suggested else 0
            )
        )
        
        return {'source': source_id, 'target': target_id, 'weight': weight}
    
    def get_graph(self) -> Dict:
        """Get complete graph as nodes and edges"""
        nodes = self.session.query(Node).all()
        
        # Get all edges
        edges_result = self.session.execute(edge_table.select()).fetchall()
        
        return {
            'nodes': [n.to_dict() for n in nodes],
            'edges': [
                {
                    'source': e.source_id,
                    'target': e.target_id,
                    'weight': e.weight,
                    'type': e.relationship_type,
                    'suggested': bool(e.is_suggested)
                }
                for e in edges_result
            ],
            'stats': {
                'node_count': len(nodes),
                'edge_count': len(edges_result)
            }
        }
    
    def get_networkx_graph(self) -> nx.Graph:
        """Get or build NetworkX graph for analysis"""
        if self.graph is not None:
            return self.graph
        
        G = nx.Graph()
        
        # Add nodes
        nodes = self.session.query(Node).all()
        for node in nodes:
            G.add_node(node.id, **node.to_dict())
        
        # Add edges
        edges_result = self.session.execute(edge_table.select()).fetchall()
        for e in edges_result:
            G.add_edge(e.source_id, e.target_id, 
                      weight=e.weight, 
                      type=e.relationship_type,
                      suggested=bool(e.is_suggested))
        
        self.graph = G
        return G
    
    def _invalidate_cache(self):
        """Invalidate graph cache"""
        self.graph = None
    
    def find_suggestions(self, max_suggestions: int = 10) -> List[Dict]:
        """
        Find non-obvious connections using multiple strategies:
        1. Similarity based on shared neighbors
        2. Structural equivalence
        3. Content similarity
        """
        G = self.get_networkx_graph()
        suggestions = []
        
        if len(G.nodes()) < 3:
            return []
        
        # Strategy 1: Common neighbors (nodes that should be connected)
        for node1 in G.nodes():
            for node2 in G.nodes():
                if node1 >= node2:
                    continue
                if not G.has_edge(node1, node2):
                    common = list(nx.common_neighbors(G, node1, node2))
                    if len(common) >= 2:  # At least 2 common neighbors
                        score = len(common) / max(len(list(G.neighbors(node1))), 
                                                   len(list(G.neighbors(node2))))
                        if score > 0.3:
                            suggestions.append({
                                'source': node1,
                                'target': node2,
                                'reason': f'Comparten {len(common)} conexiones',
                                'score': score,
                                'type': 'common_neighbors',
                                'evidence': [G.nodes[n]['label'] for n in common[:3]]
                            })
        
        # Strategy 2: Content similarity for unconnected nodes
        nodes = self.session.query(Node).all()
        node_dict = {n.id: n for n in nodes}
        
        for i, n1 in enumerate(nodes):
            for n2 in nodes[i+1:]:
                if not G.has_edge(n1.id, n2.id):
                    # Check text similarity
                    text1 = f"{n1.label} {n1.description or ''}"
                    text2 = f"{n2.label} {n2.description or ''}"
                    
                    similarity = self.extractor.calculate_similarity(text1, text2)
                    
                    if similarity > 0.4:
                        suggestions.append({
                            'source': n1.id,
                            'target': n2.id,
                            'reason': 'Contenido similar',
                            'score': similarity,
                            'type': 'content_similarity',
                            'source_label': n1.label,
                            'target_label': n2.label
                        })
        
        # Sort by score and return top suggestions
        suggestions.sort(key=lambda x: x['score'], reverse=True)
        
        # Add labels to suggestions
        for s in suggestions[:max_suggestions]:
            if 'source_label' not in s:
                s['source_label'] = node_dict.get(s['source'], {}).label if s['source'] in node_dict else 'Unknown'
            if 'target_label' not in s:
                s['target_label'] = node_dict.get(s['target'], {}).label if s['target'] in node_dict else 'Unknown'
        
        return suggestions[:max_suggestions]
    
    def apply_suggestion(self, source_id: int, target_id: int) -> bool:
        """Convert a suggestion into a real edge"""
        try:
            self._create_edge(source_id, target_id, weight=0.8, 
                             rel_type='suggested', is_suggested=False)
            self.session.commit()
            self._invalidate_cache()
            return True
        except Exception as e:
            self.session.rollback()
            return False
    
    def get_centrality(self) -> List[Dict]:
        """Calculate centrality metrics for nodes"""
        G = self.get_networkx_graph()
        
        if len(G.nodes()) < 2:
            return []
        
        # Degree centrality
        degree_cent = nx.degree_centrality(G)
        
        # Betweenness centrality (bridges between communities)
        try:
            between_cent = nx.betweenness_centrality(G)
        except:
            between_cent = {}
        
        # Eigenvector centrality (influence)
        try:
            eigen_cent = nx.eigenvector_centrality(G, max_iter=100)
        except:
            eigen_cent = {}
        
        results = []
        for node_id in G.nodes():
            node_data = G.nodes[node_id]
            results.append({
                'id': node_id,
                'label': node_data.get('label', 'Unknown'),
                'degree': degree_cent.get(node_id, 0),
                'betweenness': between_cent.get(node_id, 0),
                'eigenvector': eigen_cent.get(node_id, 0),
                'connections': len(list(G.neighbors(node_id)))
            })
        
        return sorted(results, key=lambda x: x['degree'], reverse=True)
    
    def get_clusters(self) -> List[Dict]:
        """Find clusters/communities in the graph"""
        G = self.get_networkx_graph()
        
        if len(G.nodes()) < 3:
            return []
        
        try:
            communities = nx.community.greedy_modularity_communities(G)
            
            cluster_list = []
            for i, community in enumerate(communities):
                subgraph = G.subgraph(community)
                labels = [G.nodes[n]['label'] for n in community]
                
                cluster_list.append({
                    'id': i,
                    'size': len(community),
                    'nodes': list(community),
                    'labels': labels,
                    'density': nx.density(subgraph),
                    'representative': labels[0] if labels else 'Unknown'
                })
            
            return sorted(cluster_list, key=lambda x: x['size'], reverse=True)
        except:
            return []
    
    def search_nodes(self, query: str) -> List[Dict]:
        """Search nodes by label or description"""
        query_lower = query.lower()
        
        nodes = self.session.query(Node).filter(
            Node.label.ilike(f'%{query_lower}%') | 
            Node.description.ilike(f'%{query_lower}%')
        ).all()
        
        return [n.to_dict() for n in nodes]
    
    def get_node_details(self, node_id: int) -> Optional[Dict]:
        """Get detailed information about a node and its connections"""
        node = self.session.query(Node).get(node_id)
        if not node:
            return None
        
        G = self.get_networkx_graph()
        
        # Get neighbors
        neighbors = []
        if G.has_node(node_id):
            for neighbor_id in G.neighbors(node_id):
                edge_data = G.get_edge_data(node_id, neighbor_id)
                neighbors.append({
                    'id': neighbor_id,
                    'label': G.nodes[neighbor_id].get('label', 'Unknown'),
                    'weight': edge_data.get('weight', 1.0),
                    'type': edge_data.get('type', 'related')
                })
        
        return {
            'node': node.to_dict(),
            'connections': neighbors,
            'connection_count': len(neighbors)
        }
    
    def delete_node(self, node_id: int) -> bool:
        """Delete a node and its edges"""
        try:
            node = self.session.query(Node).get(node_id)
            if node:
                self.session.delete(node)
                self.session.commit()
                self._invalidate_cache()
                return True
            return False
        except Exception:
            self.session.rollback()
            return False
