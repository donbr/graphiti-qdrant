# Source and embedding scope

Generated declarations; no runtime data or collection contents are inspected.

## Download and extraction declarations

| Module | Declaration | Sources |
|---|---|---|
| [scripts/config.py](../../scripts/config.py) | SOURCES | Anthropic, Cursor, FastMCP, GoogleADK, LangChain, McpProtocol, OpenAI, Prefect, PydanticAI, Supabase, Temporal, Vue, Zep |
| [scripts/download_llms_raw.py](../../scripts/download_llms_raw.py) | SOURCES | Anthropic, Cursor, FastMCP, GoogleADK, LangChain, McpProtocol, OpenAI, Prefect, PydanticAI, Supabase, Temporal, Vue, Zep |
| [scripts/split_llms_pages.py](../../scripts/split_llms_pages.py) | SOURCES_WITH_URL | Anthropic, FastMCP, LangChain, McpProtocol, Prefect |
| [scripts/split_llms_pages.py](../../scripts/split_llms_pages.py) | SOURCES_HEADER_ONLY | GoogleADK, PydanticAI, Zep |
| [scripts/split_llms_pages.py](../../scripts/split_llms_pages.py) | SOURCES_MULTI_LEVEL | Temporal |

## Declaration differences

- Downloaded sources without an extraction strategy: Cursor, OpenAI, Supabase, Vue.
- Duplicated SOURCES dictionaries: scripts/config.py and scripts/download_llms_raw.py. Different or missing values: Supabase.

Differences describe source declarations, not proof of pipeline failure.

## Uploader and server inputs

| Module | Page input | Collection default | Embedding CLI choices | Module dimension constant |
|---|---|---|---|---|
| [mcp_server.py](../../mcp_server.py) | not declared | "llms-full-silver" | not declared | not declared |
| [platform_docs_fastembed_server.py](../../platform_docs_fastembed_server.py) | not declared | "platform-docs-fastembed" | not declared | not declared |
| [platform_docs_server.py](../../platform_docs_server.py) | not declared | "platform-docs" | not declared | not declared |
| [scripts/refresh_pipeline.py](../../scripts/refresh_pipeline.py) | not declared | "platform-docs" | ["openai", "fastembed"] | not declared |
| [scripts/run_pipeline.py](../../scripts/run_pipeline.py) | not declared | "platform-docs" | ["openai", "fastembed"] | not declared |
| [scripts/sync_to_qdrant.py](../../scripts/sync_to_qdrant.py) | DATA_DIR / 'interim' / 'pages' (unresolved) | "platform-docs" | ["openai", "fastembed"] | not declared |
| [scripts/upload_to_qdrant.py](../../scripts/upload_to_qdrant.py) | DATA_DIR / 'interim' / 'pages' (unresolved) | COLLECTION_NAME (= "llms-full-silver") | ["openai", "fastembed"] | 1536 |
| [scripts/upload_to_qdrant_fastembed.py](../../scripts/upload_to_qdrant_fastembed.py) | DATA_DIR / 'interim' / 'pages' (unresolved) | COLLECTION_NAME (= "platform-docs-fastembed") | not declared | 384 |
| [scripts/validate_qdrant.py](../../scripts/validate_qdrant.py) | not declared | "llms-full-silver" | not declared | not declared |

## Embedding constructor declarations

| Module / symbol | Constructor | Model | Dimensions argument | Module dimension constant |
|---|---|---|---|---|
| [mcp_server.py](../../mcp_server.py) / get_vector_store | langchain_openai.OpenAIEmbeddings | "text-embedding-3-small" | 1536 | not declared |
| [platform_docs_fastembed_server.py](../../platform_docs_fastembed_server.py) / get_vector_store | langchain_community.embeddings.FastEmbedEmbeddings | "BAAI/bge-small-en-v1.5" | not declared | not declared |
| [platform_docs_server.py](../../platform_docs_server.py) / get_vector_store | langchain_openai.OpenAIEmbeddings | "text-embedding-3-small" | 1536 | not declared |
| [scripts/assess_mcp_quality.py](../../scripts/assess_mcp_quality.py) / check_search_quality | langchain_openai.OpenAIEmbeddings | "text-embedding-3-small" | 1536 | not declared |
| [scripts/assess_mcp_quality.py](../../scripts/assess_mcp_quality.py) / check_search_quality | langchain_community.embeddings.FastEmbedEmbeddings | "BAAI/bge-small-en-v1.5" | not declared | not declared |
| [scripts/assess_mcp_quality.py](../../scripts/assess_mcp_quality.py) / check_cross_server_consistency | langchain_openai.OpenAIEmbeddings | "text-embedding-3-small" | 1536 | not declared |
| [scripts/assess_mcp_quality.py](../../scripts/assess_mcp_quality.py) / check_cross_server_consistency | langchain_community.embeddings.FastEmbedEmbeddings | "BAAI/bge-small-en-v1.5" | not declared | not declared |
| [scripts/embedding_config.py](../../scripts/embedding_config.py) / get_embeddings | langchain_openai.OpenAIEmbeddings | "text-embedding-3-small" | 1536 | not declared |
| [scripts/embedding_config.py](../../scripts/embedding_config.py) / get_embeddings | langchain_community.embeddings.FastEmbedEmbeddings | "BAAI/bge-small-en-v1.5" | not declared | not declared |
| [scripts/upload_to_qdrant_fastembed.py](../../scripts/upload_to_qdrant_fastembed.py) / get_fastembed_embeddings | langchain_community.embeddings.FastEmbedEmbeddings | "BAAI/bge-small-en-v1.5" | not declared | 384 |
| [scripts/validate_qdrant.py](../../scripts/validate_qdrant.py) / init_clients | langchain_openai.OpenAIEmbeddings | "text-embedding-3-small" | 1536 | not declared |

Constructor defaults and model dimensions are not inferred from library knowledge.
Module constants are separate evidence and are not assumed to govern every constructor.
