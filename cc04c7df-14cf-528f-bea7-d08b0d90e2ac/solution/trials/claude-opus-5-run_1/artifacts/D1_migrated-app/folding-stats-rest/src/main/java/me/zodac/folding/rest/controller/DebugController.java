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

import static me.zodac.folding.rest.response.Responses.ok;
import static me.zodac.folding.rest.response.Responses.serverError;

import me.zodac.folding.rest.security.RolesAllowed;
import me.zodac.folding.svc.FoldingStatsCore;
import me.zodac.folding.svc.tc.lars.LarsHardwareUpdater;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

/**
 * REST endpoints for debugging.
 *
 * <p>
 * <b>NOTE:</b> There are no client-libraries for these endpoints.
 */
@RestController
@RequestMapping("/debug")
public class DebugController {

    private static final Logger LOGGER = LogManager.getLogger();

    private final FoldingStatsCore foldingStatsCore;
    private final LarsHardwareUpdater larsHardwareUpdater;

    /**
     * {@link Autowired} constructor.
     *
     * @param foldingStatsCore the {@link FoldingStatsCore}
     * @param larsHardwareUpdater the {@link LarsHardwareUpdater}
     */
    @Autowired
    public DebugController(final FoldingStatsCore foldingStatsCore,
                           final LarsHardwareUpdater larsHardwareUpdater) {
        this.foldingStatsCore = foldingStatsCore;
        this.larsHardwareUpdater = larsHardwareUpdater;
    }

    /**
     * {@code POST} request to print the contents of all caches to the system log.
     *
     * @return {@link org.springframework.http.HttpStatus#OK}
     * @see LarsHardwareUpdater
     */
    @PostMapping(value = "/lars", produces = MediaType.APPLICATION_JSON_VALUE)
    @RolesAllowed("admin")
    public ResponseEntity<String> startLarsUpdate() {
        LOGGER.info("GET request received to manually update hardware from LARS DB");
        try {
            larsHardwareUpdater.retrieveHardwareAndPersist();
            return ok();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error updating hardware from LARS", e);
            return serverError();
        }
    }

    /**
     * {@code POST} request to print the contents of all caches to the system log.
     *
     * @return {@link org.springframework.http.HttpStatus#OK}
     * @see FoldingStatsCore#printCacheContents()
     */
    @PostMapping(value = "/caches", produces = MediaType.APPLICATION_JSON_VALUE)
    @RolesAllowed("admin")
    public ResponseEntity<String> printCaches() {
        LOGGER.info("Printing cache contents");
        foldingStatsCore.printCacheContents();
        return ok();
    }
}
