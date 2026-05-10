def retrieve_context(
    query_embedding,
    index,
    chunks,
    top_k=3
):

    distances, indices = index.search(
        query_embedding,
        top_k
    )

    results = []

    for idx in indices[0]:
        results.append(chunks[idx])

    return results
