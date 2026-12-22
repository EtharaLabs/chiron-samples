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

import static me.zodac.folding.test.stub.HttpExchanges.queryParameters;
import static me.zodac.folding.test.stub.HttpExchanges.sendEmptyResponse;
import static me.zodac.folding.test.stub.HttpExchanges.sendResponse;
import static me.zodac.folding.test.stub.HttpExchanges.sendServerError;

import com.google.gson.Gson;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpHandler;
import java.io.IOException;
import java.net.HttpURLConnection;
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;
import lombok.AccessLevel;
import lombok.AllArgsConstructor;
import lombok.EqualsAndHashCode;
import lombok.Getter;
import lombok.NoArgsConstructor;
import lombok.Setter;
import lombok.ToString;

/**
 * Stubbed endpoint for the Folding@Home user 'stats' API. Used to retrieve the total points count for a user/passkey across all teams for tests,
 * rather than going to the real API.
 *
 * <p>
 * We expose additional endpoints to allow the tests to set the points for a given user. The points are stored statically, so we can store updates
 * across multiple HTTP requests and tests.
 *
 * @see <a href="https://api2.foldingathome.org/#GET-/user/:name/stats">Real user stats API</a>
 */
public class StubbedPointsEndpoint implements HttpHandler {

    private static final Gson GSON = new Gson();
    private static final long NO_POINTS = 0L;
    private static final Map<String, Long> POINTS_BY_USER_AND_PASSKEY = new ConcurrentHashMap<>();

    @Override
    public void handle(final HttpExchange exchange) throws IOException {
        try {
            final String requestMethod = exchange.getRequestMethod();
            if ("GET".equals(requestMethod)) {
                sendUserPoints(exchange);
            } else if ("POST".equals(requestMethod)) {
                updateUserPoints(exchange);
            } else if ("DELETE".equals(requestMethod)) {
                deleteUserPoints(exchange);
            } else {
                sendEmptyResponse(exchange, HttpURLConnection.HTTP_BAD_METHOD);
            }
        } catch (final RuntimeException e) {
            sendServerError(exchange, e);
        }
    }

    /**
     * {@code GET} request that retrieves the points for a Folding@Home user, at {@code /user/{foldingUserName}/stats?passkey={passkey}}.
     */
    private static void sendUserPoints(final HttpExchange exchange) throws IOException {
        final String foldingUserName = foldingUserName(exchange);
        if (foldingUserName == null) {
            sendEmptyResponse(exchange, HttpURLConnection.HTTP_NOT_FOUND);
            return;
        }

        final String passkey = queryParameters(exchange).get("passkey");
        sendResponse(exchange, HttpURLConnection.HTTP_OK, "application/json", GSON.toJson(createResponse(foldingUserName, passkey)));
    }

    /**
     * {@code POST} request that sets the points for a Folding@Home user.
     *
     * <p>
     * Since in the test environment we do not want a user to actually have to complete units and earn points, we can manually set them here.
     */
    private static void updateUserPoints(final HttpExchange exchange) throws IOException {
        final String foldingUserName = foldingUserName(exchange);
        if (foldingUserName == null) {
            sendEmptyResponse(exchange, HttpURLConnection.HTTP_NOT_FOUND);
            return;
        }

        final Map<String, String> queryParameters = queryParameters(exchange);
        final String passkey = queryParameters.get("passkey");
        final long points = Long.parseLong(queryParameters.getOrDefault("points", String.valueOf(NO_POINTS)));
        final String key = foldingUserName + passkey;

        if (points == NO_POINTS) {
            // Remove all points from the user
            POINTS_BY_USER_AND_PASSKEY.put(key, points);
        } else {
            POINTS_BY_USER_AND_PASSKEY.put(key, POINTS_BY_USER_AND_PASSKEY.getOrDefault(key, NO_POINTS) + points);
        }

        sendEmptyResponse(exchange, HttpURLConnection.HTTP_OK);
    }

    /**
     * {@code DELETE} request that resets the points for all Folding@Home users.
     */
    private static void deleteUserPoints(final HttpExchange exchange) throws IOException {
        POINTS_BY_USER_AND_PASSKEY.clear();
        sendEmptyResponse(exchange, HttpURLConnection.HTTP_OK);
    }

    private static String foldingUserName(final HttpExchange exchange) {
        // The path of a user's stats is '/user/{foldingUserName}/stats'
        final String[] pathElements = exchange.getRequestURI().getPath().split("/");
        if (pathElements.length != 4 || !"stats".equals(pathElements[3])) {
            return null;
        }
        return pathElements[2];
    }

    private static PointsResponse createResponse(final String foldingUserName, final String passkey) {
        final String key = foldingUserName + passkey;

        if (POINTS_BY_USER_AND_PASSKEY.containsKey(key)) {
            return PointsResponse.create(POINTS_BY_USER_AND_PASSKEY.get(key));
        }

        return PointsResponse.empty();
    }

    @NoArgsConstructor
    @AllArgsConstructor(access = AccessLevel.PRIVATE)
    @Getter
    @Setter
    @EqualsAndHashCode
    @ToString(doNotUseGetters = true)
    private static class PointsResponse {

        private long earned;

        public static PointsResponse create(final long earned) {
            return new PointsResponse(earned);
        }

        public static PointsResponse empty() {
            return create(NO_POINTS);
        }
    }
}
