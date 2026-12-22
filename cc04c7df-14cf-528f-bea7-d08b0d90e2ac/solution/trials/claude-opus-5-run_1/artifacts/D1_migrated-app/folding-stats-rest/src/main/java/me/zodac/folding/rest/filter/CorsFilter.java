/*
 * MIT License
 *
 * Copyright (c) 2021-2022 zodac.me
 *
 * Permission is hereby granted, free of charge, to any person obtaining a copy
 * of this software and associated documentation files (the "Software"), to deal
 * in the Software without restriction, including without limitation the rights
 * to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 * copies of the Software, and to permit persons to whom the Software is
 * furnished to do so, subject to the following conditions:
 *
 * The above copyright notice and this permission notice shall be included in all
 * copies or substantial portions of the Software.
 *
 * THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 * IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 * FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 * AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 * LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 * OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 * SOFTWARE.
 */

package me.zodac.folding.rest.filter;

import java.io.IOException;
import java.util.ArrayList;
import java.util.Collections;
import java.util.Enumeration;
import java.util.List;
import javax.servlet.FilterChain;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletRequestWrapper;
import javax.servlet.http.HttpServletResponse;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Intercepts all REST requests and sets the <code>Access-Control-Allow-*</code> headers on the response.
 *
 * <p>
 * Since every response permits every origin, a cross-origin request needs no answer of its own, and is answered by the
 * endpoint it addresses like any other request.
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE)
public class CorsFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(final HttpServletRequest request, final HttpServletResponse response, final FilterChain filterChain)
        throws ServletException, IOException {
        response.addHeader("Access-Control-Allow-Origin", "*");
        response.addHeader("Access-Control-Allow-Credentials", "true");
        response.addHeader("Access-Control-Allow-Headers", "origin, content-type, accept, Authorization");
        response.addHeader("Access-Control-Allow-Methods", "GET, POST, PUT, PATCH, DELETE, OPTIONS, HEAD");

        filterChain.doFilter(new CrossOriginRequest(request), response);
    }

    /**
     * {@link HttpServletRequestWrapper} that hides the header which marks a request as a cross-origin pre-flight
     * request, so the request mapping does not answer the request itself.
     */
    private static final class CrossOriginRequest extends HttpServletRequestWrapper {

        private static final String PRE_FLIGHT_HEADER = HttpHeaders.ACCESS_CONTROL_REQUEST_METHOD;

        private CrossOriginRequest(final HttpServletRequest request) {
            super(request);
        }

        @Override
        public String getHeader(final String name) {
            return PRE_FLIGHT_HEADER.equalsIgnoreCase(name) ? null : super.getHeader(name);
        }

        @Override
        public Enumeration<String> getHeaders(final String name) {
            return PRE_FLIGHT_HEADER.equalsIgnoreCase(name) ? Collections.emptyEnumeration() : super.getHeaders(name);
        }

        @Override
        public Enumeration<String> getHeaderNames() {
            final List<String> headerNames = new ArrayList<>();

            final Enumeration<String> existingHeaderNames = super.getHeaderNames();
            while (existingHeaderNames.hasMoreElements()) {
                final String headerName = existingHeaderNames.nextElement();
                if (!PRE_FLIGHT_HEADER.equalsIgnoreCase(headerName)) {
                    headerNames.add(headerName);
                }
            }

            return Collections.enumeration(headerNames);
        }
    }
}
