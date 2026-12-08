# DocChat — Buscador semántico y chat sobre documentos (RAG API)

API RAG asíncrona sobre PDFs con **FastAPI + PostgreSQL/pgvector** y un frontend **React + Vite + TypeScript + Tailwind**.
Ingesta en segundo plano, búsqueda híbrida (vectorial + full-text) y respuestas en streaming (SSE) con **citas verificables** (documento, página y fragmento exacto).

## Características

- Ingesta asíncrona: `POST /documents` responde `202` al instante; extracción, chunking y embeddings corren en segundo plano (`PROCESSING → READY | FAILED`).
- Recuperación híbrida: similitud coseno (HNSW) + búsqueda léxica (GIN/`tsvector`) fusionadas con **Reciprocal Rank Fusion**.
- Chat por **SSE**: primero el evento `sources`, luego los `token`, y por último `done` (o `error`).
- Aislamiento por sesión mediante `X-Session-Id` (sin login; `guest` por defecto).
- Proveedor de IA intercambiable (OpenAI o cualquier servidor compatible: Ollama, vLLM, LM Studio).
- Logging JSON estructurado con `request_id`, errores con envelope uniforme, migraciones con Alembic.

## Arquitectura

```mermaid
flowchart LR
    UI[React SPA] -- "POST /documents (PDF)" --> API
    UI -- "GET /documents (polling)" --> API
    UI -- "POST /chat (SSE)" --> API
    subgraph Backend [FastAPI]
        API[api/routes] --> SVC[services]
        SVC --> REPO[repositories]
        SVC --> BG[[BackgroundTasks: IngestionService]]
    end
    REPO --> PG[(PostgreSQL 16 + pgvector)]
    BG --> REPO
    BG -- embeddings --> LLM[(OpenAI-compatible API)]
    SVC -- embeddings + chat stream --> LLM
```

```mermaid
sequenceDiagram
    participant U as Usuario
    participant A as API
    participant B as Background
    participant D as Postgres
    participant L as LLM/Embeddings
    U->>A: POST /documents (PDF)
    A->>D: INSERT document (PROCESSING)
    A-->>U: 202 Accepted
    A->>B: add_task(process)
    B->>B: PyMuPDF (thread) + chunking
    B->>L: embeddings por lotes (concurrencia limitada)
    B->>D: INSERT chunks + status=READY (1 transacción)
    U->>A: POST /chat {question}
    A->>L: embed(question)
    A->>D: top-N vectorial + top-N full-text
    A->>A: RRF -> top-K
    A-->>U: event: sources
    A->>L: chat.completions (stream)
    L-->>A: deltas
    A-->>U: event: token (xN) ... event: done
```

### Estructura

```
backend/app
├── api/        routes + dependencias (FastAPI)       ← solo HTTP
├── schemas/    DTOs Pydantic v2                      ← contratos
├── services/   lógica de negocio y RAG               ← sin SQL, sin HTTP
├── repositories/ acceso a Postgres/pgvector          ← único lugar con consultas
├── models/     ORM SQLAlchemy 2.0
├── core/       config, logging JSON, excepciones, DB
└── container.py raíz de composición (DI explícita)
```

## Decisiones técnicas

**Por qué pgvector.** Un solo motor transaccional para metadatos, vectores y texto: el estado del documento y sus chunks cambian en una única transacción, el filtrado por sesión/documento es un `WHERE` normal y no hay un segundo sistema que operar ni sincronizar. A esta escala (decenas de miles de chunks) HNSW da latencias de milisegundos. Si el corpus creciera a decenas de millones de vectores, se evalúa un almacén dedicado.

**Búsqueda híbrida + RRF.** Los embeddings fallan con identificadores, siglas y términos exactos; el full-text los resuelve. Las puntuaciones de ambos no son comparables, así que se fusionan por **rango** (`1/(60+rank)`) en lugar de ponderar scores. El `tsvector` es una columna generada (`GENERATED ALWAYS`) con configuración `simple` (agnóstica al idioma) e índice GIN. Los vectores bajo `MIN_SIMILARITY` se descartan para que "sin contexto" produzca un "no lo sé" en vez de una alucinación.

**Estrategia de chunking.** Ventana deslizante de ~1200 caracteres con solape de 200, que corta en el mejor separador disponible (párrafo > línea > frase > coma > espacio) y nunca empieza a mitad de palabra. Se fragmenta **por página**, de modo que cada chunk tiene una página exacta para la cita (el costo: no se capturan ideas que cruzan páginas; el solape mitiga el caso dentro de una página). Se normaliza el texto (guiones de fin de línea, espacios).

