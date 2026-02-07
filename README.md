# Memory Graph - Sistema de Grafos de Conocimiento

Aplicación web para visualizar y explorar conexiones entre ideas, conceptos y conversaciones.

## Características

- 🧠 **Extracción automática** de conceptos de conversaciones
- 🕸️ **Visualización interactiva** con D3.js
- 🔗 **Detección de conexiones** no obvias entre ideas
- 💾 **Persistencia** en SQLite
- 🔍 **Búsqueda y filtrado** avanzado
- 📊 **Métricas de conocimiento**

## Instalación

```bash
# Clonar o navegar al proyecto
cd ~/clawd/proyectos/memory-graph

# Crear entorno virtual
python3 -m venv venv
source venv/bin/activate

# Instalar dependencias
pip install -r requirements.txt

# Iniciar aplicación
python run.py
```

## Uso

1. Abrir http://localhost:8000 en el navegador
2. Agregar conversaciones/ideas en el panel lateral
3. Explorar el grafo visualmente
4. Descubrir conexiones sugeridas

## Estructura

```
memory-graph/
├── app/
│   ├── __init__.py
│   ├── main.py           # FastAPI app
│   ├── models.py         # SQLAlchemy models
│   ├── graph_engine.py   # Lógica de grafos
│   ├── concept_extractor.py
│   └── database.py
├── static/
│   ├── css/style.css
│   └── js/graph.js       # D3.js visualization
├── templates/
│   └── index.html
└── tests/
```

## API Endpoints

- `GET /` - Interfaz web
- `POST /api/conversations` - Agregar conversación
- `GET /api/nodes` - Listar nodos
- `GET /api/edges` - Listar conexiones
- `GET /api/graph` - Grafo completo
- `GET /api/suggestions` - Conexiones sugeridas
- `POST /api/nodes/{id}/connect` - Crear conexión manual
