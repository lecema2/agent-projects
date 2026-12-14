package org.ruoyi.chat.service.retrieval.access;

import java.util.LinkedHashMap;
import java.util.Map;
import java.util.Objects;
import java.util.concurrent.ConcurrentHashMap;
import java.util.function.Function;
import java.util.function.LongSupplier;

/**
 * Short-lived, version-scoped cache in front of the knowledge metadata lookup.
 * A revocation bumps the library version, which invalidates every cached entry
 * for that library immediately; otherwise entries expire after the TTL.
 */
public final class LibraryAccessCache {
    private record Entry(KnowledgeReadGuard.Library library, long version, long expiresAt) { }

    private final Function<Long, KnowledgeReadGuard.Library> loader;
    private final LongSupplier clock;
    private final long ttlMillis;
    private final int maxEntries;
    private final Map<Long, Long> versions = new ConcurrentHashMap<>();
    private final Map<Long, Entry> cache;

    public LibraryAccessCache(Function<Long, KnowledgeReadGuard.Library> loader, long ttlMillis, int maxEntries) {
        this(loader, System::currentTimeMillis, ttlMillis, maxEntries);
    }

    public LibraryAccessCache(Function<Long, KnowledgeReadGuard.Library> loader, LongSupplier clock,
                              long ttlMillis, int maxEntries) {
        this.loader = Objects.requireNonNull(loader);
        this.clock = Objects.requireNonNull(clock);
        this.ttlMillis = ttlMillis;
        this.maxEntries = Math.max(1, maxEntries);
        this.cache = new LinkedHashMap<>(16, 0.75f, true) {
            @Override
            protected boolean removeEldestEntry(Map.Entry<Long, Entry> eldest) {
                return size() > LibraryAccessCache.this.maxEntries;
            }
        };
    }

    /** Called when owner/share of a library changes. */
    public void invalidate(long knowledgeId) {
        versions.merge(knowledgeId, 1L, Long::sum);
    }

    public KnowledgeReadGuard.Library get(long knowledgeId) {
        long version = versions.getOrDefault(knowledgeId, 0L);
        synchronized (cache) {
            Entry hit = cache.get(knowledgeId);
            if (hit != null && hit.version() == version && clock.getAsLong() < hit.expiresAt()) {
                return hit.library();
            }
        }
        KnowledgeReadGuard.Library library = loader.apply(knowledgeId);
        synchronized (cache) {
            cache.put(knowledgeId, new Entry(library, version, clock.getAsLong() + ttlMillis));
        }
        return library;
    }
}
