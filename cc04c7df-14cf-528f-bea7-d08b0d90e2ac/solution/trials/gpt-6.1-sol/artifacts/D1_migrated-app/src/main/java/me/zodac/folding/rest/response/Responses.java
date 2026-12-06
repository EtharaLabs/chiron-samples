package me.zodac.folding.rest.response;

import static me.zodac.folding.rest.util.RestUtilConstants.GSON;
import java.util.Collection;
import org.springframework.http.ResponseEntity;
import org.springframework.web.context.request.ServletWebRequest;
import org.springframework.web.util.UriComponentsBuilder;

/** HTTP responses shared by the MVC controllers. */
public final class Responses {
    private Responses() {}
    public static ResponseEntity<String> ok() { return ResponseEntity.ok().build(); }
    public static ResponseEntity<String> ok(Object entity) { return okBuilder(entity).body(GSON.toJson(entity)); }
    public static ResponseEntity<String> ok(Object entity, UriComponentsBuilder location) { return ok(entity); }
    private static ResponseEntity.BodyBuilder okBuilder(Object entity) {
        ResponseEntity.BodyBuilder builder = ResponseEntity.ok();
        if (entity instanceof Collection<?>) builder.header("X-Total-Count", String.valueOf(((Collection<?>)entity).size()));
        return builder;
    }
    public static ResponseEntity<String> cachedOk(Object entity, ServletWebRequest request, int seconds) {
        int hash = entity instanceof Collection<?> ? ((Collection<?>)entity).stream().mapToInt(Object::hashCode).sum() : entity.hashCode();
        String tag = "\"" + hash + "\"";
        String match = request.getHeader("If-Match");
        String none = request.getHeader("If-None-Match");
        ResponseEntity.BodyBuilder builder;
        if (match != null && !matches(match, tag, false)) builder = ResponseEntity.status(412).eTag(tag);
        else if (none != null && matches(none, tag, true)) builder = ResponseEntity.status(304).eTag(tag);
        else return okBuilder(entity).eTag(tag).header("Cache-Control", "no-transform, max-age="+seconds).body(GSON.toJson(entity));
        return builder.header("Cache-Control", "no-transform, max-age="+seconds).build();
    }
    private static boolean matches(String list, String tag, boolean weak) {
        for (String item : list.split(",")) {
            item = item.trim();
            if (weak && item.startsWith("W/")) item = item.substring(2);
            if (item.equals("*") || item.equals(tag)) return true;
        }
        return false;
    }
    public static ResponseEntity<String> created(Object entity, UriComponentsBuilder location) {
        return ResponseEntity.created(location.build().toUri()).body(GSON.toJson(entity));
    }
    public static ResponseEntity<String> badRequest(String message) { return badRequest((Object)ErrorResponse.create(message)); }
    public static ResponseEntity<String> badRequest(Object entity) { return ResponseEntity.badRequest().body(GSON.toJson(entity)); }
    public static ResponseEntity<String> nullRequest() { return badRequest("Payload is null"); }
    public static ResponseEntity<String> unauthorized() { return ResponseEntity.status(401).build(); }
    public static ResponseEntity<String> forbidden() { return ResponseEntity.status(403).build(); }
    public static ResponseEntity<String> notFound() { return ResponseEntity.status(404).build(); }
    public static ResponseEntity<String> conflict(Object entity) { return ResponseEntity.status(409).body(GSON.toJson(entity)); }
    public static ResponseEntity<String> serverError() { return ResponseEntity.status(500).build(); }
    public static ResponseEntity<String> serviceUnavailable() { return ResponseEntity.status(503).build(); }
}
