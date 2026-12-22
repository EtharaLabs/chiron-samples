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

import static me.zodac.folding.rest.util.RestUtilConstants.GSON;

import java.util.Collection;
import java.util.function.Supplier;
import javax.servlet.http.HttpServletRequest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.HttpStatus;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;

/**
 * Utility class to simplify returning a {@link ResponseEntity} in the REST layer.
 */
public final class Responses {

    private static final String TOTAL_COUNT_HEADER = "X-Total-Count";

    private Responses() {

    }

    /**
     * A <b>200_OK</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where an HTTP request is sent to request something from the system, but no response is
     * required, such as a delete request, for example.
     *
     * @return the <b>200_OK</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> ok() {
        return ResponseEntity
            .ok()
            .build();
    }

    /**
     * A <b>200_OK</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where an HTTP request is sent to retrieve a {@link Collection} of {@link me.zodac.folding.api.ResponsePojo} resources.
     *
     * @param entities the {@link Collection} of entities being retrieved
     * @return the <b>200_OK</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> ok(final Collection<?> entities) {
        return ResponseEntity
            .ok()
            .header(TOTAL_COUNT_HEADER, String.valueOf(entities.size()))
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(entities));
    }

    /**
     * A <b>200_OK</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where an HTTP request is sent to retrieve a single {@link me.zodac.folding.api.ResponsePojo} resource, or also
     * if a batch of resources is being created (since there are partial failure scenarios, we cannot return a <b>201_CREATED</b>).
     *
     * @param entity the {@link Object} being retrieved
     * @return the <b>200_OK</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> ok(final Object entity) {
        return ResponseEntity
            .ok()
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(entity));
    }

    /**
     * A cached <b>200_OK</b> {@link ResponseEntity}.
     *
     * <p>
     * Similar to {@link #ok(Object)}, but we check for an entity tag by hashing the entity and comparing the value to the conditional request
     * headers of the {@link HttpServletRequest}. If the new entity tag matches the old one, we simply sent a <b>304_NOT_MODIFIED</b>
     * {@link ResponseEntity}. Otherwise, we send the <b>200_OK</b> {@link ResponseEntity} with the new content.
     *
     * @param entity                  the {@link Object} being retrieved
     * @param request                 the {@link HttpServletRequest} to validate the entity tag against
     * @param expirationTimeInSeconds the cache expiration time for the {@link ResponseEntity}
     * @return the <b>200_OK</b>, <b>304_NOT_MODIFIED</b> or <b>412_PRECONDITION_FAILED</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> cachedOk(final Object entity, final HttpServletRequest request, final int expirationTimeInSeconds) {
        return cached(entity.hashCode(), () -> ok(entity), request, expirationTimeInSeconds);
    }

    /**
     * A cached <b>200_OK</b> {@link ResponseEntity}.
     *
     * <p>
     * Similar to {@link #ok(Collection)}, but we check for an entity tag by hashing the entities and comparing the value to the conditional request
     * headers of the {@link HttpServletRequest}. If the new entity tag matches the old one, we simply sent a <b>304_NOT_MODIFIED</b>
     * {@link ResponseEntity}. Otherwise, we send the <b>200_OK</b> {@link ResponseEntity} with the new content.
     *
     * @param entities                the {@link Collection} of entities being retrieved
     * @param request                 the {@link HttpServletRequest} to validate the entity tag against
     * @param expirationTimeInSeconds the cache expiration time for the {@link ResponseEntity}
     * @return the <b>200_OK</b>, <b>304_NOT_MODIFIED</b> or <b>412_PRECONDITION_FAILED</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> cachedOk(final Collection<?> entities,
                                                  final HttpServletRequest request,
                                                  final int expirationTimeInSeconds) {
        final int hashCode = entities.stream().mapToInt(Object::hashCode).sum();
        return cached(hashCode, () -> ok(entities), request, expirationTimeInSeconds);
    }

    private static ResponseEntity<String> cached(final int hashCode,
                                                 final Supplier<ResponseEntity<String>> entityResponse,
                                                 final HttpServletRequest request,
                                                 final int expirationTimeInSeconds) {
        final String cacheControl = "no-transform, max-age=" + expirationTimeInSeconds;
        final String entityTag = "\"" + hashCode + "\"";

        final HttpStatus preconditionFailure = EntityTags.evaluatePreconditions(request, entityTag);
        if (preconditionFailure != null) {
            return ResponseEntity
                .status(preconditionFailure)
                .eTag(entityTag)
                .header(HttpHeaders.CACHE_CONTROL, cacheControl)
                .build();
        }

        final ResponseEntity<String> response = entityResponse.get();
        return ResponseEntity
            .status(response.getStatusCode())
            .headers(response.getHeaders())
            .eTag(entityTag)
            .header(HttpHeaders.CACHE_CONTROL, cacheControl)
            .body(response.getBody());
    }

    /**
     * A <b>201_CREATED</b> {@link ResponseEntity}.
     *
     * <p>
     * Used for cases where a <b>POST</b> request with a supplied payload has created a resource.
     *
     * @param entity          the created resource
     * @param entityLocation  the {@link java.net.URI} of the created resource, to be populated in the <b>location</b> header in the response
     * @return the <b>201_CREATED</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> created(final Object entity, final String entityLocation) {
        return ResponseEntity
            .status(HttpStatus.CREATED)
            .header(HttpHeaders.LOCATION, entityLocation)
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(entity));
    }

    /**
     * A <b>400_BAD_REQUEST</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where the REST request has some invalid data. This can be malformed data, or an
     * invalid payload, or any other similar error.
     *
     * @param errorMessage an error message defining what part of the input payload caused the error
     * @return the <b>400_BAD_REQUEST</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> badRequest(final String errorMessage) {
        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(ErrorResponse.create(errorMessage), ErrorResponse.class));
    }

    /**
     * A <b>400_BAD_REQUEST</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where the REST request has some invalid data. This can be malformed data, or an
     * invalid payload, or any other similar error.
     *
     * @param entity the entity in the payload that caused the error
     * @return the <b>400_BAD_REQUEST</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> badRequest(final Object entity) {
        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(entity));
    }

    /**
     * A <b>400_BAD_REQUEST</b> {@link ResponseEntity}.
     *
     * <p>
     * Used for cases where the REST request has an empty or null payload.
     *
     * @return the <b>400_BAD_REQUEST</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> nullRequest() {
        return ResponseEntity
            .status(HttpStatus.BAD_REQUEST)
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(ErrorResponse.create("Payload is null"), ErrorResponse.class));
    }

    /**
     * A <b>401_UNAUTHORIZED</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where the user has not been successfully authenticated, and cannot be authorized to
     * execute the REST endpoint.
     *
     * @return the <b>401_UNAUTHORIZED</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> unauthorized() {
        return ResponseEntity
            .status(HttpStatus.UNAUTHORIZED)
            .build();
    }

    /**
     * A <b>403_FORBIDDEN</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where a user has successfully authenticated, but does not have the required
     * authorization to execute the REST endpoint.
     *
     * @return the <b>403_FORBIDDEN</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> forbidden() {
        return ResponseEntity
            .status(HttpStatus.FORBIDDEN)
            .build();
    }

    /**
     * A <b>404_NOT_FOUND</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases when an ID is supplied in a REST request, but no resource exists matching that ID..
     *
     * @return the <b>404_NOT_FOUND</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> notFound() {
        return ResponseEntity
            .status(HttpStatus.NOT_FOUND)
            .build();
    }

    /**
     * A <b>409_CONFLICT</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where the REST request is trying to do one of the following:
     * <ul>
     *     <li>Create a resource that already exists</li>
     *     <li>Update a resource with a value that conflicts with another resource</li>
     *     <li>Delete a resource that is being used by another resource</li>
     * </ul>
     *
     * @param entity the entity in the payload that caused the error
     * @return the <b>409_CONFLICT</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> conflict(final Object entity) {
        return ResponseEntity
            .status(HttpStatus.CONFLICT)
            .contentType(MediaType.APPLICATION_JSON)
            .body(GSON.toJson(entity));
    }

    /**
     * A <b>500_INTERNAL_SERVER_ERROR</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where an unexpected error has occurred.
     *
     * @return the <b>500_INTERNAL_SERVER_ERROR</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> serverError() {
        return ResponseEntity
            .status(HttpStatus.INTERNAL_SERVER_ERROR)
            .build();
    }

    /**
     * A <b>503_SERVICE_UNAVAILABLE</b> {@link ResponseEntity}.
     *
     * <p>
     * Generally used for cases where either this service is unavailable due to the {@link me.zodac.folding.api.state.SystemState},
     * or if an external service (such as the Folding@Home API) is unavailable.
     *
     * @return the <b>503_SERVICE_UNAVAILABLE</b> {@link ResponseEntity}
     */
    public static ResponseEntity<String> serviceUnavailable() {
        return ResponseEntity
            .status(HttpStatus.SERVICE_UNAVAILABLE)
            .build();
    }
}
