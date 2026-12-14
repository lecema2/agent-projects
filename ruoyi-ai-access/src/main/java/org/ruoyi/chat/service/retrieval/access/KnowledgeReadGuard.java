package org.ruoyi.chat.service.retrieval.access;

import java.util.Objects;
import java.util.function.Function;
import java.util.function.Supplier;

/** Read authorization runs before every action, including cache hits. */
public final class KnowledgeReadGuard {
    public record Library(Long ownerId, Long share) { }
    private final Supplier<Long> principal;
    private final Function<Long, Library> libraries;

    public KnowledgeReadGuard(Supplier<Long> principal, Function<Long, Library> libraries) {
        this.principal = Objects.requireNonNull(principal);
        this.libraries = Objects.requireNonNull(libraries);
    }

    public <T> T read(String knowledgeId, Supplier<T> action) {
        Long user = principal.get();
        if (user == null || user <= 0) throw new SecurityException("Knowledge access denied");
        if (knowledgeId == null || !knowledgeId.matches("[1-9][0-9]{0,18}"))
            throw new IllegalArgumentException("Invalid knowledge ID");
        final long id;
        try { id = Long.parseLong(knowledgeId); }
        catch (NumberFormatException ex) { throw new IllegalArgumentException("Invalid knowledge ID"); }
        Library library = libraries.apply(id);
        // The same error covers missing and private libraries to avoid disclosing existence.
        if (library == null || !(Objects.equals(user, library.ownerId()) || Long.valueOf(1).equals(library.share())))
            throw new SecurityException("Knowledge access denied");
        return action.get();
    }
}
