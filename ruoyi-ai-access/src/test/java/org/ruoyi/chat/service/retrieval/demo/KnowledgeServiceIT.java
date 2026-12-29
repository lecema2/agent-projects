package org.ruoyi.chat.service.retrieval.demo;

import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.net.URI;
import java.net.URLEncoder;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.nio.charset.StandardCharsets;
import java.time.Duration;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.UUID;
import java.util.concurrent.Executors;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.boot.test.web.server.LocalServerPort;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.jdbc.core.JdbcTemplate;
import static org.junit.jupiter.api.Assertions.*;

// Run only against a disposable MySQL+Redis pair using -Pintegration verify.
@SpringBootTest(webEnvironment=SpringBootTest.WebEnvironment.RANDOM_PORT,
    properties={"knowledge.cache-prefix=knowledge-it"})
class KnowledgeServiceIT {
    @LocalServerPort int port;
    @Value("${knowledge.alice-token}") String alice;
    @Value("${knowledge.bob-token}") String bob;
    @Autowired ObjectMapper json;
    @Autowired JdbcTemplate jdbc;
    @Autowired StringRedisTemplate redis;
    final HttpClient http=HttpClient.newBuilder().connectTimeout(Duration.ofSeconds(3)).build();
    record Response(int status,JsonNode body){}
    Response call(String method,String path,String token,Object body) throws Exception {
        var request=HttpRequest.newBuilder(URI.create("http://127.0.0.1:"+port+path))
            .timeout(Duration.ofSeconds(8)).header("Accept","application/json");
        if(token!=null) request.header("Authorization","Bearer "+token);
        var publisher=body==null?HttpRequest.BodyPublishers.noBody():HttpRequest.BodyPublishers.ofString(json.writeValueAsString(body));
        if(body!=null) request.header("Content-Type","application/json");
        var res=http.send(request.method(method,publisher).build(),HttpResponse.BodyHandlers.ofString());
        return new Response(res.statusCode(),json.readTree(res.body()));
    }
    long create() throws Exception {
        var r=call("POST","/api/v1/libraries",alice,Map.of("title","IT-"+UUID.randomUUID()));
        assertEquals(201,r.status(),r.body().toString());
        return r.body().get("libraryId").asLong();
    }
    Response add(long id,long rev,String content,String token)throws Exception {
        return call("POST","/api/v1/libraries/"+id+"/documents",token,
            Map.of("title","Policy document","content",content,"expectedRevision",rev));
    }
    Response share(long id,long rev,boolean value,String token)throws Exception {
        return call("PATCH","/api/v1/libraries/"+id+"/sharing",token,Map.of("shared",value,"expectedRevision",rev));
    }
    Response query(long id,String q,String token)throws Exception {
        return call("GET","/api/v1/libraries/"+id+"/search?q="+URLEncoder.encode(q,StandardCharsets.UTF_8),token,null);
    }

