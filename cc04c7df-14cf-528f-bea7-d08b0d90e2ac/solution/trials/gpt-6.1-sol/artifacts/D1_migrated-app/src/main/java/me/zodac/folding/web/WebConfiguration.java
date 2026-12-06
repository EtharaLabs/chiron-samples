package me.zodac.folding.web;
import java.util.*;
import javax.servlet.http.*;
import org.springframework.context.annotation.*;
import org.springframework.web.servlet.*;
import org.springframework.web.method.HandlerMethod;
import org.springframework.http.converter.*;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;
import com.fasterxml.jackson.databind.*;
import me.zodac.folding.service.api.FoldingStatsCore;
import me.zodac.folding.api.util.*;
import me.zodac.folding.api.state.*;
import me.zodac.folding.state.SystemStateManager;
@Configuration
public class WebConfiguration implements org.springframework.web.servlet.config.annotation.WebMvcConfigurer {
    @Bean public org.springframework.boot.web.server.WebServerFactoryCustomizer<org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory> server() {
        return factory -> {
            factory.addContextCustomizers(context -> context.setIgnoreAnnotations(true));
            factory.addConnectorCustomizers(connector -> {
                connector.setProperty("relaxedPathChars", "<>[\\]^`{|}");
                connector.setProperty("relaxedQueryChars", "<>[\\]^`{|}");
                connector.setProperty("encodedSolidusHandling", "decode");
            });
        };
    }
    @Bean public org.springframework.beans.factory.SmartInitializingSingleton bodyMediaMatching(org.springframework.web.servlet.mvc.method.annotation.RequestMappingHandlerMapping mappings) {
        return () -> mappings.getHandlerMethods().keySet().forEach(mapping -> {
            if (!mapping.getConsumesCondition().isEmpty()) mapping.getConsumesCondition().setBodyRequired(true);
        });
    }
    private final FoldingStatsCore core;
    public WebConfiguration(@Lazy FoldingStatsCore core) { this.core=core; }
    @Override public void addInterceptors(org.springframework.web.servlet.config.annotation.InterceptorRegistry registry) {
        registry.addInterceptor(new HandlerInterceptor() {
            @Override public boolean preHandle(HttpServletRequest request, HttpServletResponse response, Object handler) {
                if (!(handler instanceof HandlerMethod)) return true;
                HandlerMethod method=(HandlerMethod)handler;
                if ((method.hasMethodAnnotation(ReadRequired.class) && SystemStateManager.current().isReadBlocked()) ||
                    (method.hasMethodAnnotation(WriteRequired.class) && SystemStateManager.current().isWriteBlocked())) {
                    response.setStatus(503); return false;
                }
                RequiredRoles roles=method.getMethodAnnotation(RequiredRoles.class);
                if (roles==null) return true;
                try {
                    String auth=request.getHeader("Authorization");
                    if (EncodingUtils.isInvalidBasicAuthentication(auth)) { response.setStatus(401); return false; }
                    Map<String,String> credentials=EncodingUtils.decodeBasicAuthentication(auth);
                    var result=core.authenticateSystemUser(credentials.get(EncodingUtils.DECODED_USERNAME_KEY),credentials.get(EncodingUtils.DECODED_PASSWORD_KEY));
                    if (!result.isUserExists() || !result.isPasswordMatch()) { response.setStatus(401); return false; }
                    boolean allowed=result.getUserRoles().stream().anyMatch(r -> Arrays.stream(roles.value()).anyMatch(r::equalsIgnoreCase));
                    if (!allowed) { response.setStatus(403); return false; }
                } catch (Exception ignored) { }
                return true;
            }
        });
    }
    @Override public void extendMessageConverters(List<HttpMessageConverter<?>> converters) {
        for (HttpMessageConverter<?> converter:converters) {
            if (converter instanceof StringHttpMessageConverter) ((StringHttpMessageConverter)converter).setDefaultCharset(java.nio.charset.StandardCharsets.UTF_8);
            if (converter instanceof MappingJackson2HttpMessageConverter) {
                ObjectMapper mapper=((MappingJackson2HttpMessageConverter)converter).getObjectMapper();
                mapper.disable(DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES);
                mapper.disable(DeserializationFeature.FAIL_ON_TRAILING_TOKENS);
                mapper.enable(DeserializationFeature.FAIL_ON_NULL_FOR_PRIMITIVES);
                mapper.disable(DeserializationFeature.ACCEPT_FLOAT_AS_INT);
            }
        }
    }
    private static String env(String key,String fallback) { return EnvironmentVariableUtils.getOrDefault(key,fallback); }
    @Bean public String statsCron() {
        if (!Boolean.parseBoolean(env("ENABLE_STATS_SCHEDULED_PARSING","false"))) return "-";
        return env("STATS_PARSING_SCHEDULE_SECOND","0")+" "+env("STATS_PARSING_SCHEDULE_MINUTE","55")+" "+env("STATS_PARSING_SCHEDULE_HOUR","*")+" "+env("STATS_PARSING_SCHEDULE_FIRST_DAY_OF_MONTH","3")+"-"+env("STATS_PARSING_SCHEDULE_LAST_DAY_OF_MONTH","31")+" * *";
    }
    @Bean public String startCron() { return Boolean.parseBoolean(env("ENABLE_STATS_MONTHLY_RESET","false")) ? "0 15 0 "+env("STATS_PARSING_SCHEDULE_FIRST_DAY_OF_MONTH","3")+" * *" : "-"; }
    @Bean public String endCron() { return "0 57 23 28-31 * *"; }
}
