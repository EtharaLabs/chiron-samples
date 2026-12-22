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
import java.util.List;
import java.util.Map;
import javax.servlet.http.HttpServletResponse;
import org.springframework.http.ResponseEntity;

/**
 * Utility class used to write a {@link ResponseEntity} to an {@link HttpServletResponse}, for the cases where a request is rejected before it
 * reaches an endpoint.
 */
final class InterceptedResponseWriter {

    private InterceptedResponseWriter() {

    }

    /**
     * Writes the status, headers and body of the supplied {@link ResponseEntity} to the {@link HttpServletResponse}.
     *
     * @param httpServletResponse the {@link HttpServletResponse} to write to
     * @param responseEntity      the {@link ResponseEntity} to write
     * @throws IOException thrown if the body of the {@link ResponseEntity} cannot be written
     */
    static void write(final HttpServletResponse httpServletResponse, final ResponseEntity<String> responseEntity) throws IOException {
        httpServletResponse.setStatus(responseEntity.getStatusCodeValue());

        for (final Map.Entry<String, List<String>> header : responseEntity.getHeaders().entrySet()) {
            for (final String headerValue : header.getValue()) {
                httpServletResponse.addHeader(header.getKey(), headerValue);
            }
        }

        final String body = responseEntity.getBody();
        if (body != null) {
            final byte[] bodyBytes = body.getBytes(StandardCharsets.UTF_8);
            httpServletResponse.setContentLength(bodyBytes.length);
            httpServletResponse.getOutputStream().write(bodyBytes);
        }
    }
}
