/**
 * Memory Graph - D3.js Visualization
 * Interactive force-directed graph for knowledge exploration
 */

class MemoryGraph {
    constructor() {
        this.svg = null;
        this.simulation = null;
        this.nodes = [];
        this.links = [];
        this.width = 0;
        this.height = 0;
        this.transform = d3.zoomIdentity;
        this.physicsEnabled = true;
        
        // Color scheme
        this.colors = {
            tech: '#00cec9',
            concept: '#fdcb6e',
            entity: '#e17055',
            default: '#6c5ce7'
        };
        
        this.init();
    }
    
    init() {
        const container = document.getElementById('graph-viz');
        this.width = container.clientWidth;
        this.height = container.clientHeight;
        
        // Create SVG
        this.svg = d3.select('#graph-viz')
            .append('svg')
            .attr('width', this.width)
            .attr('height', this.height);
        
        // Add zoom behavior
        const zoom = d3.zoom()
            .scaleExtent([0.1, 4])
            .on('zoom', (e) => {
                this.transform = e.transform;
                this.g.attr('transform', e.transform);
            });
        
        this.svg.call(zoom);
        
        // Create main group for zoom/pan
        this.g = this.svg.append('g');
        
        // Arrow markers for directed edges
        this.svg.append('defs').selectAll('marker')
            .data(['end'])
            .enter().append('marker')
            .attr('id', 'arrow')
            .attr('viewBox', '0 -5 10 10')
            .attr('refX', 25)
            .attr('refY', 0)
            .attr('markerWidth', 6)
            .attr('markerHeight', 6)
            .attr('orient', 'auto')
            .append('path')
            .attr('d', 'M0,-5L10,0L0,5')
            .attr('fill', '#a0a0b8');
        
        // Load initial data
        this.loadData();
        this.setupEventListeners();
        
        // Handle window resize
        window.addEventListener('resize', () => this.handleResize());
    }
    
    async loadData() {
        try {
            const response = await fetch('/api/graph');
            const data = await response.json();
            
            this.nodes = data.nodes.map(n => ({
                ...n,
                radius: this.getNodeRadius(n)
            }));
            
            this.links = data.edges.map(e => ({
                ...e,
                source: e.source,
                target: e.target
            }));
            
            // Update stats
            document.getElementById('node-count').textContent = data.stats.node_count;
            document.getElementById('edge-count').textContent = data.stats.edge_count;
            
            this.render();
            this.loadSuggestions();
            this.loadStats();
        } catch (error) {
            console.error('Error loading graph:', error);
        }
    }
    
    getNodeRadius(node) {
        // Size based on connections (will be updated after simulation)
        const baseSize = node.type === 'tech' ? 12 : 8;
        return baseSize;
    }
    
    getNodeColor(node) {
        return this.colors[node.type] || this.colors.default;
    }
    