    @Test void authenticationMissingAndWrongToken()throws Exception {
        assertEquals(401,query(1,"x",null).status());
        assertEquals(401,query(1,"x","x".repeat(32)).status());
    }
    @Test void ownerPrivateAndNonexistentAreIndistinguishable()throws Exception {
        long id=create();assertEquals(201,add(id,1,"private evidence",alice).status());
        assertEquals(200,query(id,"private",alice).status());
        var denied=query(id,"private",bob);var missing=query(Long.MAX_VALUE,"private",bob);
        assertEquals(404,denied.status());assertEquals(404,missing.status());assertEquals(denied.body(),missing.body());
    }
    @Test void shareCacheHitThenRevokeWithOldRedisEntryStillPresent()throws Exception {
        long id=create();assertEquals(201,add(id,1,"versioned secret",alice).status());
        assertEquals(200,share(id,2,true,alice).status());
        var first=query(id,"secret",bob);assertEquals(200,first.status());assertFalse(first.body().get("cacheHit").asBoolean());
        var second=query(id,"secret",bob);assertTrue(second.body().get("cacheHit").asBoolean());assertEquals(1,second.body().get("documents").size());
        Set<String> old=redis.keys("knowledge-it:v1:"+id+":3:2:*");assertNotNull(old);assertEquals(1,old.size());
        assertEquals(200,share(id,3,false,alice).status());
        assertTrue(Boolean.TRUE.equals(redis.hasKey(old.iterator().next())));
        assertEquals(404,query(id,"secret",bob).status());
        assertEquals(200,query(id,"secret",alice).status());
    }
    @Test void documentMutationChangesVersionAndCacheNamespace()throws Exception {
        long id=create();assertEquals(201,add(id,1,"topic alpha",alice).status());
        assertFalse(query(id,"topic",alice).body().get("cacheHit").asBoolean());
        assertTrue(query(id,"topic",alice).body().get("cacheHit").asBoolean());
        assertEquals(201,add(id,2,"topic beta",alice).status());
        var next=query(id,"topic",alice);assertEquals(3,next.body().get("revision").asLong());
        assertFalse(next.body().get("cacheHit").asBoolean());assertEquals(2,next.body().get("documents").size());
    }
    @Test void writerPermissionAndRevisionConflict()throws Exception {
        long id=create();
        assertEquals(404,add(id,1,"bad",bob).status());
        assertEquals(404,share(id,1,true,bob).status());
        assertEquals(201,add(id,1,"good",alice).status());
        assertEquals(409,share(id,1,true,alice).status());
        assertEquals(200,share(id,2,true,alice).status());
        assertEquals(404,add(id,3,"bad",bob).status());
    }
    @Test void wildcardSearchIsLiteralAndInjectionDoesNotBroaden()throws Exception {
        long id=create();
        assertEquals(201,add(id,1,"discount 10%_off",alice).status());
        assertEquals(201,add(id,2,"discount ordinary",alice).status());
        assertEquals(1,query(id,"%_",alice).body().get("documents").size());
        assertEquals(0,query(id,"%' OR 1=1 --",alice).body().get("documents").size());
    }
    @Test void concurrentWritesAtSameRevisionCommitExactlyOne()throws Exception {
        long id=create();
        try(var pool=Executors.newVirtualThreadPerTaskExecutor()) {
            var a=pool.submit(()->add(id,1,"concurrency-a",alice));
            var b=pool.submit(()->add(id,1,"concurrency-b",alice));
            assertEquals(List.of(201,409),List.of(a.get().status(),b.get().status()).stream().sorted().toList());
        }
        assertEquals(1,query(id,"concurrency",alice).body().get("documents").size());
        assertEquals(2,jdbc.queryForObject("SELECT COUNT(*) FROM knowledge_audit WHERE library_id=?",Integer.class,id));
    }
    @Test void auditPrivateAndNoopDoesNotIncrementVersion()throws Exception {
        long id=create();
        assertEquals(1,share(id,1,false,alice).body().get("revision").asLong());
        assertEquals(2,share(id,1,true,alice).body().get("revision").asLong());
        assertEquals(404,call("GET","/api/v1/libraries/"+id+"/audit",bob,null).status());
        var audit=call("GET","/api/v1/libraries/"+id+"/audit",alice,null);
        assertEquals(200,audit.status());assertEquals(2,audit.body().size());
    }
    @Test void transactionRollsBackDocumentAndRevisionOnAuditFailure()throws Exception {
        long id=create();
        // Test-only deliberately pre-insert a conflicting audit revision in disposable DB.
        jdbc.update("INSERT INTO knowledge_audit(library_id,actor_id,action,revision) VALUES (?,?,?,?)",id,1,"TEST_CONFLICT",2);
        try {
            assertEquals(503,add(id,1,"must rollback",alice).status());
            assertEquals(1L,jdbc.queryForObject("SELECT revision FROM knowledge_library WHERE id=?",Long.class,id));
            assertEquals(0,jdbc.queryForObject("SELECT COUNT(*) FROM knowledge_document WHERE library_id=?",Integer.class,id));
        } finally {
            jdbc.update("DELETE FROM knowledge_audit WHERE library_id=? AND action='TEST_CONFLICT'",id);
        }
        assertEquals(201,add(id,1,"retry succeeds",alice).status());
    }
    @Test void validationRejectsUnknownFieldsAndBadLimits()throws Exception {
        long id=create();
        assertEquals(400,call("POST","/api/v1/libraries",alice,Map.of("title","x","ownerId",2)).status());
        assertEquals(400,call("GET","/api/v1/libraries/"+id+"/search?q=x&limit=51",alice,null).status());
        assertEquals(400,query(id," ",alice).status());
    }
}
