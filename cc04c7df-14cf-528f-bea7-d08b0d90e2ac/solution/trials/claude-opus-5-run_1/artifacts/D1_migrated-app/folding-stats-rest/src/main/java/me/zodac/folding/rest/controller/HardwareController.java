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

package me.zodac.folding.rest.controller;

import static me.zodac.folding.api.util.DateTimeUtils.untilNextMonthUtc;
import static me.zodac.folding.rest.response.Responses.badRequest;
import static me.zodac.folding.rest.response.Responses.cachedOk;
import static me.zodac.folding.rest.response.Responses.created;
import static me.zodac.folding.rest.response.Responses.notFound;
import static me.zodac.folding.rest.response.Responses.nullRequest;
import static me.zodac.folding.rest.response.Responses.ok;
import static me.zodac.folding.rest.response.Responses.serverError;

import java.time.temporal.ChronoUnit;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import javax.servlet.http.HttpServletRequest;
import me.zodac.folding.api.state.ReadRequired;
import me.zodac.folding.api.state.SystemState;
import me.zodac.folding.api.state.WriteRequired;
import me.zodac.folding.api.tc.Hardware;
import me.zodac.folding.api.tc.validation.HardwareValidator;
import me.zodac.folding.api.tc.validation.ValidationFailure;
import me.zodac.folding.api.tc.validation.ValidationResult;
import me.zodac.folding.api.util.StringUtils;
import me.zodac.folding.rest.api.tc.request.HardwareRequest;
import me.zodac.folding.rest.controller.util.IdResult;
import me.zodac.folding.rest.controller.util.IntegerParser;
import me.zodac.folding.rest.controller.util.RequestUris;
import me.zodac.folding.rest.controller.util.ValidationFailureResponseMapper;
import me.zodac.folding.rest.response.BatchCreateResponse;
import me.zodac.folding.rest.security.PermitAll;
import me.zodac.folding.rest.security.RolesAllowed;
import me.zodac.folding.state.SystemStateManager;
import me.zodac.folding.svc.FoldingStatsCore;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.PutMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * REST endpoints for <code>Team Competition</code> {@link Hardware}s.
 *
 * @see me.zodac.folding.client.java.request.HardwareRequestSender
 * @see me.zodac.folding.client.java.response.HardwareResponseParser
 */
@RestController
@RequestMapping("/hardware")
public class HardwareController {

    private static final Logger LOGGER = LogManager.getLogger();

    private final FoldingStatsCore foldingStatsCore;

    /**
     * {@link Autowired} constructor.
     *
     * @param foldingStatsCore the {@link FoldingStatsCore}
     */
    @Autowired
    public HardwareController(final FoldingStatsCore foldingStatsCore) {
        this.foldingStatsCore = foldingStatsCore;
    }

    /**
     * {@code POST} request to create a {@link Hardware} based on the input request.
     *
     * @param hardwareRequest the {@link HardwareRequest} to create a {@link Hardware}
     * @param request the {@link HttpServletRequest}
     * @return {@link org.springframework.http.HttpStatus#CREATED} containing the created {@link Hardware}
     */
    @PostMapping(consumes = MediaType.APPLICATION_JSON_VALUE, produces = MediaType.APPLICATION_JSON_VALUE)
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> create(@RequestBody(required = false) final HardwareRequest hardwareRequest,
                                         final HttpServletRequest request) {
        LOGGER.debug("POST request received to create hardware at '{}' with request: {}", request::getRequestURL, () -> hardwareRequest);

        final ValidationResult<Hardware> validationResult = validateCreate(hardwareRequest);
        if (validationResult.isFailure()) {
            return ValidationFailureResponseMapper.map(validationResult);
        }
        final Hardware validatedHardware = validationResult.getOutput();

        try {
            final Hardware elementWithId = foldingStatsCore.createHardware(validatedHardware);

            final String elementLocation = RequestUris.resourceLocation(request, elementWithId.getId());
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            LOGGER.info("Created hardware with ID {}", elementWithId.getId());
            return created(elementWithId, elementLocation);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error creating hardware: {}", hardwareRequest, e);
            return serverError();
        }
    }