    render() {
        // Clear existing
        this.g.selectAll('*').remove();
        
        if (this.nodes.length === 0) {
            this.showEmptyState();
            return;
        }
        
        // Create simulation
        this.simulation = d3.forceSimulation(this.nodes)
            .force('link', d3.forceLink(this.links).id(d => d.id).distance(100))
            .force('charge', d3.forceManyBody().strength(-300))
            .force('center', d3.forceCenter(this.width / 2, this.height / 2))
            .force('collision', d3.forceCollide().radius(d => d.radius + 5));
        
        // Create links
        const link = this.g.append('g')
            .attr('class', 'links')
            .selectAll('line')
            .data(this.links)
            .enter().append('line')
            .attr('class', d => `link ${d.suggested ? 'suggested' : ''}`)
            .attr('stroke', d => d.suggested ? '#a0a0b8' : '#6c5ce7')
            .attr('stroke-width', d => Math.sqrt(d.weight * 3) || 1)
            .attr('stroke-opacity', d => d.suggested ? 0.4 : 0.6);
        
        // Create nodes
        const node = this.g.append('g')
            .attr('class', 'nodes')
            .selectAll('g')
            .data(this.nodes)
            .enter().append('g')
            .attr('class', 'node')
            .call(d3.drag()
                .on('start', (e, d) => this.dragstarted(e, d))
                .on('drag', (e, d) => this.dragged(e, d))
                .on('end', (e, d) => this.dragended(e, d)));
        
        // Add circles to nodes
        node.append('circle')
            .attr('r', d => d.radius)
            .attr('fill', d => this.getNodeColor(d))
            .attr('stroke', '#1a1a2e')
            .attr('stroke-width', 2);
        
        // Add labels
        node.append('text')
            .attr('dx', d => d.radius + 5)
            .attr('dy', 4)
            .text(d => d.label.length > 20 ? d.label.slice(0, 20) + '...' : d.label)
            .style('font-size', '11px')
            .style('fill', '#e8e8f0');
        
        // Click handler
        node.on('click', (e, d) => {
            e.stopPropagation();
            this.showNodeDetails(d);
        });
        
        // Hover effects
        node.on('mouseenter', (e, d) => {
            // Highlight connected links
            link.style('stroke-opacity', l => 
                (l.source.id === d.id || l.target.id === d.id) ? 1 : 0.1
            );
            link.style('stroke-width', l => 
                (l.source.id === d.id || l.target.id === d.id) ? 3 : 1
            );
            // Fade other nodes
            node.style('opacity', n => 
                this.isConnected(d, n) ? 1 : 0.3
            );
        });
        
        node.on('mouseleave', () => {
            link.style('stroke-opacity', d => d.suggested ? 0.4 : 0.6);
            link.style('stroke-width', d => Math.sqrt(d.weight * 3) || 1);
            node.style('opacity', 1);
        });
        
        // Update positions on tick
        this.simulation.on('tick', () => {
            link
                .attr('x1', d => d.source.x)
                .attr('y1', d => d.source.y)
                .attr('x2', d => d.target.x)
                .attr('y2', d => d.target.y);
            
            node.attr('transform', d => `translate(${d.x},${d.y})`);
        });
    }
    
    isConnected(a, b) {
        return this.links.some(l => 
            (l.source.id === a.id && l.target.id === b.id) ||
            (l.source.id === b.id && l.target.id === a.id)
        ) || a.id === b.id;
    }
    
    showEmptyState() {
        this.g.append('text')
            .attr('x', this.width / 2)
            .attr('y', this.height / 2)
            .attr('text-anchor', 'middle')
            .attr('fill', '#a0a0b8')
            .style('font-size', '16px')
            .text('Agrega una conversación para comenzar 🧠');
    }
    
    dragstarted(event, d) {
        if (!event.active) this.simulation.alphaTarget(0.3).restart();
        d.fx = d.x;
        d.fy = d.y;
    }
    
    dragged(event, d) {
        d.fx = event.x;
        d.fy = event.y;
    }
    
    dragended(event, d) {
        if (!event.active) this.simulation.alphaTarget(0);
        d.fx = null;
        d.fy = null;
    }
    
    async showNodeDetails(node) {
        try {
            const response = await fetch(`/api/nodes/${node.id}`);
            const data = await response.json();
            
            const modal = document.getElementById('node-modal');
            const title = document.getElementById('modal-title');
            const body = document.getElementById('modal-body');
            
            title.textContent = data.node.label;
            
            let connectionsHtml = '';
            if (data.connections && data.connections.length > 0) {
                connectionsHtml = `
                    <h4>Conexiones (${data.connection_count})</h4>
                    <div class="connections-list">
                        ${data.connections.map(c => `
                            <div class="connection-item">
                                <span class="connection-label">${c.label}</span>
                                <span class="connection-type">${c.type}</span>
                            </div>
                        `).join('')}
                    </div>
                `;
            }
            
            body.innerHTML = `
                <div class="node-meta">
                    <span class="node-type-badge" style="background: ${this.getNodeColor(data.node)}">
                        ${data.node.type}
                    </span>
                    <span class="node-date">
                        ${new Date(data.node.created_at).toLocaleDateString()}
                    </span>
                </div>
                ${data.node.description ? `<p class="node-description">${data.node.description}</p>` : ''}
                ${connectionsHtml}
            `;
            
            modal.classList.remove('hidden');
        } catch (error) {
            console.error('Error loading node details:', error);
        }
    }
    
