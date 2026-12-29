package org.ruoyi.chat.service.retrieval.demo;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Positive;
import jakarta.validation.constraints.Size;
import java.util.List;

public final class Models {
    private Models() { }
    public record Library(long id, long ownerId, String title, boolean shared, long revision) { }
    public record Document(long id, String title, String content) { }
    public record Audit(long id, long actorId, String action, long revision) { }
    public record CreateLibrary(@NotBlank @Size(max=120) String title) { }
    public record AddDocument(@NotBlank @Size(max=160) String title,
            @NotBlank @Size(max=8000) String content, @Positive long expectedRevision) { }
    public record ShareChange(@NotNull Boolean shared, @Positive long expectedRevision) { }
    public record WriteResult(long libraryId, Long documentId, long revision) { }
    public record SearchResult(long libraryId, long revision, String query, boolean cacheHit, List<Document> documents) { }
}
