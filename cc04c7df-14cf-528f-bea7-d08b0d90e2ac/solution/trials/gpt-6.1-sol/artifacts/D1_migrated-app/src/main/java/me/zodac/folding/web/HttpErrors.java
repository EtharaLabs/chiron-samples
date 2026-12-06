package me.zodac.folding.web;
import org.springframework.web.bind.annotation.*;
import org.springframework.http.*;
import org.springframework.web.*;
import org.springframework.web.servlet.NoHandlerFoundException;
import org.springframework.http.converter.HttpMessageNotReadableException;
import me.zodac.folding.api.util.EnvironmentVariableUtils;
@ControllerAdvice
public class HttpErrors {
    @ExceptionHandler(NoHandlerFoundException.class)
    public ResponseEntity<String> missing() {
        return ResponseEntity.status(303).header("Location",EnvironmentVariableUtils.getOrDefault("REDIRECT_URL","https://etf.axihub.ca/")).build();
    }
    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<String> method(HttpRequestMethodNotSupportedException e) {
        java.util.LinkedHashSet<String> allow=new java.util.LinkedHashSet<>();
        if (e.getSupportedMethods()!=null) for(String m:e.getSupportedMethods()) { allow.add(m); if(m.equals("GET")) allow.add("HEAD"); }
        allow.add("OPTIONS");
        java.util.List<String> ordered=new java.util.ArrayList<>();
        for (String m: java.util.List.of("HEAD","DELETE","POST","GET","OPTIONS","PUT","PATCH")) if (allow.contains(m)) ordered.add(m);
        return ResponseEntity.status(405).header("Allow",String.join(", ",ordered)).build();
    }
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<String> media() { return ResponseEntity.status(415).build(); }
    @ExceptionHandler(HttpMediaTypeNotAcceptableException.class)
    public ResponseEntity<String> accept() { return ResponseEntity.status(406).build(); }
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<String> body(HttpMessageNotReadableException e) {
        var request=org.springframework.web.context.request.RequestContextHolder.currentRequestAttributes();
        String raw=(String)request.getAttribute("jsonBody",0);
        Object type=request.getAttribute("jsonType",0);
        String detail="Internal error: null";
        Throwable cause=e.getMostSpecificCause();
        if (cause instanceof com.fasterxml.jackson.databind.exc.MismatchedInputException) {
            var mismatch=(com.fasterxml.jackson.databind.exc.MismatchedInputException)cause;
            Class<?> target=mismatch.getTargetType();
            if (target!=null) {
                if (target.isPrimitive()) target=target==long.class?Long.class:target==int.class?Integer.class:target==double.class?Double.class:target==boolean.class?Boolean.class:target;
                String text=raw==null?"":raw.stripLeading();
                if (java.util.Collection.class.isAssignableFrom(target)) detail="Cannot infer a type for unmarshalling into: java.util.Collection";
                else if (text.startsWith("[")) detail="Can't deserialize JSON array into: class "+target.getName();
                else detail="Error deserialize JSON value into type: class "+target.getName()+".";
                if (!mismatch.getPath().isEmpty()) {
                    String field=mismatch.getPath().get(mismatch.getPath().size()-1).getFieldName();
                    detail="Unable to deserialize property '"+field+"' because of: "+detail;
                }
                if (mismatch.getOriginalMessage().contains("null")) detail="Internal error: null";
            }
        } else if (cause instanceof com.fasterxml.jackson.core.JsonParseException && raw!=null && raw.strip().equals("{")) {
            detail="Internal error: Invalid token=EOF at (line no=1, column no=3, offset=2). Expected tokens are: [STRING, CURLYCLOSE]";
        }
        String message="javax.ws.rs.ProcessingException: RESTEASY008200: JSON Binding deserialization error: javax.json.bind.JsonbException: "+detail;
        message=message.replace("&","&amp;").replace("<","&lt;").replace(">","&gt;").replace("'","&#x27;").replace("\"","&quot;");
        return ResponseEntity.badRequest().header("Content-Type","text/html;charset=UTF-8").body(message);
    }
    @ExceptionHandler(Exception.class)
    public ResponseEntity<String> failure(Exception e) { return ResponseEntity.status(500).build(); }
}
