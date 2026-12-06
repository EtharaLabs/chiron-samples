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

import static me.zodac.folding.rest.response.Responses.ok;
import static me.zodac.folding.rest.response.Responses.serverError;

import me.zodac.folding.service.api.FoldingStatsCore;
import me.zodac.folding.service.tc.lars.LarsHardwareUpdater;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;



@org.springframework.web.bind.annotation.RestController
public class DebugEndpoint {

    private static final Logger LOGGER = LogManager.getLogger();

    @org.springframework.beans.factory.annotation.Autowired
    @org.springframework.context.annotation.Lazy
    private FoldingStatsCore foldingStatsCore;

    @org.springframework.beans.factory.annotation.Autowired
    @org.springframework.context.annotation.Lazy
    private LarsHardwareUpdater larsHardwareUpdater;

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/debug/lars", method=org.springframework.web.bind.annotation.RequestMethod.POST, produces="application/json")
    @me.zodac.folding.web.RequiredRoles("admin")
    public org.springframework.http.ResponseEntity<String> startLarsUpdate() {
        LOGGER.info("GET request received to manually update hardware from LARS DB");
        try {
            larsHardwareUpdater.retrieveHardwareAndPersist();
            return ok();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error updating hardware from LARS", e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/debug/caches", method=org.springframework.web.bind.annotation.RequestMethod.POST, produces="application/json")
    @me.zodac.folding.web.RequiredRoles("admin")
    public org.springframework.http.ResponseEntity<String> printCaches() {
        LOGGER.info("Printing cache contents");
        foldingStatsCore.printCacheContents();
        return ok();
    }
}
