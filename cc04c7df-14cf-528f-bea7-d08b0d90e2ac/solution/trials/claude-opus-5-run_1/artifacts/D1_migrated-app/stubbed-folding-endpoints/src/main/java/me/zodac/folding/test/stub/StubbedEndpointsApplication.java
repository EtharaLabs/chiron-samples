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

import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.net.InetSocketAddress;
import java.util.concurrent.Executors;
import java.util.logging.Logger;

/**
 * Stand-in for the external services used by the system, so the {@code testsuite} does not need to call the real ones.
 *
 * <p>
 * Started with an optional port as the only argument, defaulting to {@value #DEFAULT_PORT}.
 */
public final class StubbedEndpointsApplication {

    private static final Logger LOGGER = Logger.getLogger(StubbedEndpointsApplication.class.getName());
    private static final int DEFAULT_PORT = 8081;
    private static final int NUMBER_OF_THREADS = 4;
    private static final int BACKLOG = 0;

    private StubbedEndpointsApplication() {

    }

    /**
     * Starts the stubbed endpoints.
     *
     * @param args the port to listen on, if none is provided then {@value #DEFAULT_PORT} is used
     * @throws IOException thrown if the HTTP server cannot be started
     */
    public static void main(final String[] args) throws IOException {
        final int port = args.length == 0 ? DEFAULT_PORT : Integer.parseInt(args[0]);

        final HttpServer httpServer = HttpServer.create(new InetSocketAddress(port), BACKLOG);
        httpServer.createContext("/gpu_ppd/overall_ranks", new StubbedLarsEndpoint());
        httpServer.createContext("/user", new StubbedPointsEndpoint());
        httpServer.createContext("/bonus", new StubbedUnitsEndpoint());
        httpServer.setExecutor(Executors.newFixedThreadPool(NUMBER_OF_THREADS));
        httpServer.start();

        LOGGER.info(() -> String.format("Stubbed Folding@Home endpoints listening on port %s", port));
    }
}
