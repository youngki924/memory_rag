# Memory and RAG

A Python application concept that combines conversational memory with retrieval-augmented generation (RAG) over a user's personal documents. The intended stack is LangGraph for orchestration, LangChain integrations, Gemini for language generation and embeddings, and PostgreSQL with pgvector for persistence and semantic search.

The repository includes PDF ingestion, semantic retrieval over PostgreSQL with pgvector, and a LangGraph conversation agent. PostgreSQL-backed checkpointing is also available through `postgres_graph()`.

## Architecture

```mermaid
flowchart TD
    U[User] -->|Question or document upload| A[Python application]
    A --> G[LangGraph agent]
    G -->|Load recent conversation context| CM[Conversation memory]
    CM <--> PG[(PostgreSQL)]
    G -->|Search relevant document chunks| KR[Knowledge retrieval]
    KR --> V[(pgvector in PostgreSQL)]
    G -->|Question + conversation context + retrieved passages| L[Gemini LLM]
    L -->|Answer| G
    G -->|Persist user and assistant turns| CM
    G -->|Response| U

    A -->|Upload: parse, split, embed, store| I[Document ingestion]
    I --> V
```

### Components

- **Python application:** Accepts user questions and document uploads and connects the application services.
- **LangGraph agent:** Coordinates the request flow, deciding when to load conversation history, retrieve document passages, call Gemini, and save the resulting turns.
- **Conversation memory:** Provides relevant prior messages and conversation context. Conversation records are persisted in PostgreSQL so context can be restored across requests.
- **Document ingestion:** Parses uploaded personal documents, splits their contents into searchable chunks, creates embeddings, and stores the chunks and metadata.
- **Knowledge retrieval:** Uses semantic similarity search over document embeddings in pgvector to find passages relevant to a question.
- **Gemini LLM:** Generates a response using the user's question, conversation context, and retrieved document passages.
- **PostgreSQL + pgvector:** A shared persistence layer for conversation data and the document chunks, metadata, and vectors used in retrieval.

## Request flows

### Ask a question

1. The application sends the question to the LangGraph agent.
2. The agent loads the relevant conversation history from PostgreSQL.
3. The agent searches pgvector for relevant passages from the user's documents.
4. The agent supplies the question, conversation context, and retrieved passages to Gemini.
5. The agent returns Gemini's answer and persists the new conversation turns.

### Upload a document

1. The application accepts the document and passes it to the ingestion flow.
2. The ingestion flow extracts text and splits it into chunks.
3. Embeddings and chunk metadata are stored in PostgreSQL using pgvector, making the document available to later retrieval requests.

## Conversation agent

The `agent/` package contains a LangGraph conversation graph. `AgentState.messages` uses LangGraph's `add_messages` reducer so each user message and model response is appended to the conversation. For each user question, the graph creates a query embedding and retrieves the five closest chunks from `document_chunks` using pgvector cosine distance. Gemini receives those passages with instructions to ground document answers in them and cite their filenames. If no passages are retrieved, the agent says when the documents do not provide an answer. `postgres_graph()` uses LangGraph's `PostgresSaver`, calls `setup()` to create its checkpoint tables, and persists history by `thread_id` in PostgreSQL. `build_graph()` without a checkpointer still uses `InMemorySaver` for quick local experiments.

Create and activate a project virtual environment, then install the dependencies and set a Gemini API key:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set `GEMINI_API_KEY` (or `GOOGLE_API_KEY`) in the environment or in a root `.env` file. The package loads `.env` automatically. `postgres_graph()` uses the PostgreSQL environment variables documented above, plus `POSTGRES_HOST` (default `localhost`). You can instead provide a complete psycopg connection string in `DATABASE_URL`. Use a stable thread ID for messages in the same conversation:

```python
from langchain_core.messages import HumanMessage

from agent import postgres_graph

config = {"configurable": {"thread_id": "conversation-123"}}

with postgres_graph() as graph:
    graph.invoke({"messages": [HumanMessage(content="Hi, I'm Sam.")]}, config)
    second = graph.invoke(
        {"messages": [HumanMessage(content="What is my name?")]}, config
    )
    print(second["messages"][-1].content)
```

The `with` block keeps the database connection open for graph invocations. The checkpointer stores LangGraph checkpoints in its own tables in the same PostgreSQL database as `conversation` and `conversation_messages`; it does not currently write directly to those application tables.

Start an interactive conversation with the agent:

```powershell
python -m agent
```

The CLI prompts for questions and retrieves relevant PDF passages on each turn. PostgreSQL checkpoints retain conversation history. The CLI prints a conversation ID; pass it back with `python -m agent --thread-id <id>` (or set `THREAD_ID`) to resume that conversation. Type `exit` or `quit` to end the session.

## Ingest a PDF

The PDF ingestion module loads pages with `PyPDFLoader`, splits text into 1,000-character chunks with 200-character overlap, creates Gemini document embeddings with 768 dimensions, and inserts each chunk into `document_chunks`. It uses the same `DATABASE_URL` or `POSTGRES_*` connection settings as the agent.

```powershell
python -m agent.ingest_pdf .\architecture.pdf
```

Set `GEMINI_API_KEY` or `GOOGLE_API_KEY` before running. Set `GEMINI_EMBEDDING_MODEL` to override the default `models/gemini-embedding-001`. Re-running ingestion inserts another set of rows for that PDF; it does not replace previous rows.

## Intended technology

| Area | Technology |
| --- | --- |
| Application | Python |
| Agent orchestration | LangGraph |
| LLM and embedding integrations | LangChain |
| Language model | Gemini |
| Persistence and vector search | PostgreSQL with pgvector |

## Local PostgreSQL

Docker scripts in `bin/` start a persistent PostgreSQL 16 container using the pgvector image. The initialization SQL enables the `vector` extension when the database volume is first created.

```powershell
.\bin\start-postgres.ps1
```

```sh
./bin/start-postgres.sh
```

Defaults for local development:

| Setting | Default |
| --- | --- |
| Container | `memory-rag-postgres` |
| Database | `memory_rag` |
| User | `memory_rag` |
| Password | `memory_rag_dev` |
| Host port | `5432` |

Each setting can be overridden with the corresponding environment variable: `POSTGRES_CONTAINER_NAME`, `POSTGRES_IMAGE`, `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, or `POSTGRES_PORT`. Set `POSTGRES_PASSWORD` to a private value outside local development. Data persists in the Docker volume `<container-name>-data`.

On first initialization, `bin/init/01-enable-vector.sql` enables pgvector and creates these tables:

| Table | Columns | Purpose |
| --- | --- | --- |
| `conversation` | `conversation_id` (UUID primary key), `user_id` (required), `created_at` | One record per conversation. |
| `conversation_messages` | `message_id` (UUID primary key), `conversation_id` (foreign key), `role`, `content`, `created_at` | Ordered user and assistant messages belonging to a conversation. |
| `document_chunks` | `id` (bigint primary key), `document_name`, `content`, `embedding` (`VECTOR(768)`) | Document text chunks and their semantic embeddings for similarity search. |

Message roles are constrained to `user` and `assistant`. Deleting a conversation cascades to its messages. Indexes support listing a user's conversations by creation time and loading a conversation's messages in order. The embedding column expects vectors with exactly 768 dimensions; the embedding model must produce that size.

To stop the database while keeping its data, run `docker stop memory-rag-postgres`. Start it again by running the script. Removing the container does not remove the volume; remove the volume only when you intend to delete the local database data.

## Future implementation areas

- Connect LangGraph checkpointing to PostgreSQL for conversation state that survives process restarts.
- Add application tables and migrations for conversations, messages, documents, and embeddings.
- Configure credentials and runtime settings through environment variables.