    async loadSuggestions() {
        try {
            const response = await fetch('/api/suggestions');
            const suggestions = await response.json();
            
            const container = document.getElementById('suggestions-list');
            
            if (suggestions.length === 0) {
                container.innerHTML = '<div class="empty-state">No hay sugerencias aún. Agrega más conversaciones.</div>';
                return;
            }
            
            container.innerHTML = suggestions.map(s => `
                <div class="suggestion-item" data-source="${s.source}" data-target="${s.target}">
                    <div class="suggestion-nodes">
                        <span class="suggestion-node">${s.source_label}</span>
                        <span class="suggestion-arrow">→</span>
                        <span class="suggestion-node">${s.target_label}</span>
                    </div>
                    <div class="suggestion-reason">${s.reason} (${(s.score * 100).toFixed(0)}%)</div>
                    ${s.evidence ? `<div class="suggestion-evidence">${s.evidence.join(', ')}</div>` : ''}
                    <div class="suggestion-actions">
                        <button class="btn btn-small btn-primary apply-suggestion">Conectar</button>
                        <button class="btn btn-small btn-secondary ignore-suggestion">Ignorar</button>
                    </div>
                </div>
            `).join('');
            
            // Add click handlers
            container.querySelectorAll('.apply-suggestion').forEach(btn => {
                btn.addEventListener('click', async (e) => {
                    const item = e.target.closest('.suggestion-item');
                    const sourceId = item.dataset.source;
                    const targetId = item.dataset.target;
                    
                    try {
                        const response = await fetch('/api/suggestions/apply', {
                            method: 'POST',
                            headers: {'Content-Type': 'application/json'},
                            body: JSON.stringify({source_id: parseInt(sourceId), target_id: parseInt(targetId)})
                        });
                        
                        if (response.ok) {
                            item.remove();
                            this.loadData(); // Refresh graph
                        }
                    } catch (error) {
                        console.error('Error applying suggestion:', error);
                    }
                });
            });
        } catch (error) {
            console.error('Error loading suggestions:', error);
        }
    }
    
    async loadStats() {
        try {
            const response = await fetch('/api/stats');
            const stats = await response.json();
            
            const container = document.getElementById('stats-content');
            container.innerHTML = `
                <div class="stats-grid">
                    <div class="stat-card">
                        <h4>Total Nodos</h4>
                        <div class="stat-value">${stats.nodes}</div>
                    </div>
                    <div class="stat-card">
                        <h4>Total Conexiones</h4>
                        <div class="stat-value">${stats.edges}</div>
                    </div>
                    <div class="stat-card">
                        <h4>Clusters Detectados</h4>
                        <div class="stat-value">${stats.clusters}</div>
                    </div>
                    <div class="stat-card">
                        <h4>Conceptos Principales</h4>
                        <div class="top-nodes-list">
                            ${stats.top_nodes.map(n => `
                                <div class="top-node">
                                    <span>${n.label}</span>
                                    <span class="top-node-score">${n.connections} conex.</span>
                                </div>
                            `).join('')}
                        </div>
                    </div>
                </div>
            `;
        } catch (error) {
            console.error('Error loading stats:', error);
        }
    }
    
    setupEventListeners() {
        // Tab navigation
        document.querySelectorAll('.nav-tab').forEach(tab => {
            tab.addEventListener('click', () => {
                document.querySelectorAll('.nav-tab').forEach(t => t.classList.remove('active'));
                document.querySelectorAll('.tab-content').forEach(t => t.classList.remove('active'));
                
                tab.classList.add('active');
                document.getElementById(`tab-${tab.dataset.tab}`).classList.add('active');
            });
        });
        
        // Add conversation form
        document.getElementById('add-form').addEventListener('submit', async (e) => {
            e.preventDefault();
            
            const title = document.getElementById('conv-title').value;
            const content = document.getElementById('conv-content').value;
            
            if (!content.trim()) return;
            
            const resultBox = document.getElementById('add-result');
            resultBox.classList.remove('hidden');
            resultBox.innerHTML = '<div class="loading">Procesando...</div>';
            
            try {
                const response = await fetch('/api/conversations', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({title, content, source: 'manual'})
                });
                
                const data = await response.json();
                
                resultBox.innerHTML = `
                    <strong>✅ ${data.nodes.length} conceptos extraídos</strong>
                    <ul>
                        ${data.nodes.map(n => `<li>${n.label} (${n.type})</li>`).join('')}
                    </ul>
                `;
                
                // Clear form
                document.getElementById('conv-title').value = '';
                document.getElementById('conv-content').value = '';
                
                // Refresh graph
                this.loadData();
                
            } catch (error) {
                resultBox.innerHTML = '<strong class="error">Error al procesar</strong>';
            }
        });
        
