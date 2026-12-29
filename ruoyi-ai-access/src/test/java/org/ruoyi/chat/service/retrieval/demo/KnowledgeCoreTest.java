package org.ruoyi.chat.service.retrieval.demo;

import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.List;
import java.util.Optional;
import org.junit.jupiter.api.AfterEach;
import org.junit.jupiter.api.Test;
import org.ruoyi.chat.service.retrieval.access.RetrievalCacheKey;
import org.springframework.dao.DataAccessResourceFailureException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.data.redis.core.ValueOperations;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import static org.junit.jupiter.api.Assertions.*;
import static org.mockito.Mockito.*;
import static org.ruoyi.chat.service.retrieval.demo.Models.*;

class KnowledgeCoreTest {
    @AfterEach void clear(){SecurityContextHolder.clearContext();}
    static void user(long id){
        var ctx=SecurityContextHolder.createEmptyContext();
        ctx.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(new SecurityConfig.UserIdentity(id),null,
            List.of(new SimpleGrantedAuthority("ROLE_USER"))));
        SecurityContextHolder.setContext(ctx);
    }
    @Test void internalAnonymousServiceCallFailsBeforeDb(){
        var db=mock(KnowledgeRepository.class); var cache=mock(RetrievalRedisCache.class);
        var service=new KnowledgeService(db,cache);
        assertThrows(SecurityException.class,()->service.search(1,"policy",10));
        verifyNoInteractions(db,cache);
    }
    @Test void privateLibraryNeverTouchesCache(){
        user(2);
        var db=mock(KnowledgeRepository.class); var cache=mock(RetrievalRedisCache.class);
        when(db.lock(1,false)).thenReturn(new Library(1,1,"Private",false,1));
        assertThrows(SecurityException.class,()->new KnowledgeService(db,cache).search(1,"policy",10));
        verifyNoInteractions(cache);
    }
    @Test void missingLibraryNeverTouchesCache(){
        user(1);
        var db=mock(KnowledgeRepository.class); var cache=mock(RetrievalRedisCache.class);
        assertThrows(SecurityException.class,()->new KnowledgeService(db,cache).search(100,"policy",10));
        verifyNoInteractions(cache);
    }
    @Test void ownerCanUseCachedResultWithoutDocumentQuery(){
        user(1);
        var db=mock(KnowledgeRepository.class); var cache=mock(RetrievalRedisCache.class);
        when(db.lock(7,false)).thenReturn(new Library(7,1,"Private",false,2));
        when(cache.key(eq(7L),eq(2L),eq(1L),any())).thenReturn("key");
        when(cache.get("key")).thenReturn(Optional.of(List.of(new Document(3,"Title","Content"))));
        assertTrue(new KnowledgeService(db,cache).search(7,"policy",10).cacheHit());
        verify(db,never()).search(anyLong(),anyString(),anyInt());
    }
    @Test void unavailableCacheUsesDb(){
        var redis=mock(StringRedisTemplate.class);
        @SuppressWarnings("unchecked") var ops=(ValueOperations<String,String>) mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(ops);
        when(ops.get(anyString())).thenThrow(new DataAccessResourceFailureException("offline"));
        doThrow(new DataAccessResourceFailureException("offline")).when(ops).set(anyString(),anyString(),any(java.time.Duration.class));
        var cache=new RetrievalRedisCache(redis,new ObjectMapper(),"test");
        user(1);var db=mock(KnowledgeRepository.class);
        when(db.lock(1,false)).thenReturn(new Library(1,1,"A",false,2));
        when(db.search(1,"policy",10)).thenReturn(List.of(new Document(2,"policy","evidence")));
        var result=new KnowledgeService(db,cache).search(1,"policy",10);
        assertFalse(result.cacheHit()); assertEquals(1,result.documents().size());
    }
    @Test void corruptRedisValueIsCacheMiss(){
        var redis=mock(StringRedisTemplate.class);
        @SuppressWarnings("unchecked") var ops=(ValueOperations<String,String>) mock(ValueOperations.class);
        when(redis.opsForValue()).thenReturn(ops);when(ops.get("key")).thenReturn("not-json","null","[null]");
        var c=new RetrievalRedisCache(redis,new ObjectMapper(),"test");
        assertTrue(c.get("key").isEmpty());assertTrue(c.get("key").isEmpty());assertTrue(c.get("key").isEmpty());
    }
    @Test void keySeparatesPrincipalVersionAndQuery(){
        var cache=new RetrievalRedisCache(mock(StringRedisTemplate.class),new ObjectMapper(),"test");
        var key=new RetrievalCacheKey("9","a|b",5,"keyword",null,null,null,false,null,null,null);
        var other=new RetrievalCacheKey("9","a",5,"keyword|b",null,null,null,false,null,null,null);
        assertEquals(cache.key(9,1,1,key),cache.key(9,1,1,key));
        assertNotEquals(cache.key(9,1,1,key),cache.key(9,1,2,key));
        assertNotEquals(cache.key(9,1,1,key),cache.key(9,2,1,key));
        assertNotEquals(cache.key(9,1,1,key),cache.key(9,1,1,other));
    }
    @Test void staleWriteDoesNotCreateDocument(){
        user(1);var db=mock(KnowledgeRepository.class);
        when(db.lock(9,true)).thenReturn(new Library(9,1,"A",false,2));
        assertThrows(KnowledgeService.StaleRevisionException.class,
            ()->new KnowledgeService(db,mock(RetrievalRedisCache.class)).add(9,new AddDocument("A","B",1)));
        verify(db,never()).addDocument(anyLong(),anyString(),anyString());
    }
    @Test void sharingNoopDoesNotWriteOrAudit(){
        user(1);var db=mock(KnowledgeRepository.class);
        when(db.lock(9,true)).thenReturn(new Library(9,1,"A",true,2));
        var result=new KnowledgeService(db,mock(RetrievalRedisCache.class)).share(9,new ShareChange(true,2));
        assertEquals(2,result.revision());verify(db).lock(9,true);verifyNoMoreInteractions(db);
    }
    @Test void literalSearchEscapesSqlWildcards(){
        assertEquals("%a!%!_!!b%",KnowledgeRepository.literalLike("a%_!b"));
    }
    @Test void rejectsDefaultOrDuplicateTokens(){
        assertThrows(IllegalStateException.class,()->new SecurityConfig.TokenFilter("short","short"));
        assertThrows(IllegalStateException.class,()->new SecurityConfig.TokenFilter("a".repeat(32),"a".repeat(32)));
    }
}
