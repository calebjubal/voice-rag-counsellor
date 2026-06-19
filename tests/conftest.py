"""Shared test setup.

Load credentials from .env.local so tests can reach LiveKit Inference (for the
judge LLM) and OpenAI (for knowledge base embeddings), mirroring how the agent
loads them at runtime.
"""

from dotenv import load_dotenv

load_dotenv(".env.local")
