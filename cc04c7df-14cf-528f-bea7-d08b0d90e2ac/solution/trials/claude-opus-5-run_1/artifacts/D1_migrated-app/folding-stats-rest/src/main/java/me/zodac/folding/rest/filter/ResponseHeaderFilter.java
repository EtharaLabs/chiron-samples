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
import javax.servlet.FilterChain;
import javax.servlet.ServletException;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import javax.servlet.http.HttpServletResponseWrapper;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.filter.OncePerRequestFilter;

/**
 * Intercepts all REST requests and removes the response headers that are not part of the REST API:
 *
 * <ul>
 *     <li>An empty {@value HttpHeaders#ACCEPT_PATCH}, which is offered for an {@code OPTIONS} request even when the
 *     resource has no {@code PATCH} endpoint, and so accepts no content type for one.</li>
 *     <li>{@value HttpHeaders#ALLOW} on a redirect, which is the answer to a request for an unknown resource, and so
 *     has no methods to advertise.</li>
 * </ul>
 */
@Component
@Order(Ordered.HIGHEST_PRECEDENCE + 1)
public class ResponseHeaderFilter extends OncePerRequestFilter {

    @Override
    protected void doFilterInternal(final HttpServletRequest request, final HttpServletResponse response, final FilterChain filterChain)
        throws ServletException, IOException {
        filterChain.doFilter(request, new UnusedHeaderResponse(response));
    }

    /**
     * {@link HttpServletResponseWrapper} that drops the unused headers.
     */
    private static final class UnusedHeaderResponse extends HttpServletResponseWrapper {

        private UnusedHeaderResponse(final HttpServletResponse response) {
            super(response);
        }

        @Override
        public void setHeader(final String name, final String value) {
            if (!isUnused(name, value)) {
                super.setHeader(name, value);
            }
        }

        @Override
        public void addHeader(final String name, final String value) {
            if (!isUnused(name, value)) {
                super.addHeader(name, value);
            }
        }

        private boolean isUnused(final String name, final String value) {
            return (HttpHeaders.ACCEPT_PATCH.equalsIgnoreCase(name) && (value == null || value.isBlank()))
                || (HttpHeaders.ALLOW.equalsIgnoreCase(name) && getStatus() == HttpStatus.SEE_OTHER.value());
        }
    }
}
