package org.ruoyi.chat.service.retrieval.demo;

import java.util.List;
import org.ruoyi.chat.service.retrieval.access.KnowledgeReadGuard;
import org.ruoyi.chat.service.retrieval.access.RetrievalCacheKey;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;
import static org.ruoyi.chat.service.retrieval.demo.Models.*;

@Service
public class KnowledgeService {
    private final KnowledgeRepository db;
    private final RetrievalRedisCache cache;
    KnowledgeService(KnowledgeRepository db, RetrievalRedisCache cache) { this.db=db; this.cache=cache; }

    static long principal() {
        Long user = SecurityConfig.currentUser();
        if(user==null || user<=0) throw new SecurityException("Knowledge access denied");
        return user;
    }
    static void owner(Library library, long user) {
        if(library==null || library.ownerId()!=user) throw new SecurityException("Knowledge access denied");
    }
    static void version(Library library, long revision) {
        if(library.revision()!=revision) throw new StaleRevisionException();
    }
    static void requireId(long id) {
        if(id<=0) throw new IllegalArgumentException("Invalid knowledge id");
    }
    static String text(String value,int max) {
        if(value==null || value.isBlank() || value.length()>max) throw new IllegalArgumentException("Invalid text");
        return value.strip();
    }
    static class StaleRevisionException extends RuntimeException { }

    @Transactional
    public WriteResult create(CreateLibrary command) {
        long user=principal();
        long id=db.create(user,text(command.title(),120));
        db.audit(id,user,"CREATE",1);
        return new WriteResult(id,null,1);
    }

    @Transactional
    public WriteResult add(long id, AddDocument command) {
        long user=principal();
        requireId(id);
        Library library=db.lock(id,true);
        owner(library,user); version(library,command.expectedRevision());
        long doc=db.addDocument(id,text(command.title(),160),text(command.content(),8000));
        bump(library,library.shared(),user,"DOCUMENT_ADD");
        return new WriteResult(id,doc,library.revision()+1);
    }

    @Transactional
    public WriteResult share(long id,ShareChange command) {
        long user=principal();
        requireId(id);
        Library library=db.lock(id,true);
        owner(library,user); version(library,command.expectedRevision());
        if(command.shared()==null) throw new IllegalArgumentException("Missing sharing state");
        if(library.shared()==command.shared()) return new WriteResult(id,null,library.revision());
        bump(library,command.shared(),user,command.shared()?"SHARE":"REVOKE");
        return new WriteResult(id,null,library.revision()+1);
    }

    private void bump(Library library, boolean shared,long user,String action) {
        if(db.updateRevision(library.id(),library.revision(),shared)!=1) throw new StaleRevisionException();
        db.audit(library.id(),user,action,library.revision()+1);
    }

    @Transactional
    public List<Audit> audit(long id) {
        long user=principal();
        requireId(id);
        Library library=db.lock(id,false);
        owner(library,user);
        return db.audits(id);
    }

    @Transactional
    public SearchResult search(long id,String query,int limit) {
        long user=principal();
        requireId(id);
        String q=text(query,160);
        if(limit<1 || limit>50) throw new IllegalArgumentException("limit must be 1–50");
        // Lock the authoritative DB row for the duration of retrieval. A simultaneous write
        // acquires FOR UPDATE; cache results are never consulted before authorization.
        Library library=db.lock(id,false);
        var guard=new KnowledgeReadGuard(SecurityConfig::currentUser,
            key -> library==null || key!=library.id() ? null :
                new KnowledgeReadGuard.Library(library.ownerId(),library.shared()?1L:0L));
        return guard.read(Long.toString(id), () -> {
            var typed=new RetrievalCacheKey(Long.toString(id),q,limit,"keyword-v1",null,null,null,
                false,null,null,null);
            String key=cache.key(id,library.revision(),user,typed);
            var hit=cache.get(key);
            if(hit.isPresent()) return new SearchResult(id,library.revision(),q,true,hit.get());
            List<Document> docs=db.search(id,q,limit);
            cache.put(key,docs);
            return new SearchResult(id,library.revision(),q,false,docs);
        });
    }
}
