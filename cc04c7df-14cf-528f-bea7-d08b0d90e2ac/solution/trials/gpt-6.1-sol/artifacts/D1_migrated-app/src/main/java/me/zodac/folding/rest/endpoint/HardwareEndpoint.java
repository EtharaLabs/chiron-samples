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

package me.zodac.folding.rest.endpoint;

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
import me.zodac.folding.api.util.StringUtils;
import me.zodac.folding.state.SystemStateManager;
import me.zodac.folding.api.state.ReadRequired;
import me.zodac.folding.api.state.SystemState;
import me.zodac.folding.api.state.WriteRequired;
import me.zodac.folding.api.tc.Hardware;
import me.zodac.folding.service.api.FoldingStatsCore;
import me.zodac.folding.rest.api.tc.request.HardwareRequest;
import me.zodac.folding.rest.endpoint.util.IdResult;
import me.zodac.folding.rest.endpoint.util.IntegerParser;
import me.zodac.folding.rest.endpoint.util.ValidationFailureResponseMapper;
import me.zodac.folding.rest.response.BatchCreateResponse;
import me.zodac.folding.api.tc.validation.HardwareValidator;
import me.zodac.folding.api.tc.validation.ValidationFailure;
import me.zodac.folding.api.tc.validation.ValidationResult;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;



@org.springframework.web.bind.annotation.RestController
public class HardwareEndpoint {

    private static final Logger LOGGER = LogManager.getLogger();

    @org.springframework.beans.factory.annotation.Autowired
    private javax.servlet.http.HttpServletRequest uriContext;

    @org.springframework.beans.factory.annotation.Autowired
    @org.springframework.context.annotation.Lazy
    private FoldingStatsCore foldingStatsCore;

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware", method=org.springframework.web.bind.annotation.RequestMethod.POST, produces="application/json", consumes="application/json")
    @WriteRequired
    @me.zodac.folding.web.RequiredRoles("admin")
    public org.springframework.http.ResponseEntity<String> create(@org.springframework.web.bind.annotation.RequestBody(required=false) final HardwareRequest hardwareRequest) {
        LOGGER.debug("POST request received to create hardware at '{}' with request: {}", uriContext::getRequestURL, () -> hardwareRequest);

        final ValidationResult<Hardware> validationResult = validateCreate(hardwareRequest);
        if (validationResult.isFailure()) {
            return ValidationFailureResponseMapper.map(validationResult);
        }
        final Hardware validatedHardware = validationResult.getOutput();

        try {
            final Hardware elementWithId = foldingStatsCore.createHardware(validatedHardware);

            final org.springframework.web.util.UriComponentsBuilder elementLocationBuilder = org.springframework.web.servlet.support.ServletUriComponentsBuilder.fromRequest(uriContext)
                .pathSegment(String.valueOf(elementWithId.getId()));
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            LOGGER.info("Created hardware with ID {}", elementWithId.getId());
            return created(elementWithId, elementLocationBuilder);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error creating hardware: {}", hardwareRequest, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware/batch", method=org.springframework.web.bind.annotation.RequestMethod.POST, produces="application/json", consumes="application/json")
    @WriteRequired
    @me.zodac.folding.web.RequiredRoles("admin")
    public org.springframework.http.ResponseEntity<String> createBatchOf(@org.springframework.web.bind.annotation.RequestBody(required=false) final Collection<HardwareRequest> hardwareRequests) {
        LOGGER.debug("POST request received to create {} hardwares at '{}' with request: {}", hardwareRequests::size, uriContext::getRequestURL,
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

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getAll(final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request received for all hardwares at '{}'", uriContext::getRequestURL);

        try {
            final Collection<Hardware> elements = foldingStatsCore.getAllHardware();
            return cachedOk(elements, request, untilNextMonthUtc(ChronoUnit.SECONDS));
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting all hardwares", e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware/{hardwareId}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getById(@org.springframework.web.bind.annotation.PathVariable("hardwareId") final String hardwareId, final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request for hardware received at '{}'", uriContext::getRequestURL);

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

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware/fields", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getByHardwareName(@org.springframework.web.bind.annotation.RequestParam(required=false, value="hardwareName") final String hardwareName, final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request for hardware received at '{}'", uriContext::getRequestURL);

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

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware/{hardwareId}", method=org.springframework.web.bind.annotation.RequestMethod.PUT, produces="application/json", consumes="application/json")
    @WriteRequired
    @me.zodac.folding.web.RequiredRoles("admin")
    public org.springframework.http.ResponseEntity<String> updateById(@org.springframework.web.bind.annotation.PathVariable("hardwareId") final String hardwareId, @org.springframework.web.bind.annotation.RequestBody(required=false) final HardwareRequest hardwareRequest) {
        LOGGER.debug("PUT request for hardware received at '{}'", uriContext::getRequestURL);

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

            final org.springframework.web.util.UriComponentsBuilder elementLocationBuilder = org.springframework.web.servlet.support.ServletUriComponentsBuilder.fromRequest(uriContext)
                .pathSegment(String.valueOf(updatedHardwareWithId.getId()));
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            LOGGER.info("Updated hardware with ID {}", updatedHardwareWithId.getId());
            return ok(updatedHardwareWithId, elementLocationBuilder);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error updating hardware with ID: {}", hardwareId, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/hardware/{hardwareId}", method=org.springframework.web.bind.annotation.RequestMethod.DELETE, produces="application/json")
    @WriteRequired
    @me.zodac.folding.web.RequiredRoles("admin")
    public org.springframework.http.ResponseEntity<String> deleteById(@org.springframework.web.bind.annotation.PathVariable("hardwareId") final String hardwareId) {
        LOGGER.debug("DELETE request for hardware received at '{}'", uriContext::getRequestURL);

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