**Concurrencia.**
- Endpoints, DB (`asyncpg`) y llamadas al LLM son 100 % asíncronos.
- La extracción con PyMuPDF (CPU-bound) corre en `asyncio.to_thread` para no bloquear el event loop.
- `asyncio.Semaphore` limita ingestas simultáneas (`MAX_CONCURRENT_INGESTIONS`) y peticiones de embeddings en paralelo (`EMBEDDING_CONCURRENCY`), protegiendo memoria y rate limits.
- La conexión a la BD **no se retiene** mientras el LLM transmite: la recuperación usa una sesión corta que se cierra antes del streaming.
- La recuperación ocurre *antes* de abrir el stream, así los fallos devuelven códigos HTTP correctos; los fallos durante el stream viajan como evento `error`.
- Si el cliente se desconecta, `CancelledError` se propaga y el stream hacia el proveedor se cierra.

**Fiabilidad de `BackgroundTasks`.** Corren en el mismo proceso: un reinicio puede dejar documentos en `PROCESSING`. Al arrancar, los que superan `STALE_PROCESSING_MINUTES` pasan a `FAILED` con un mensaje claro (el umbral evita pisar tareas vivas de otros workers). Para durabilidad real, el siguiente paso natural es una cola (ARQ/SQS) manteniendo `IngestionService` intacto.

**Multi-tenencia ligera.** Todas las consultas filtran por `session_id` (header `X-Session-Id`, validado con regex). No es seguridad —no hay autenticación—, es aislamiento entre navegadores.

## Ejecución local

**Requisitos:** Python 3.12+, Node 20+, PostgreSQL 16 con la extensión `pgvector` instalada en el servidor.

```bash
# 1) Base de datos (como superusuario)
createdb -U postgres rag
psql -U postgres -c "CREATE USER rag WITH PASSWORD 'rag'" -c "GRANT ALL ON DATABASE rag TO rag"
psql -U postgres -d rag -f backend/sql/init.sql
psql -U postgres -d rag -c "GRANT ALL ON SCHEMA public TO rag"

# 2) Backend
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
cp .env.example .env            # edita OPENAI_API_KEY (o apunta a un modelo local)
alembic upgrade head
uvicorn app.main:app --reload   # http://localhost:8000/docs
pytest                          # tests del chunker

# 3) Frontend
cd ../frontend
npm install
cp .env.example .env
npm run dev                     # http://localhost:5173
```

> Con un modelo local (p. ej. Ollama): `OPENAI_BASE_URL=http://localhost:11434/v1`, `EMBEDDING_MODEL=nomic-embed-text`, `EMBEDDING_DIMENSIONS=768`, `CHAT_MODEL=llama3.1`. La dimensión debe fijarse **antes** de `alembic upgrade head`.

## API (ejemplos `curl`)

```bash
H='X-Session-Id: demo-1'

# Subir un PDF  -> 202 {"status":"PROCESSING", ...}
curl -X POST http://localhost:8000/api/v1/documents -H "$H" -F "file=@./paper.pdf"

# Listar / consultar estado
curl http://localhost:8000/api/v1/documents -H "$H"
curl http://localhost:8000/api/v1/documents/<document_id> -H "$H"

# Preguntar con streaming SSE (-N desactiva el buffer de curl)
curl -N -X POST http://localhost:8000/api/v1/chat \
  -H "$H" -H "Content-Type: application/json" -H "Accept: text/event-stream" \
  -d '{"question":"¿Cuáles son las conclusiones principales?","document_ids":["<document_id>"],"top_k":5}'

# Eliminar
curl -X DELETE http://localhost:8000/api/v1/documents/<document_id> -H "$H"
```

Formato del stream:

```
event: sources
data: [{"index":1,"document_name":"paper.pdf","page_number":4,"content":"…","similarity":0.61,"document_id":"…"}]

event: token
data: {"delta":"Las conclusiones "}

event: done
data: {}
```

Errores: `{"error": {"code": "invalid_file", "message": "...", "request_id": "..."}}`.

## Límites conocidos y siguientes pasos

- PDFs escaneados (sin capa de texto) fallan con un mensaje explícito; añadir OCR (Tesseract/`ocrmypdf`) es la extensión natural.
- Cola de trabajos duradera (ARQ/SQS) y *rate limiting* por sesión.
- Reranker (cross-encoder) sobre el top-N antes de generar; evaluación offline (recall@k, faithfulness).
- Con filtros muy selectivos, el índice HNSW puede devolver menos de N resultados; con pgvector ≥ 0.8 se puede activar `hnsw.iterative_scan`.
- Autenticación real si se expone públicamente (hoy `X-Session-Id` solo aísla, no protege).
