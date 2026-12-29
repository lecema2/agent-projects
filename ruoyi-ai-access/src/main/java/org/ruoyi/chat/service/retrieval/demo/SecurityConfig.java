package org.ruoyi.chat.service.retrieval.demo;

import jakarta.servlet.FilterChain;
import jakarta.servlet.ServletException;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.servlet.http.HttpServletResponse;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.List;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.HttpHeaders;
import org.springframework.security.authentication.UsernamePasswordAuthenticationToken;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.core.Authentication;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.security.core.context.SecurityContextHolder;
import org.springframework.security.web.SecurityFilterChain;
import org.springframework.security.web.authentication.UsernamePasswordAuthenticationFilter;
import org.springframework.web.filter.OncePerRequestFilter;

@Configuration
class SecurityConfig {
    record UserIdentity(long id) { }

    @Bean
    SecurityFilterChain security(HttpSecurity http,
          @Value("${knowledge.alice-token}") String alice,
          @Value("${knowledge.bob-token}") String bob) throws Exception {
        TokenFilter filter = new TokenFilter(alice, bob);
        return http
            .csrf(AbstractHttpConfigurer::disable)
            .httpBasic(AbstractHttpConfigurer::disable)
            .formLogin(AbstractHttpConfigurer::disable)
            .logout(AbstractHttpConfigurer::disable)
            .requestCache(AbstractHttpConfigurer::disable)
            .sessionManagement(s -> s.sessionCreationPolicy(SessionCreationPolicy.STATELESS))
            .exceptionHandling(e -> e.authenticationEntryPoint((req, res, ex) -> {
                res.setStatus(401);
                res.setContentType("application/json");
                res.getWriter().write("{\"error\":\"authentication_required\"}");
            }))
            .authorizeHttpRequests(a -> a.requestMatchers("/actuator/health").permitAll()
                .requestMatchers("/api/v1/**").authenticated().anyRequest().denyAll())
            .addFilterBefore(filter, UsernamePasswordAuthenticationFilter.class)
            .build();
    }

    static Long currentUser() {
        Authentication auth = SecurityContextHolder.getContext().getAuthentication();
        return auth != null && auth.isAuthenticated() && auth.getPrincipal() instanceof UserIdentity u
                ? u.id() : null;
    }

    static final class TokenFilter extends OncePerRequestFilter {
        private final byte[] aliceHash, bobHash;
        TokenFilter(String alice, String bob) {
            if (!validToken(alice) || !validToken(bob) || alice.equals(bob))
                throw new IllegalStateException("Set distinct ALICE_TOKEN and BOB_TOKEN (24-128 URL-safe characters)");
            aliceHash = digest(alice);
            bobHash = digest(bob);
        }

        private static boolean validToken(String s) {
            return s != null && s.matches("[A-Za-z0-9_-]{24,128}");
        }

        private static byte[] digest(String value) {
            try { return MessageDigest.getInstance("SHA-256").digest(value.getBytes(StandardCharsets.UTF_8)); }
            catch (NoSuchAlgorithmException e) { throw new IllegalStateException(e); }
        }

        @Override
        protected void doFilterInternal(HttpServletRequest req, HttpServletResponse res, FilterChain chain)
                throws IOException, ServletException {
            String value = req.getHeader(HttpHeaders.AUTHORIZATION);
            if (value != null && value.startsWith("Bearer ")) {
                String token = value.substring(7);
                if (validToken(token)) {
                    byte[] hash = digest(token);
                    boolean alice = MessageDigest.isEqual(aliceHash, hash);
                    boolean bob = MessageDigest.isEqual(bobHash, hash);
                    if (alice || bob) {
                        var context = SecurityContextHolder.createEmptyContext();
                        context.setAuthentication(UsernamePasswordAuthenticationToken.authenticated(
                            new UserIdentity(alice ? 1L : 2L), null, List.of(new SimpleGrantedAuthority("ROLE_USER"))));
                        SecurityContextHolder.setContext(context);
                    }
                }
            }
            chain.doFilter(req, res);
        }
    }
}
