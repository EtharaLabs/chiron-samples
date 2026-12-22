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

import static java.util.stream.Collectors.toSet;
import static me.zodac.folding.api.util.CollectionUtils.containsNoMatches;
import static me.zodac.folding.rest.response.Responses.forbidden;
import static me.zodac.folding.rest.response.Responses.unauthorized;

import java.io.IOException;
import java.lang.reflect.Method;
import java.util.Arrays;
import java.util.Base64;
import java.util.Locale;
import java.util.Map;
import java.util.Set;
import javax.servlet.http.HttpServletRequest;
import javax.servlet.http.HttpServletResponse;
import me.zodac.folding.api.UserAuthenticationResult;
import me.zodac.folding.api.util.EncodingUtils;
import me.zodac.folding.rest.api.header.RestHeader;
import me.zodac.folding.rest.response.Responses;
import me.zodac.folding.rest.security.DenyAll;
import me.zodac.folding.rest.security.PermitAll;
import me.zodac.folding.rest.security.RolesAllowed;
import me.zodac.folding.svc.FoldingStatsCore;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.springframework.context.annotation.Lazy;
import org.springframework.http.ResponseEntity;
import org.springframework.stereotype.Component;
import org.springframework.web.method.HandlerMethod;
import org.springframework.web.servlet.HandlerInterceptor;

/**
 * {@link HandlerInterceptor} that intercepts all requests and verifies that the request is authorized and authenticated. Each request
 * should be one of the following cases:
 * <ul>
 *     <li>
 *         Method is annotated with {@link DenyAll}. All requests are rejected, and a <b>403_FORBIDDEN</b> response is returned using
 *         {@link Responses#forbidden()}.
 *     </li>
 *     <li>
 *         Method is annotated with {@link PermitAll}, or otherwise does not specify the {@link RolesAllowed} annotation. All requests
 *         are accepted.
 *     </li>
 *     <li>
 *         Method is annotated with {@link RolesAllowed}, which specifies the valid roles for the REST endpoint. In this case, the
 *         user authorization should be supplied in the {@link HttpServletRequest} using basic authentication. The user/password
 *         should be encoded using {@link Base64}. We decode and then authenticate against the DB.
 *         <ul>
 *             <li>
 *                 If unsuccessful, or invalid authentication headers have been provided, we return a <b>401_UNAUTHORIZED</b> response
 *                 using {@link Responses#unauthorized()}.
 *             </li>
 *             <li>
 *                 If successful, we retrieve the user's roles, and compare them to {@link RolesAllowed#value()}. If there is a match, we accept the
 *                 request, or else we return a <b>403_FORBIDDEN</b> response using {@link Responses#forbidden()}.
 *             </li>
 *         </ul>
 *     </li>
 * </ul>
 *
 * @see FoldingStatsCore#authenticateSystemUser(String, String)
 */
@Component
public class SecurityInterceptor implements HandlerInterceptor {

    private static final Logger LOGGER = LogManager.getLogger();

    private final FoldingStatsCore foldingStatsCore;

    /**
     * Creates an instance of {@link SecurityInterceptor}.
     *
     * @param foldingStatsCore the {@link FoldingStatsCore}
     */
    public SecurityInterceptor(@Lazy final FoldingStatsCore foldingStatsCore) {
        this.foldingStatsCore = foldingStatsCore;
    }

    @Override
    public boolean preHandle(final HttpServletRequest request, final HttpServletResponse response, final Object handler) throws IOException {
        LOGGER.info("Validating REST request at '{}'", request.getRequestURL());

        try {
            return validateRequest(request, response, handler);
        } catch (final Exception e) {
            LOGGER.warn("Unexpected error validating REST request at '{}'", request.getRequestURL(), e);
            return true;
        }
    }

    private boolean validateRequest(final HttpServletRequest request, final HttpServletResponse response, final Object handler) throws IOException {
        final Method method = ((HandlerMethod) handler).getMethod();
        LOGGER.info("Access requested to: #{}()", method.getName());

        if (method.isAnnotationPresent(DenyAll.class)) {
            LOGGER.warn("All access to '#{}()' at '{}' is denied", method.getName(), request.getRequestURL());
            return abort(response, forbidden());
        }

        if (method.isAnnotationPresent(PermitAll.class) || !method.isAnnotationPresent(RolesAllowed.class)) {
            LOGGER.info("All access to '#{}()' at '{}' is permitted", method.getName(), request.getRequestURL());
            return true;
        }

        final String authorizationProperty = request.getHeader(RestHeader.AUTHORIZATION.headerName());
        if (EncodingUtils.isInvalidBasicAuthentication(authorizationProperty)) {
            LOGGER.warn("Invalid {} value provided at '{}': '{}'", RestHeader.AUTHORIZATION.headerName(),
                request.getRequestURL(), authorizationProperty);
            return abort(response, unauthorized());
        }

        final Map<String, String> decodedUserNameAndPassword = EncodingUtils.decodeBasicAuthentication(authorizationProperty);
        final String userName = decodedUserNameAndPassword.get(EncodingUtils.DECODED_USERNAME_KEY);
        final String password = decodedUserNameAndPassword.get(EncodingUtils.DECODED_PASSWORD_KEY);

        final UserAuthenticationResult userAuthenticationResult = foldingStatsCore.authenticateSystemUser(userName, password);

        if (!userAuthenticationResult.isUserExists()) {
            LOGGER.warn("User '{}' does not exist", userName);
            return abort(response, unauthorized());
        }

        if (!userAuthenticationResult.isPasswordMatch()) {
            LOGGER.warn("Invalid password supplied for user '{}'", userName);
            return abort(response, unauthorized());
        }

        final Set<String> userRoles = userAuthenticationResult.getUserRoles()
            .stream()
            .map(s -> s.toLowerCase(Locale.UK))
            .collect(toSet());

        final RolesAllowed rolesAnnotation = method.getAnnotation(RolesAllowed.class);
        final Set<String> permittedRoles = Arrays.stream(rolesAnnotation.value())
            .map(s -> s.toLowerCase(Locale.UK))
            .collect(toSet());
        LOGGER.info("Permitted roles: {}", permittedRoles);

        if (containsNoMatches(userRoles, permittedRoles)) {
            LOGGER.warn("User '{}' has roles {}, must be one of: {}", userName, userRoles, permittedRoles);
            return abort(response, forbidden());
        }

        LOGGER.info("Request permitted");
        return true;
    }

    private static boolean abort(final HttpServletResponse response, final ResponseEntity<String> abortResponse) throws IOException {
        InterceptedResponseWriter.write(response, abortResponse);
        return false;
    }
}
