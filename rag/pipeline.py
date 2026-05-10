"""Uploaded-file RAG pipeline.

This module converts uploaded CSV/PDF files into retrievable chunks, performs
local vector search, and sends the retrieved context to Gemini for grounded
answers.
"""

import os

import fitz
import google.generativeai as genai

from rag.embedding import generate_embeddings
from rag.retriever import retrieve_context
from rag.vector_store import create_vector_store


GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-2.5-flash")


def chunk_text(text, chunk_size=900, overlap=120):
    chunks = []
    start = 0

    while start < len(text):
        end = start + chunk_size
        chunks.append(text[start:end])
        start = end - overlap

    return chunks


def dataframe_to_chunks(file_name, df):
    chunks = [
        (
            f"Source file: {file_name}\n"
            f"Columns: {', '.join(str(column) for column in df.columns)}\n"
            "This file contains service-cost rate card data."
        )
    ]

    for row_number, (_, row) in enumerate(df.iterrows(), start=1):
        row_values = "\n".join(
            f"{column}: {row[column]}"
            for column in df.columns
        )
        chunks.append(
            f"Source file: {file_name}\n"
            f"Row number: {row_number}\n"
            f"{row_values}"
        )

    return chunks


def pdf_to_chunks(file_name, file_bytes):
    document = fitz.open(stream=file_bytes, filetype="pdf")
    chunks = []

    for page_number, page in enumerate(document, start=1):
        text = page.get_text().strip()

        for chunk in chunk_text(text):
            chunks.append(
                f"Source file: {file_name}\n"
                f"Page number: {page_number}\n"
                f"{chunk}"
            )

    document.close()

    return chunks


def retrieve_uploaded_context(question, chunks, top_k=5):
    if not chunks:
        return []

    index = create_vector_store(generate_embeddings(chunks))
    query_embedding = generate_embeddings([question])
    safe_top_k = min(top_k, len(chunks))

    return retrieve_context(query_embedding, index, chunks, top_k=safe_top_k)


def build_gemini_rag_answer(question, context_chunks, quantity, structured_answer=None):
    if not context_chunks:
        return "I could not retrieve relevant context from the uploaded files for that question."

    api_key = os.getenv("GOOGLE_API_KEY")

    if not api_key:
        return (
            "I found relevant uploaded-file context, but Gemini is not configured. "
            "Add GOOGLE_API_KEY in .env to generate RAG answers from retrieved context."
        )

    genai.configure(api_key=api_key)
    model_name = os.getenv("GEMINI_MODEL", GEMINI_MODEL)
    model = genai.GenerativeModel(model_name)
    structured_context = structured_answer or "No deterministic calculation was required."
    retrieved_context = "\n\n---\n\n".join(context_chunks)
    prompt = f"""
You are a service-costing RAG assistant.
Answer only from the retrieved context and deterministic calculation context below.
If the answer is not supported by the context, say what is missing.
Be concise and mention the factors, files, rows, or categories used when relevant.

Question:
{question}

Selected quantity:
{quantity}

Deterministic calculation context:
{structured_context}

Retrieved context:
{retrieved_context}
"""

    try:
        response = model.generate_content(prompt)
    except Exception as error:
        return (
            f"Gemini model `{model_name}` is not available for this API key or endpoint. "
            "Set GEMINI_MODEL=gemini-2.5-flash in .env, restart Streamlit, and try again. "
            f"Original error: {error}"
        )

    return response.text
