package me.zodac.folding.web;
import java.io.*;
import java.lang.reflect.Type;
import org.springframework.core.MethodParameter;
import org.springframework.http.*;
import org.springframework.http.converter.HttpMessageConverter;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.servlet.mvc.method.annotation.RequestBodyAdviceAdapter;
import org.springframework.web.context.request.*;
/** Keeps diagnostic context local to the current request for conversion errors. */
@ControllerAdvice
public class BodyDiagnostics extends RequestBodyAdviceAdapter {
    public boolean supports(MethodParameter parameter,Type type,Class<? extends HttpMessageConverter<?>> converter) { return true; }
    public HttpInputMessage beforeBodyRead(HttpInputMessage input,MethodParameter parameter,Type type,Class<? extends HttpMessageConverter<?>> converter) throws IOException {
        byte[] bytes=input.getBody().readAllBytes();
        RequestAttributes request=RequestContextHolder.currentRequestAttributes();
        request.setAttribute("jsonBody",new String(bytes,java.nio.charset.StandardCharsets.UTF_8),RequestAttributes.SCOPE_REQUEST);
        request.setAttribute("jsonType",type,RequestAttributes.SCOPE_REQUEST);
        return new HttpInputMessage() {
            public InputStream getBody() { return new ByteArrayInputStream(bytes); }
            public HttpHeaders getHeaders() { return input.getHeaders(); }
        };
    }
}
