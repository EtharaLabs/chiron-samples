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
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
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
 * Stubbed endpoint for the Folding@Home 'bonus' API. Used to retrieve the WU count for a user/passkey for tests, rather than going to the real API.
 *
 * <p>
 * We expose additional endpoints to allow the tests to set the WUs for a given user. The units are stored statically, so we can store updates across
 * multiple HTTP requests and tests.
 *
 * @see <a href="https://api2.foldingathome.org/#GET-/bonus">Real bonus API</a>
 */
public class StubbedUnitsEndpoint implements HttpHandler {

    private static final Gson GSON = new Gson();
    private static final int NO_UNITS = 0;
    private static final Map<String, Integer> UNITS_BY_USER_AND_PASSKEY = new ConcurrentHashMap<>();

    @Override
    public void handle(final HttpExchange exchange) throws IOException {
        try {
            final String requestMethod = exchange.getRequestMethod();
            if ("GET".equals(requestMethod)) {
                sendUserUnits(exchange);
            } else if ("POST".equals(requestMethod)) {
                updateUserUnits(exchange);
            } else if ("DELETE".equals(requestMethod)) {
                deleteUserUnits(exchange);
            } else {
                sendEmptyResponse(exchange, HttpURLConnection.HTTP_BAD_METHOD);
            }
        } catch (final RuntimeException e) {
            sendServerError(exchange, e);
        }
    }

    /**
     * {@code GET} request that retrieves the units for a Folding@Home user, at {@code /bonus?user={foldingUserName}&passkey={passkey}}.
     */
    private static void sendUserUnits(final HttpExchange exchange) throws IOException {
        final Map<String, String> queryParameters = queryParameters(exchange);
        final String foldingUserName = queryParameters.get("user");
        final String passkey = queryParameters.get("passkey");

        sendResponse(exchange, HttpURLConnection.HTTP_OK, "application/json", GSON.toJson(createResponse(foldingUserName, passkey)));
    }

    /**
     * {@code POST} request that sets the units for a Folding@Home user.
     *
     * <p>
     * Since in the test environment we do not want a user to actually have to complete units, we can manually set them here.
     */
    private static void updateUserUnits(final HttpExchange exchange) throws IOException {
        final Map<String, String> queryParameters = queryParameters(exchange);
        final String foldingUserName = queryParameters.get("user");
        final String passkey = queryParameters.get("passkey");
        final int units = Integer.parseInt(queryParameters.getOrDefault("units", String.valueOf(NO_UNITS)));
        final String key = foldingUserName + passkey;

        if (units == NO_UNITS) {
            // Remove all units from the user
            UNITS_BY_USER_AND_PASSKEY.put(key, units);
        } else {
            UNITS_BY_USER_AND_PASSKEY.put(key, UNITS_BY_USER_AND_PASSKEY.getOrDefault(key, NO_UNITS) + units);
        }

        sendEmptyResponse(exchange, HttpURLConnection.HTTP_OK);
    }

    /**
     * {@code DELETE} request that resets the units for all Folding@Home users.
     */
    private static void deleteUserUnits(final HttpExchange exchange) throws IOException {
        UNITS_BY_USER_AND_PASSKEY.clear();
        sendEmptyResponse(exchange, HttpURLConnection.HTTP_OK);
    }

    private static Collection<UnitsResponse> createResponse(final String foldingUserName, final String passkey) {
        final String key = foldingUserName + passkey;
        if (UNITS_BY_USER_AND_PASSKEY.containsKey(key)) {
            return new ArrayList<>(List.of(UnitsResponse.create(UNITS_BY_USER_AND_PASSKEY.get(key))));
        }

        return new ArrayList<>();
    }

    @NoArgsConstructor
    @AllArgsConstructor(access = AccessLevel.PRIVATE)
    @Getter
    @Setter
    @EqualsAndHashCode
    @ToString(doNotUseGetters = true)
    private static class UnitsResponse {

        private int finished;

        public static UnitsResponse create(final int finished) {
            return new UnitsResponse(finished);
        }
    }
}
