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

package me.zodac.folding.rest.controller.util;

import javax.servlet.http.HttpServletRequest;

/**
 * Utility class used to build the URI of a resource, relative to the URI of the request that created or updated it.
 */
public final class RequestUris {

    private static final char PATH_SEPARATOR = '/';

    private RequestUris() {

    }

    /**
     * Builds the absolute URI of a resource, by appending its ID to the URI of the supplied {@link HttpServletRequest}. Any query string on the
     * request is retained.
     *
     * @param request the {@link HttpServletRequest} that created or updated the resource
     * @param id      the ID of the resource
     * @return the absolute URI of the resource
     */
    public static String resourceLocation(final HttpServletRequest request, final int id) {
        final StringBuilder location = new StringBuilder(request.getRequestURL());

        if (location.length() > 0 && location.charAt(location.length() - 1) == PATH_SEPARATOR) {
            location.setLength(location.length() - 1);
        }

        location.append(PATH_SEPARATOR).append(id);

        final String queryString = request.getQueryString();
        if (queryString != null && !queryString.isEmpty()) {
            location.append('?').append(queryString);
        }

        return location.toString();
    }
}
