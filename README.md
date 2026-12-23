# Memory and RAG

A Python application concept that combines conversational memory with retrieval-augmented generation (RAG) over a user's personal documents. The intended stack is LangGraph for orchestration, LangChain integrations, Gemini for language generation and embeddings, and PostgreSQL with pgvector for persistence and semantic search.

> This repository currently contains the project overview only. The architecture below describes the intended system; it does not imply that the application components are implemented yet.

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

On first initialization, `bin/init/01-enable-vector.sql` enables pgvector and creates these conversation tables:

| Table | Columns | Purpose |
| --- | --- | --- |
| `conversation` | `conversation_id` (UUID primary key), `user_id` (required), `created_at` | One record per conversation. |
| `conversation_messages` | `message_id` (UUID primary key), `conversation_id` (foreign key), `role`, `content`, `created_at` | Ordered user and assistant messages belonging to a conversation. |

Message roles are constrained to `user` and `assistant`. Deleting a conversation cascades to its messages. Indexes support listing a user's conversations by creation time and loading a conversation's messages in order.

To stop the database while keeping its data, run `docker stop memory-rag-postgres`. Start it again by running the script. Removing the container does not remove the volume; remove the volume only when you intend to delete the local database data.

## Future implementation areas

- Define the LangGraph state and nodes for memory loading, retrieval, generation, and persistence.
- Choose document parsers, chunking settings, and Gemini embedding configuration.
- Add application tables and migrations for conversations, messages, documents, and embeddings.
- Configure credentials and runtime settings through environment variables.