    /**
     * {@code POST} request to create a {@link Collection} of {@link Hardware}s based on the input requests.
     *
     * <p>
     * Will perform a best-effort attempt to create all {@link Hardware}s and will return a response with successful and unsuccessful results.
     *
     * @param hardwareRequests the {@link HardwareRequest}s to create {@link Hardware}s
     * @param request the {@link HttpServletRequest}
     * @return {@link org.springframework.http.HttpStatus#OK} containing the created/failed {@link Hardware}s
     */
    @PostMapping(value = "/batch", consumes = MediaType.APPLICATION_JSON_VALUE, produces = MediaType.APPLICATION_JSON_VALUE)
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> createBatchOf(@RequestBody(required = false) final Collection<HardwareRequest> hardwareRequests,
                                                final HttpServletRequest request) {
        LOGGER.debug("POST request received to create {} hardwares at '{}' with request: {}", hardwareRequests::size, request::getRequestURL,
            () -> hardwareRequests);

        final Collection<Hardware> validHardwares = new ArrayList<>(hardwareRequests.size() / 2);
        final Collection<ValidationFailure> failedValidationResponses = new ArrayList<>(hardwareRequests.size() / 2);

        for (final HardwareRequest hardwareRequest : hardwareRequests) {
            final ValidationResult<Hardware> validationResult = validateCreate(hardwareRequest);

            if (validationResult.isFailure()) {
                LOGGER.error("Found validation error for {}: {}", hardwareRequest, validationResult);
                failedValidationResponses.add(validationResult.getValidationFailure());
            } else {
                validHardwares.add(validationResult.getOutput());
            }
        }

        if (validHardwares.isEmpty()) {
            LOGGER.error("All hardwares contain validation errors: {}", failedValidationResponses);
            return badRequest(failedValidationResponses);
        }

        final List<Object> successful = new ArrayList<>();
        final List<Object> unsuccessful = new ArrayList<>(failedValidationResponses);

        for (final Hardware validHardware : validHardwares) {
            try {
                final Hardware hardwareWithId = foldingStatsCore.createHardware(validHardware);
                successful.add(hardwareWithId);
            } catch (final Exception e) {
                LOGGER.error("Unexpected error creating hardware: {}", validHardware, e);
                unsuccessful.add(validHardware);
            }
        }

        final BatchCreateResponse batchCreateResponse = BatchCreateResponse.create(successful, unsuccessful);

        if (successful.isEmpty()) {
            return badRequest(batchCreateResponse);
        }

        if (!unsuccessful.isEmpty()) {
            LOGGER.error("{} hardwares successfully created, {} hardwares unsuccessful", successful.size(), unsuccessful.size());
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            return ok(batchCreateResponse);
        }

        LOGGER.info("{} hardwares successfully created", successful.size());
        SystemStateManager.next(SystemState.WRITE_EXECUTED);
        return ok(batchCreateResponse.getSuccessful());
    }

    /**
     * {@code GET} request to retrieve all {@link Hardware}s.
     *
     * @param request the {@link HttpServletRequest}, to be used for {@code Cache-Control}
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link Hardware}s
     */
    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getAll(final HttpServletRequest request) {
        LOGGER.debug("GET request received for all hardwares at '{}'", request::getRequestURL);

        try {
            final Collection<Hardware> elements = foldingStatsCore.getAllHardware();
            return cachedOk(elements, request, untilNextMonthUtc(ChronoUnit.SECONDS));
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting all hardwares", e);
            return serverError();
        }
    }

