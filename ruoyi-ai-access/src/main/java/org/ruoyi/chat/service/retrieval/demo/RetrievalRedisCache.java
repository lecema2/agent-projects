package org.ruoyi.chat.service.retrieval.demo;

import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.core.type.TypeReference;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.time.Duration;
import java.util.HexFormat;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.ThreadLocalRandom;
import org.ruoyi.chat.service.retrieval.access.RetrievalCacheKey;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.dao.DataAccessException;
import org.springframework.data.redis.core.StringRedisTemplate;
import org.springframework.stereotype.Component;
import static org.ruoyi.chat.service.retrieval.demo.Models.Document;

@Component
class RetrievalRedisCache {
    private final StringRedisTemplate redis;
    private final ObjectMapper json;
    private final String prefix;
    RetrievalRedisCache(StringRedisTemplate redis, ObjectMapper json,
                        @Value("${knowledge.cache-prefix}") String prefix) {
        if (prefix == null || !prefix.matches("[a-zA-Z0-9:_-]{1,80}")) throw new IllegalArgumentException("Invalid cache prefix");
        this.redis=redis; this.json=json; this.prefix=prefix;
    }
    String key(long libraryId, long revision, long userId, RetrievalCacheKey request) {
        try {
            String hash=HexFormat.of().formatHex(MessageDigest.getInstance("SHA-256").digest(json.writeValueAsBytes(request)));
            return prefix + ":v1:" + libraryId + ":" + revision + ":" + userId + ":" + hash;
        } catch (JsonProcessingException | NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
    }
    Optional<List<Document>> get(String key) {
        try {
            String value=redis.opsForValue().get(key);
            if(value==null) return Optional.empty();
            List<Document> result=json.readValue(value,new TypeReference<List<Document>>() {});
            if(result==null || result.size()>50 || result.stream().anyMatch(d -> d==null || d.id()<=0 || d.title()==null || d.content()==null))
                return Optional.empty();
            return Optional.of(result);
        } catch (DataAccessException | JsonProcessingException e) { return Optional.empty(); }
    }
    void put(String key,List<Document> docs) {
        try {
            redis.opsForValue().set(key,json.writeValueAsString(docs),
                Duration.ofSeconds(30 + ThreadLocalRandom.current().nextInt(10)));
        } catch (DataAccessException | JsonProcessingException ignored) { /* DB already provided the result. */ }
    }
}
