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

package me.zodac.folding.rest.config;

import org.apache.catalina.Container;
import org.apache.catalina.Valve;
import org.apache.catalina.core.StandardHost;
import org.apache.catalina.valves.ErrorReportValve;
import org.springframework.boot.web.embedded.tomcat.TomcatServletWebServerFactory;
import org.springframework.boot.web.server.WebServerFactoryCustomizer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.Ordered;
import org.springframework.core.annotation.Order;

/**
 * {@link Configuration} for the embedded web server.
 */
@Configuration
public class ServerConfiguration {

    /**
     * An encoded forward slash is part of the path segment it appears in, and is not a separator between segments.
     */
    private static final String KEEP_ENCODED_SLASH = "passthrough";

    /**
     * A request that expects a {@code 100 Continue} only receives one when its payload is read.
     */
    private static final String CONTINUE_ON_REQUEST_BODY = "onRead";

    /**
     * Customises the embedded web server:
     *
     * <ul>
     *     <li>The server scans the components it is given for lifecycle annotations, which the application does not
     *     use, and whose API it does not depend on. Spring creates and wires every component, so the scan is
     *     disabled.</li>
     *     <li>The server's own error page is disabled, so a request that the server rejects before it reaches the
     *     application is answered with the status alone, with no payload.</li>
     *     <li>An encoded forward slash is left encoded, so it does not change the resource a request addresses.</li>
     *     <li>A payload is acknowledged only when it is read, so a request that is rejected before its payload is
     *     needed is answered with the rejection alone.</li>
     * </ul>
     *
     * @return the {@link WebServerFactoryCustomizer}
     */
    @Bean
    @Order(Ordered.LOWEST_PRECEDENCE)
    public WebServerFactoryCustomizer<TomcatServletWebServerFactory> serverCustomizer() {
        return factory -> {
            factory.addContextCustomizers(context -> {
                context.setIgnoreAnnotations(true);

                final Container host = context.getParent();
                if (host instanceof StandardHost) {
                    ((StandardHost) host).setErrorReportValveClass("");
                }
                if (host != null) {
                    removeErrorPages(host);
                }
            });

            factory.addConnectorCustomizers(connector -> {
                connector.setEncodedSolidusHandling(KEEP_ENCODED_SLASH);
                connector.setProperty("continueResponseTiming", CONTINUE_ON_REQUEST_BODY);
            });
        };
    }

    private static void removeErrorPages(final Container host) {
        for (final Valve valve : host.getPipeline().getValves()) {
            if (valve instanceof ErrorReportValve) {
                host.getPipeline().removeValve(valve);
            }
        }
    }
}
