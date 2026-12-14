import org.ruoyi.chat.service.retrieval.access.*;
import java.util.*;
import java.util.concurrent.atomic.*;
import java.util.function.*;

/** 本地基准：鉴权读的元数据查询次数与耗时（纯组件，无 Spring / 数据库）。 */
public class GuardBenchmark {
    static final int LIBS = 100;
    static final int OPS = 1_000_000;

    static Map<Long, KnowledgeReadGuard.Library> metadata() {
        Map<Long, KnowledgeReadGuard.Library> m = new HashMap<>();
        for (long i = 1; i <= LIBS; i++) m.put(i, new KnowledgeReadGuard.Library(i, 1L));
        return m;
    }

    static long run(boolean cached) {
        var data = metadata();
        var calls = new AtomicLong();
        Function<Long, KnowledgeReadGuard.Library> loader = id -> { calls.incrementAndGet(); return data.get(id); };
        final Function<Long, KnowledgeReadGuard.Library> lookup;
        if (cached) {
            var cache = new LibraryAccessCache(loader, 30_000, 512);
            lookup = cache::get;
        } else {
            lookup = loader;
        }
        var guard = new KnowledgeReadGuard(() -> 1L, lookup);
        long t0 = System.nanoTime();
        long sum = 0;
        for (int i = 0; i < OPS; i++) {
            long id = (i % LIBS) + 1;
            sum += guard.read(Long.toString(id), () -> 1).longValue();
        }
        long ns = System.nanoTime() - t0;
        String label = cached ? "cached" : "no-cache";
        System.out.printf("%s: %d ops in %.0f ms (%.2f us/op), metadata lookups=%d%n",
                label, OPS, ns / 1e6, ns / 1e3 / OPS, calls.get());
        return sum;
    }

    public static void main(String[] args) {
        run(false);
        run(true);
    }
}
