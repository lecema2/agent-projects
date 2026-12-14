package org.ruoyi.chat.service.retrieval.access;

/** Typed components cannot collide through user-controlled delimiter characters. */
public record RetrievalCacheKey(
    String kid, String query, Integer maxResults, String vectorModel,
    String embeddingModel, String baseUrl, Double similarityThreshold,
    Boolean rerank, String rerankModel, Integer rerankTopN, Double rerankThreshold
) { }