        // Search
        let searchTimeout;
        document.getElementById('search-input').addEventListener('input', (e) => {
            clearTimeout(searchTimeout);
            searchTimeout = setTimeout(() => this.handleSearch(e.target.value), 300);
        });
        
        // Graph controls
        document.getElementById('zoom-in').addEventListener('click', () => {
            this.svg.transition().call(d3.zoom().transform, this.transform.scale(1.3));
        });
        
        document.getElementById('zoom-out').addEventListener('click', () => {
            this.svg.transition().call(d3.zoom().transform, this.transform.scale(0.7));
        });
        
        document.getElementById('reset-zoom').addEventListener('click', () => {
            this.svg.transition().call(d3.zoom().transform, d3.zoomIdentity);
        });
        
        document.getElementById('toggle-physics').addEventListener('click', (e) => {
            this.physicsEnabled = !this.physicsEnabled;
            e.target.textContent = this.physicsEnabled ? '⏸' : '▶';
            
            if (this.simulation) {
                if (this.physicsEnabled) {
                    this.simulation.restart();
                } else {
                    this.simulation.stop();
                }
            }
        });
        
        // Modal close
        document.querySelector('.modal-close').addEventListener('click', () => {
            document.getElementById('node-modal').classList.add('hidden');
        });
        
        document.getElementById('node-modal').addEventListener('click', (e) => {
            if (e.target.id === 'node-modal') {
                document.getElementById('node-modal').classList.add('hidden');
            }
        });
    }
    
    async handleSearch(query) {
        const resultsContainer = document.getElementById('search-results');
        
        if (!query.trim()) {
            resultsContainer.innerHTML = '';
            return;
        }
        
        try {
            const response = await fetch(`/api/nodes/search?q=${encodeURIComponent(query)}`);
            const data = await response.json();
            
            if (data.results.length === 0) {
                resultsContainer.innerHTML = '<div class="empty-state">No se encontraron resultados</div>';
                return;
            }
            
            resultsContainer.innerHTML = data.results.map(r => `
                <div class="search-result-item" data-id="${r.id}">
                    <div class="search-result-title">${r.label}</div>
                    <div class="search-result-type">${r.type}</div>
                </div>
            `).join('');
            
            // Click to focus on node
            resultsContainer.querySelectorAll('.search-result-item').forEach(item => {
                item.addEventListener('click', () => {
                    const nodeId = parseInt(item.dataset.id);
                    const node = this.nodes.find(n => n.id === nodeId);
                    if (node) {
                        // Center view on node
                        const scale = 1.5;
                        const x = this.width / 2 - node.x * scale;
                        const y = this.height / 2 - node.y * scale;
                        this.svg.transition().call(
                            d3.zoom().transform,
                            d3.zoomIdentity.translate(x, y).scale(scale)
                        );
                        this.showNodeDetails(node);
                    }
                });
            });
            
        } catch (error) {
            console.error('Error searching:', error);
        }
    }
    
    handleResize() {
        const container = document.getElementById('graph-viz');
        this.width = container.clientWidth;
        this.height = container.clientHeight;
        
        this.svg
            .attr('width', this.width)
            .attr('height', this.height);
        
        if (this.simulation) {
            this.simulation.force('center', d3.forceCenter(this.width / 2, this.height / 2));
            this.simulation.alpha(0.3).restart();
        }
    }
}

// Initialize on load
document.addEventListener('DOMContentLoaded', () => {
    window.memoryGraph = new MemoryGraph();
});
