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

package me.zodac.folding.rest.response;

import java.util.Locale;
import javax.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;

/**
 * Utility class used to evaluate the conditional request headers of an {@link HttpServletRequest} against the entity tag of a resource.
 */
final class EntityTags {

    private static final String WILDCARD = "*";
    private static final String WEAK_PREFIX = "W/";

    private EntityTags() {

    }

    /**
     * Evaluates the <b>If-Match</b> and <b>If-None-Match</b> headers of the {@link HttpServletRequest} against the supplied entity tag.
     *
     * <ul>
     *     <li>If an <b>If-Match</b> header is supplied and does not match the entity tag, the request has failed its precondition</li>
     *     <li>
     *         If an <b>If-None-Match</b> header is supplied and matches the entity tag, then a safe request has not been modified, while any
     *         other request has failed its precondition
     *     </li>
     * </ul>
     *
     * @param request   the {@link HttpServletRequest} holding the conditional request headers
     * @param entityTag the entity tag of the resource, including the surrounding quotes
     * @return {@link HttpStatus#NOT_MODIFIED} or {@link HttpStatus#PRECONDITION_FAILED}, or <code>null</code> if the resource should be returned
     */
    static HttpStatus evaluatePreconditions(final HttpServletRequest request, final String entityTag) {
        final String ifMatch = request.getHeader(HttpHeaders.IF_MATCH);
        if (ifMatch != null && !isMatch(ifMatch, entityTag)) {
            return HttpStatus.PRECONDITION_FAILED;
        }

        final String ifNoneMatch = request.getHeader(HttpHeaders.IF_NONE_MATCH);
        if (ifNoneMatch != null && isMatch(ifNoneMatch, entityTag)) {
            return isSafeRequest(request) ? HttpStatus.NOT_MODIFIED : HttpStatus.PRECONDITION_FAILED;
        }

        return null;
    }

    private static boolean isSafeRequest(final HttpServletRequest request) {
        final String method = request.getMethod().toUpperCase(Locale.UK);
        return "GET".equals(method) || "HEAD".equals(method);
    }

    private static boolean isMatch(final String headerValue, final String entityTag) {
        for (final String suppliedTag : headerValue.split(",")) {
            final String trimmedTag = suppliedTag.trim();

            if (WILDCARD.equals(trimmedTag)) {
                return true;
            }

            if (removeWeakPrefix(trimmedTag).equals(removeWeakPrefix(entityTag))) {
                return true;
            }
        }

        return false;
    }

    private static String removeWeakPrefix(final String entityTag) {
        return entityTag.startsWith(WEAK_PREFIX) ? entityTag.substring(WEAK_PREFIX.length()) : entityTag;
    }
}
