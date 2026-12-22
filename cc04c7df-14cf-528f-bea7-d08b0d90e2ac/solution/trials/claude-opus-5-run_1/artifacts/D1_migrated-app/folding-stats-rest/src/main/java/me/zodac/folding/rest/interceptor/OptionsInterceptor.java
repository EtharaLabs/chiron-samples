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

package me.zodac.folding.rest.interceptor;

import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.util.HashSet;
import java.util.Set;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Component;
import org.springframework.web.servlet.HandlerInterceptor;
import org.springframework.web.servlet.ModelAndView;

/**
 * {@link HandlerInterceptor} which completes the response to an <b>OPTIONS</b> request.
 *
 * <p>
 * Spring MVC answers an <b>OPTIONS</b> request with the <b>Allow</b> header for the requested resource. In addition to that header, the response
 * also lists the permitted HTTP methods in its body.
 */
@Component
public class OptionsInterceptor implements HandlerInterceptor {

    private static final String PERMITTED_METHOD_DELIMITER = ", ";
    private static final String BODY_CONTENT_TYPE = "text/plain;charset=UTF-8";

    @Override
    public void postHandle(final HttpServletRequest request,
                           final HttpServletResponse response,
                           final Object handler,
                           final ModelAndView modelAndView) throws IOException {
        if (!HttpMethod.OPTIONS.matches(request.getMethod()) || response.getStatus() != HttpStatus.OK.value()) {
            return;
        }

        final String allowHeader = response.getHeader(HttpHeaders.ALLOW);
        if (allowHeader == null) {
            return;
        }

        final String permittedMethods = String.join(PERMITTED_METHOD_DELIMITER, permittedMethods(allowHeader));
        response.setHeader(HttpHeaders.ALLOW, permittedMethods);
        response.setContentType(BODY_CONTENT_TYPE);

        final byte[] body = permittedMethods.getBytes(StandardCharsets.UTF_8);
        response.setContentLength(body.length);
        response.getOutputStream().write(body);
    }

    private static Set<String> permittedMethods(final String allowHeader) {
        final Set<String> permittedMethods = new HashSet<>();

        for (final String method : allowHeader.split(",")) {
            final String trimmedMethod = method.trim();
            if (!trimmedMethod.isEmpty()) {
                permittedMethods.add(trimmedMethod);
            }
        }

        if (permittedMethods.contains(HttpMethod.GET.name())) {
            permittedMethods.add(HttpMethod.HEAD.name());
        }
        permittedMethods.add(HttpMethod.OPTIONS.name());

        return permittedMethods;
    }
}
