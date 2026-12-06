package me.zodac.folding.web;
import java.io.IOException;
import javax.servlet.*;
import javax.servlet.http.*;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;
@Component
public class CrossOriginFilter extends OncePerRequestFilter {
    @Override protected void doFilterInternal(HttpServletRequest request,HttpServletResponse response,FilterChain chain) throws ServletException,IOException {
        if (request.getMethod().equals("TRACE")) { response.setStatus(405); return; }
        response.setHeader("Access-Control-Allow-Origin","*");
        response.setHeader("Access-Control-Allow-Credentials","true");
        response.setHeader("Access-Control-Allow-Headers","origin, content-type, accept, Authorization");
        response.setHeader("Access-Control-Allow-Methods","GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD");
        chain.doFilter(request,new HttpServletResponseWrapper(response) {
            @Override public void setHeader(String name,String value) {
                if (name.equalsIgnoreCase("Allow") && getStatus()==303) return;
                super.setHeader(name,value);
            }
            @Override public void addHeader(String name,String value) {
                if (name.equalsIgnoreCase("Allow") && getStatus()==303) return;
                super.addHeader(name,value);
            }
        });
    }
}
