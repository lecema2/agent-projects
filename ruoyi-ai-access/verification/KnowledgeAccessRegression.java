import org.ruoyi.chat.service.retrieval.access.*;
import java.util.*;
import java.util.concurrent.*;
import java.util.concurrent.atomic.*;

public class KnowledgeAccessRegression {
    static int passed;
    static void check(boolean ok) { if (!ok) throw new AssertionError(); }
    static void denied(Runnable r) { try { r.run(); } catch (SecurityException e) { return; } throw new AssertionError("allowed"); }
    static KnowledgeReadGuard guard(Long user, Long owner, Long share) {
        return new KnowledgeReadGuard(()->user, id->new KnowledgeReadGuard.Library(owner,share));
    }
    static void test(String name, Runnable r) { r.run(); passed++; System.out.println("PASS "+name); }
    static RetrievalCacheKey key(String v,String e,String host) {
        return new RetrievalCacheKey("1","policy",5,v,e,host,.5,false,null,null,null);
    }
    public static void main(String[] args) throws Exception {
        test("owner reads private knowledge",()->check(guard(1L,1L,0L).read("1",()->"ok").equals("ok")));
        test("authenticated user reads shared knowledge",()->check(guard(2L,1L,1L).read("1",()->true)));
        test("other owner denied before retrieval",()->denied(()->guard(2L,1L,0L).read("1",()->{throw new AssertionError("called store");})));
        test("anonymous denied without metadata lookup",()->denied(()->new KnowledgeReadGuard(()->null,id->{throw new AssertionError();}).read("1",()->true)));
        test("missing knowledge denied",()->denied(()->new KnowledgeReadGuard(()->1L,id->null).read("1",()->true)));
        test("invalid IDs rejected",()->{ for(String id:Arrays.asList(null,"0","01","x","9223372036854775808")) {
            try { guard(1L,1L,0L).read(id,()->true); throw new AssertionError(); } catch(IllegalArgumentException expected) { }
        }});
        test("missing owner and unknown share denied",()->denied(()->guard(2L,null,2L).read("1",()->true)));
        test("revocation blocks already warm cache",()->{
            AtomicReference<Long> share=new AtomicReference<>(1L); Map<String,String> cache=new HashMap<>();
            var g=new KnowledgeReadGuard(()->2L,id->new KnowledgeReadGuard.Library(1L,share.get()));
            check(g.read("1",()->cache.computeIfAbsent("1",x->"secret")).equals("secret"));
            share.set(0L); denied(()->g.read("1",()->cache.get("1")));
        });
        test("downstream failure preserved",()->{
            try { guard(1L,1L,0L).read("1",()->{throw new IllegalStateException("store unavailable");}); throw new AssertionError(); }
            catch(IllegalStateException expected) { check(expected.getMessage().equals("store unavailable")); }
        });
        test("concurrent principals stay isolated",()->{
            try(var pool=Executors.newFixedThreadPool(2)) {
                var a=pool.submit(()->guard(1L,1L,0L).read("1",()->"owner"));
                var b=pool.submit(()->{denied(()->guard(2L,1L,0L).read("1",()->"secret"));return true;});
                check(a.get().equals("owner")&&b.get());
            } catch(Exception e) { throw new RuntimeException(e); }
        });
        test("delimiter components cannot alias",()->check(!key("v|e","m","h").equals(key("v","e|m","h"))));
        test("provider host changes cache identity",()->check(!key("v","m","a").equals(key("v","m","b"))));
        test("equal requests reuse map entry",()->{var m=new HashMap<RetrievalCacheKey,String>();m.put(key("v","m","h"),"cached");check(m.get(key("v","m","h")).equals("cached"));});
        System.out.println("Java component regressions: "+passed+" passed");
    }
}
