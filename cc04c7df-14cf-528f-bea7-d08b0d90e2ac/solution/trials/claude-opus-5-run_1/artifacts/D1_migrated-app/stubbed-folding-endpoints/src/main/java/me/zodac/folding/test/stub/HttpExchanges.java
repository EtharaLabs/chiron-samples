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

package me.zodac.folding.test.stub;

import com.sun.net.httpserver.HttpExchange;
import java.io.IOException;
import java.io.InputStream;
import java.io.OutputStream;
import java.net.HttpURLConnection;
import java.net.URLDecoder;
import java.nio.charset.StandardCharsets;
import java.util.HashMap;
import java.util.Map;
import java.util.logging.Level;
import java.util.logging.Logger;

/**
 * Utility class with convenience functions for an {@link HttpExchange}.
 */
final class HttpExchanges {

    private static final Logger LOGGER = Logger.getLogger(HttpExchanges.class.getName());
    private static final int NO_RESPONSE_BODY = -1;

    private HttpExchanges() {

    }

    /**
     * Retrieves the decoded query parameters of the request.
     *
     * @param exchange the {@link HttpExchange}
     * @return the query parameters, keyed by name
     */
    static Map<String, String> queryParameters(final HttpExchange exchange) {
        final Map<String, String> queryParameters = new HashMap<>();
        final String query = exchange.getRequestURI().getRawQuery();

        if (query == null || query.isEmpty()) {
            return queryParameters;
        }

        for (final String parameter : query.split("&")) {
            final int separatorIndex = parameter.indexOf('=');
            if (separatorIndex == -1) {
                queryParameters.putIfAbsent(decode(parameter), "");
            } else {
                queryParameters.putIfAbsent(decode(parameter.substring(0, separatorIndex)), decode(parameter.substring(separatorIndex + 1)));
            }
        }

        return queryParameters;
    }

    /**
     * Reads the request payload.
     *
     * @param exchange the {@link HttpExchange}
     * @return the request payload
     * @throws IOException thrown if an error occurs reading the payload
     */
    static String requestBody(final HttpExchange exchange) throws IOException {
        try (final InputStream inputStream = exchange.getRequestBody()) {
            return new String(inputStream.readAllBytes(), StandardCharsets.UTF_8);
        }
    }

    /**
     * Sends a response with a payload.
     *
     * @param exchange    the {@link HttpExchange}
     * @param statusCode  the status code of the response
     * @param contentType the content type of the payload
     * @param body        the payload
     * @throws IOException thrown if an error occurs sending the response
     */
    static void sendResponse(final HttpExchange exchange, final int statusCode, final String contentType, final String body) throws IOException {
        final byte[] payload = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", contentType);
        exchange.sendResponseHeaders(statusCode, payload.length);

        try (final OutputStream outputStream = exchange.getResponseBody()) {
            outputStream.write(payload);
        }
    }

    /**
     * Sends a response with no payload.
     *
     * @param exchange   the {@link HttpExchange}
     * @param statusCode the status code of the response
     * @throws IOException thrown if an error occurs sending the response
     */
    static void sendEmptyResponse(final HttpExchange exchange, final int statusCode) throws IOException {
        exchange.sendResponseHeaders(statusCode, NO_RESPONSE_BODY);
        exchange.close();
    }

    /**
     * Sends an error response, and prints the cause.
     *
     * @param exchange the {@link HttpExchange}
     * @param cause    the cause of the error
     * @throws IOException thrown if an error occurs sending the response
     */
    static void sendServerError(final HttpExchange exchange, final Exception cause) throws IOException {
        LOGGER.log(Level.WARNING, () -> String.format("Unexpected error handling request '%s': %s", exchange.getRequestURI(), cause));
        sendEmptyResponse(exchange, HttpURLConnection.HTTP_INTERNAL_ERROR);
    }

    private static String decode(final String value) {
        return URLDecoder.decode(value, StandardCharsets.UTF_8);
    }
}
