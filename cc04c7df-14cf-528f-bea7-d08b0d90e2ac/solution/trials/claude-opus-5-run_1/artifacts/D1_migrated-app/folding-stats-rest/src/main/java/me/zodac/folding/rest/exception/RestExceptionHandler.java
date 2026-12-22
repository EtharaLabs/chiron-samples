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

package me.zodac.folding.rest.exception;

import static me.zodac.folding.rest.response.Responses.serverError;

import java.util.HashSet;
import java.util.Set;
import javax.servlet.http.HttpServletRequest;
import me.zodac.folding.api.util.EnvironmentVariableUtils;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpMethod;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.http.converter.HttpMessageNotReadableException;
import org.springframework.web.HttpMediaTypeNotAcceptableException;
import org.springframework.web.HttpMediaTypeNotSupportedException;
import org.springframework.web.HttpRequestMethodNotSupportedException;
import org.springframework.web.bind.ServletRequestBindingException;
import org.springframework.web.bind.annotation.ControllerAdvice;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.servlet.NoHandlerFoundException;

/**
 * {@link ControllerAdvice} which creates the responses for requests that no endpoint can answer.
 *
 * <p>
 * A request for a URL that matches no endpoint is redirected to the URL defined in environment variable <b>REDIRECT_URL</b>.
 */
@ControllerAdvice
public class RestExceptionHandler {

    private static final Logger LOGGER = LogManager.getLogger();
    private static final String REDIRECT_URL = EnvironmentVariableUtils.getOrDefault("REDIRECT_URL", "https://etf.axihub.ca/");
    private static final String PERMITTED_METHOD_DELIMITER = ", ";
    private static final MediaType UNREADABLE_PAYLOAD_CONTENT_TYPE = MediaType.valueOf("text/html;charset=UTF-8");

    /**
     * Handles a request for a URL which no endpoint serves, by redirecting to the configured <b>REDIRECT_URL</b>.
     *
     * @param e the {@link NoHandlerFoundException}
     * @return a <b>303_SEE_OTHER</b> response
     */
    @ExceptionHandler(NoHandlerFoundException.class)
    public ResponseEntity<String> handleNoEndpoint(final NoHandlerFoundException e) {
        LOGGER.debug("No endpoint for request: {} {}", e.getHttpMethod(), e.getRequestURL());

        return ResponseEntity
            .status(HttpStatus.SEE_OTHER)
            .header(HttpHeaders.LOCATION, REDIRECT_URL)
            .build();
    }

    /**
     * Handles a request using an HTTP method which the endpoint does not permit.
     *
     * @param e the {@link HttpRequestMethodNotSupportedException}
     * @return a <b>405_METHOD_NOT_ALLOWED</b> response
     */
    @ExceptionHandler(HttpRequestMethodNotSupportedException.class)
    public ResponseEntity<String> handleMethodNotAllowed(final HttpRequestMethodNotSupportedException e) {
        LOGGER.debug("Method '{}' is not permitted", e.getMethod());

        return ResponseEntity
            .status(HttpStatus.METHOD_NOT_ALLOWED)
            .header(HttpHeaders.ALLOW, String.join(PERMITTED_METHOD_DELIMITER, permittedMethods(e)))
            .build();
    }

    /**
     * Handles a request with a payload in a content type which the endpoint does not consume.
     *
     * @param e       the {@link HttpMediaTypeNotSupportedException}
     * @param request the {@link HttpServletRequest}
     * @return a <b>415_UNSUPPORTED_MEDIA_TYPE</b> response, or a <b>400_BAD_REQUEST</b> response for an invalid media type header
     */
    @ExceptionHandler(HttpMediaTypeNotSupportedException.class)
    public ResponseEntity<String> handleUnsupportedMediaType(final HttpMediaTypeNotSupportedException e, final HttpServletRequest request) {
        LOGGER.debug("Unsupported content type: {}", e.getContentType());

        final String invalidHeader = MediaTypeHeaders.describeInvalidHeader(request);
        if (invalidHeader != null) {
            return invalidRequest(invalidHeader);
        }

        return ResponseEntity
            .status(HttpStatus.UNSUPPORTED_MEDIA_TYPE)
            .build();
    }

    /**
     * Handles a request which accepts no content type that the endpoint produces.
     *
     * @param e       the {@link HttpMediaTypeNotAcceptableException}
     * @param request the {@link HttpServletRequest}
     * @return a <b>406_NOT_ACCEPTABLE</b> response, or a <b>400_BAD_REQUEST</b> response for an invalid media type header
     */
    @ExceptionHandler(HttpMediaTypeNotAcceptableException.class)
    public ResponseEntity<String> handleNotAcceptable(final HttpMediaTypeNotAcceptableException e, final HttpServletRequest request) {
        LOGGER.debug("Unable to create an acceptable response: {}", e.getMessage());

        final String invalidHeader = MediaTypeHeaders.describeInvalidHeader(request);
        if (invalidHeader != null) {
            return invalidRequest(invalidHeader);
        }

        return ResponseEntity
            .status(HttpStatus.NOT_ACCEPTABLE)
            .build();
    }

    /**
     * Handles a request whose payload cannot be read as the JSON object the endpoint expects.
     *
     * @param e the {@link HttpMessageNotReadableException}
     * @return a <b>400_BAD_REQUEST</b> response, describing why the payload could not be read
     */
    @ExceptionHandler(HttpMessageNotReadableException.class)
    public ResponseEntity<String> handleUnreadablePayload(final HttpMessageNotReadableException e) {
        LOGGER.debug("Unable to read request payload", e);

        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .contentType(UNREADABLE_PAYLOAD_CONTENT_TYPE)
            .body(UnreadablePayloadDescriber.describe(e));
    }

    /**
     * Handles a request which cannot be bound to the endpoint it was sent to.
     *
     * @param e the {@link ServletRequestBindingException}
     * @return a <b>400_BAD_REQUEST</b> response
     */
    @ExceptionHandler(ServletRequestBindingException.class)
    public ResponseEntity<String> handleUnbindableRequest(final ServletRequestBindingException e) {
        LOGGER.debug("Unable to bind request", e);

        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .build();
    }

    /**
     * Handles any error which no endpoint, and no other handler, has dealt with.
     *
     * @param e the {@link Exception}
     * @return a <b>500_INTERNAL_SERVER_ERROR</b> response
     */
    @ExceptionHandler(Exception.class)
    public ResponseEntity<String> handleUnexpectedError(final Exception e) {
        LOGGER.error("Unexpected error processing request", e);
        return serverError();
    }

    private static ResponseEntity<String> invalidRequest(final String description) {
        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .contentType(UNREADABLE_PAYLOAD_CONTENT_TYPE)
            .body(description);
    }

    private static Set<String> permittedMethods(final HttpRequestMethodNotSupportedException e) {
        final Set<String> permittedMethods = new HashSet<>();

        final Set<HttpMethod> supportedMethods = e.getSupportedHttpMethods();
        if (supportedMethods != null) {
            for (final HttpMethod supportedMethod : supportedMethods) {
                permittedMethods.add(supportedMethod.name());
            }
        }

        if (permittedMethods.contains(HttpMethod.GET.name())) {
            permittedMethods.add(HttpMethod.HEAD.name());
        }
        permittedMethods.add(HttpMethod.OPTIONS.name());

        return permittedMethods;
    }
}
