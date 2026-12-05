"""
Embedding configuration for Qdrant upload.

This module provides the embedding model configuration using OpenAI's text-embedding-3-small.
"""

from langchain_openai import OpenAIEmbeddings
import os
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


def get_embeddings(model_type: str = "openai"):
    """
    Initialize embedding model (OpenAI or FastEmbed).

    Args:
        model_type: Type of embedding model ("openai" or "fastembed")

    Returns:
        Embedding model instance (OpenAIEmbeddings or FastEmbedEmbeddings)

    Raises:
        ValueError: If OPENAI_API_KEY is not set (for OpenAI) or invalid model_type
    """
    if model_type == "openai":
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError(
                "OPENAI_API_KEY not found in environment variables. "
                "Please add it to your .env file."
            )

        from langchain_openai import OpenAIEmbeddings
        return OpenAIEmbeddings(
            model="text-embedding-3-small",
            openai_api_key=api_key,
            dimensions=1536,  # Default dimension for text-embedding-3-small
        )
    elif model_type == "fastembed":
        from langchain_community.embeddings import FastEmbedEmbeddings
        return FastEmbedEmbeddings(
            model_name="BAAI/bge-small-en-v1.5",  # 384 dimensions
        )
    else:
        raise ValueError(f"Invalid model_type: {model_type}. Must be 'openai' or 'fastembed'")


if __name__ == "__main__":
    # Test embedding configuration
    print("Testing embedding configuration...")
    try:
        embeddings = get_embeddings()

        # Test with a sample query
        test_text = "This is a test document."
        print(f"Embedding test text: '{test_text}'")

        vector = embeddings.embed_query(test_text)
        print(f"✓ Embedding successful!")
        print(f"  Vector dimension: {len(vector)}")
        print(f"  First 5 values: {vector[:5]}")

    except Exception as e:
        print(f"✗ Error: {e}")