    /**
     * {@code GET} request to retrieve a {@link Hardware}.
     *
     * @param hardwareId the ID of the {@link Hardware} to retrieve
     * @param request    the {@link HttpServletRequest}, to be used for {@code Cache-Control}
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link Hardware}
     */
    @GetMapping(value = "/{hardwareId}", produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getById(@PathVariable("hardwareId") final String hardwareId, final HttpServletRequest request) {
        LOGGER.debug("GET request for hardware received at '{}'", request::getRequestURL);

        try {
            final IdResult idResult = IntegerParser.parsePositive(hardwareId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<Hardware> optionalElement = foldingStatsCore.getHardware(parsedId);
            if (optionalElement.isEmpty()) {
                LOGGER.error("No hardware found with ID {}", hardwareId);
                return notFound();
            }

            final Hardware element = optionalElement.get();
            return cachedOk(element, request, untilNextMonthUtc(ChronoUnit.SECONDS));
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting hardware with ID: {}", hardwareId, e);
            return serverError();
        }
    }

    /**
     * {@code GET} request to retrieve a {@link Hardware}.
     *
     * @param hardwareName the {@code hardwareName} of the {@link Hardware} to retrieve
     * @param request      the {@link HttpServletRequest}, to be used for {@code Cache-Control}
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link Hardware}
     */
    @GetMapping(value = "/fields", produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getByHardwareName(@RequestParam(value = "hardwareName", required = false) final String hardwareName,
                                                    final HttpServletRequest request) {
        LOGGER.debug("GET request for hardware received at '{}'", request::getRequestURL);

        try {
            if (StringUtils.isBlank(hardwareName)) {
                final String errorMessage = String.format("Input 'hardwareName' must not be blank: '%s'", hardwareName);
                LOGGER.error(errorMessage);
                return badRequest(errorMessage);
            }

            final Optional<Hardware> optionalHardware = foldingStatsCore.getAllHardware()
                .stream()
                .filter(hardware -> hardware.getHardwareName().equalsIgnoreCase(hardwareName))
                .findAny();

            if (optionalHardware.isEmpty()) {
                LOGGER.error("No hardware found with 'hardwareName' '{}'", hardwareName);
                return notFound();
            }

            final Hardware element = optionalHardware.get();
            return cachedOk(element, request, untilNextMonthUtc(ChronoUnit.SECONDS));
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting hardware with 'hardwareName': '{}'", hardwareName, e);
            return serverError();
        }
    }

    /**
     * {@code PUT} request to update an existing {@link Hardware} based on the input request.
     *
     * @param hardwareId      the ID of the {@link Hardware} to be updated
     * @param hardwareRequest the {@link HardwareRequest} to update a {@link Hardware}
     * @param request the {@link HttpServletRequest}
     * @return {@link org.springframework.http.HttpStatus#OK} containing the updated {@link Hardware}
     */
    @PutMapping(value = "/{hardwareId}", consumes = MediaType.APPLICATION_JSON_VALUE, produces = MediaType.APPLICATION_JSON_VALUE)
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> updateById(@PathVariable("hardwareId") final String hardwareId,
                                             @RequestBody(required = false) final HardwareRequest hardwareRequest,
                                             final HttpServletRequest request) {
        LOGGER.debug("PUT request for hardware received at '{}'", request::getRequestURL);

        if (hardwareRequest == null) {
            LOGGER.error("No payload provided");
            return nullRequest();
        }

        try {
            final IdResult idResult = IntegerParser.parsePositive(hardwareId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<Hardware> optionalElement = foldingStatsCore.getHardware(parsedId);
            if (optionalElement.isEmpty()) {
                LOGGER.error("No hardware found with ID {}", hardwareId);
                return notFound();
            }
            final Hardware existingHardware = optionalElement.get();

            if (existingHardware.isEqualRequest(hardwareRequest)) {
                LOGGER.debug("No change necessary");
                return ok(existingHardware);
            }

            final ValidationResult<Hardware> validationResult = validateUpdate(hardwareRequest, existingHardware);
            if (validationResult.isFailure()) {
                return ValidationFailureResponseMapper.map(validationResult);
            }
            final Hardware validatedHardware = validationResult.getOutput();

            // The payload 'should' have the ID, but it's not guaranteed if the correct URL is used
            final Hardware hardwareWithId = Hardware.updateWithId(existingHardware.getId(), validatedHardware);
            final Hardware updatedHardwareWithId = foldingStatsCore.updateHardware(hardwareWithId, existingHardware);

            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            LOGGER.info("Updated hardware with ID {}", updatedHardwareWithId.getId());
            return ok(updatedHardwareWithId);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error updating hardware with ID: {}", hardwareId, e);
            return serverError();
        }
    }

    /**
     * {@code DELETE} request to delete an existing {@link Hardware}.
     *
     * @param hardwareId the ID of the {@link Hardware} to be deleted
     * @param request the {@link HttpServletRequest}
     * @return {@link org.springframework.http.HttpStatus#OK}
     */
    @DeleteMapping(value = "/{hardwareId}", produces = MediaType.APPLICATION_JSON_VALUE)
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> deleteById(@PathVariable("hardwareId") final String hardwareId,
                                             final HttpServletRequest request) {
        LOGGER.debug("DELETE request for hardware received at '{}'", request::getRequestURL);

        try {
            final IdResult idResult = IntegerParser.parsePositive(hardwareId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<Hardware> optionalElement = foldingStatsCore.getHardware(parsedId);
            if (optionalElement.isEmpty()) {
                LOGGER.error("No hardware found with ID {}", hardwareId);
                return notFound();
            }
            final Hardware hardware = optionalElement.get();

            final ValidationResult<Hardware> validationResult = validateDelete(hardware);
            if (validationResult.isFailure()) {
                return ValidationFailureResponseMapper.map(validationResult);
            }
            final Hardware validatedHardware = validationResult.getOutput();

            foldingStatsCore.deleteHardware(validatedHardware);
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            LOGGER.info("Deleted hardware with ID {}", hardwareId);
            return ok();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error deleting hardware with ID: {}", hardwareId, e);
            return serverError();
        }
    }

    private ValidationResult<Hardware> validateCreate(final HardwareRequest hardwareRequest) {
        return HardwareValidator.validateCreate(hardwareRequest, foldingStatsCore.getAllHardware());
    }

    private ValidationResult<Hardware> validateUpdate(final HardwareRequest hardwareRequest, final Hardware existingHardware) {
        return HardwareValidator.validateUpdate(hardwareRequest, existingHardware, foldingStatsCore.getAllHardware());
    }

    private ValidationResult<Hardware> validateDelete(final Hardware hardware) {
        return HardwareValidator.validateDelete(hardware, foldingStatsCore.getAllUsersWithoutPasskeys());
    }
}
