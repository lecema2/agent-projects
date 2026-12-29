package org.ruoyi.chat.service.retrieval.demo;

import java.sql.Statement;
import java.util.List;
import java.util.Objects;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.jdbc.support.GeneratedKeyHolder;
import org.springframework.stereotype.Repository;
import static org.ruoyi.chat.service.retrieval.demo.Models.*;

@Repository
class KnowledgeRepository {
    private final JdbcTemplate jdbc;
    KnowledgeRepository(JdbcTemplate jdbc) { this.jdbc = jdbc; }

    Library lock(long id, boolean write) {
        // The suffix is selected by code, not by a request argument.
        String sql = "SELECT id,owner_id,title,shared,revision FROM knowledge_library WHERE id=? "
            + (write ? "FOR UPDATE" : "FOR SHARE");
        return jdbc.query(sql, (rs, n) -> new Library(rs.getLong("id"),rs.getLong("owner_id"),
            rs.getString("title"),rs.getBoolean("shared"),rs.getLong("revision")), id)
            .stream().findFirst().orElse(null);
    }

    long create(long owner, String title) {
        var keys = new GeneratedKeyHolder();
        jdbc.update(c -> {
            var ps = c.prepareStatement("INSERT INTO knowledge_library(owner_id,title) VALUES (?,?)", Statement.RETURN_GENERATED_KEYS);
            ps.setLong(1,owner); ps.setString(2,title); return ps;
        },keys);
        return Objects.requireNonNull(keys.getKey()).longValue();
    }

    long addDocument(long libraryId, String title, String content) {
        var keys = new GeneratedKeyHolder();
        jdbc.update(c -> {
            var ps = c.prepareStatement("INSERT INTO knowledge_document(library_id,title,content) VALUES (?,?,?)", Statement.RETURN_GENERATED_KEYS);
            ps.setLong(1,libraryId); ps.setString(2,title); ps.setString(3,content); return ps;
        }, keys);
        return Objects.requireNonNull(keys.getKey()).longValue();
    }

    int updateRevision(long id, long revision, boolean shared) {
        return jdbc.update("UPDATE knowledge_library SET revision=revision+1,shared=? WHERE id=? AND revision=?",
                shared,id,revision);
    }

    void audit(long library, long user, String action, long revision) {
        jdbc.update("INSERT INTO knowledge_audit(library_id,actor_id,action,revision) VALUES (?,?,?,?)",
                library,user,action,revision);
    }

    List<Audit> audits(long id) {
        return jdbc.query("SELECT id,actor_id,action,revision FROM knowledge_audit WHERE library_id=? ORDER BY id DESC LIMIT 100",
            (rs,n) -> new Audit(rs.getLong("id"),rs.getLong("actor_id"),rs.getString("action"),rs.getLong("revision")),id);
    }

    static String literalLike(String value) {
        return "%" + value.replace("!","!!").replace("%","!%").replace("_","!_") + "%";
    }

    List<Document> search(long id, String query, int limit) {
        String pattern = literalLike(query);
        return jdbc.query("""
            SELECT id,title,content FROM knowledge_document
            WHERE library_id=? AND (title LIKE ? ESCAPE '!' OR content LIKE ? ESCAPE '!')
            ORDER BY id DESC LIMIT ?
            """, (rs,n) -> new Document(rs.getLong("id"),rs.getString("title"),rs.getString("content")),
                id,pattern,pattern,limit);
    }
}
