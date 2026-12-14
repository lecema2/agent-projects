import org.ruoyi.chat.service.retrieval.access.*;
import java.util.concurrent.atomic.*;
import java.util.function.*;

public class LibraryCacheRegression {
    static int passed;
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static void test(String name, Runnable r) { r.run(); passed++; System.out.println("PASS " + name); }
    static void denied(Runnable r) { try { r.run(); } catch (SecurityException e) { return; } throw new AssertionError("allowed"); }

    static final class Loader implements Function<Long, KnowledgeReadGuard.Library> {
        final AtomicInteger calls = new AtomicInteger();
        volatile KnowledgeReadGuard.Library library = new KnowledgeReadGuard.Library(1L, 0L);
        public KnowledgeReadGuard.Library apply(Long id) { calls.incrementAndGet(); return library; }
    }

    public static void main(String[] args) {
        test("cache hit avoids metadata lookup", () -> {
            Loader loader = new Loader();
            LibraryAccessCache cache = new LibraryAccessCache(loader, 30_000, 128);
            cache.get(7L); cache.get(7L); cache.get(7L);
            check(loader.calls.get() == 1);
        });

        test("revocation invalidates cached library", () -> {
            Loader loader = new Loader();
            LibraryAccessCache cache = new LibraryAccessCache(loader, 30_000, 128);
            check(cache.get(7L).share() == 0L);
            loader.library = new KnowledgeReadGuard.Library(1L, 1L);
            cache.invalidate(7L);
            check(cache.get(7L).share() == 1L);
            check(loader.calls.get() == 2);
        });

        test("ttl expiry reloads", () -> {
            AtomicLong now = new AtomicLong(0);
            Loader loader = new Loader();
            LibraryAccessCache cache = new LibraryAccessCache(loader, now::get, 1_000, 8);
            cache.get(7L);
            now.set(999);
            cache.get(7L);
            check(loader.calls.get() == 1);
            now.set(1_000);
            cache.get(7L);
            check(loader.calls.get() == 2);
        });

        test("entry count is bounded", () -> {
            Loader loader = new Loader();
            LibraryAccessCache cache = new LibraryAccessCache(loader, 30_000, 4);
            for (long id = 1; id <= 100; id++) cache.get(id);
            check(loader.calls.get() == 100);
            cache.get(100L);
            check(loader.calls.get() == 100);
        });

        test("invalidated library is re-read on next access", () -> {
            Loader loader = new Loader();
            LibraryAccessCache cache = new LibraryAccessCache(loader, 30_000, 8);
            cache.get(1L); cache.get(2L);
            cache.invalidate(1L);
            cache.get(1L); cache.get(2L);
            check(loader.calls.get() == 3);
        });

        test("guard with cache denies after revocation until version bump", () -> {
            Loader loader = new Loader();
            LibraryAccessCache cache = new LibraryAccessCache(loader, 30_000, 8);
            KnowledgeReadGuard guard = new KnowledgeReadGuard(() -> 2L, cache::get);
            denied(() -> guard.read("7", () -> "secret"));
            loader.library = new KnowledgeReadGuard.Library(1L, 1L);
            denied(() -> guard.read("7", () -> "secret"));
            cache.invalidate(7L);
            check(guard.read("7", () -> "ok").equals("ok"));
        });

        System.out.println("Library cache regressions: " + passed + " passed");
    }
}
