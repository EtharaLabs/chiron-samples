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

import static java.util.stream.Collectors.toList;
import static me.zodac.folding.rest.response.Responses.notFound;
import static me.zodac.folding.rest.response.Responses.nullRequest;
import static me.zodac.folding.rest.response.Responses.ok;
import static me.zodac.folding.rest.response.Responses.serverError;

import java.util.Collection;
import java.util.List;
import java.util.Map;
import java.util.Optional;
import javax.servlet.http.HttpServletRequest;
import me.zodac.folding.api.state.ReadRequired;
import me.zodac.folding.api.state.SystemState;
import me.zodac.folding.api.state.WriteRequired;
import me.zodac.folding.api.tc.Category;
import me.zodac.folding.api.tc.Hardware;
import me.zodac.folding.api.tc.User;
import me.zodac.folding.api.tc.stats.OffsetTcStats;
import me.zodac.folding.api.util.ProcessingType;
import me.zodac.folding.rest.api.tc.CompetitionSummary;
import me.zodac.folding.rest.api.tc.UserSummary;
import me.zodac.folding.rest.api.tc.leaderboard.TeamLeaderboardEntry;
import me.zodac.folding.rest.api.tc.leaderboard.UserCategoryLeaderboardEntry;
import me.zodac.folding.rest.controller.util.IdResult;
import me.zodac.folding.rest.controller.util.IntegerParser;
import me.zodac.folding.rest.security.PermitAll;
import me.zodac.folding.rest.security.RolesAllowed;
import me.zodac.folding.state.SystemStateManager;
import me.zodac.folding.svc.FoldingStatsCore;
import me.zodac.folding.svc.tc.LeaderboardStatsGenerator;
import me.zodac.folding.svc.tc.scheduled.StatsScheduler;
import me.zodac.folding.svc.tc.user.UserStatsParser;
import me.zodac.folding.svc.tc.user.UserStatsResetter;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.http.MediaType;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PatchMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

/**
 * REST endpoint for <code>Team Competition</code> stats.
 *
 * @see me.zodac.folding.client.java.request.TeamCompetitionStatsRequestSender
 * @see me.zodac.folding.client.java.response.TeamCompetitionStatsResponseParser
 */
@RestController
@RequestMapping("/stats")
public class TeamCompetitionStatsController {

    private static final Logger LOGGER = LogManager.getLogger();

    private final FoldingStatsCore foldingStatsCore;
    private final LeaderboardStatsGenerator leaderboardStatsGenerator;
    private final StatsScheduler statsScheduler;
    private final UserStatsParser userStatsParser;
    private final UserStatsResetter userStatsResetter;

    /**
     * {@link Autowired} constructor.
     *
     * @param foldingStatsCore the {@link FoldingStatsCore}
     * @param leaderboardStatsGenerator the {@link LeaderboardStatsGenerator}
     * @param statsScheduler the {@link StatsScheduler}
     * @param userStatsParser the {@link UserStatsParser}
     * @param userStatsResetter the {@link UserStatsResetter}
     */
    @Autowired
    public TeamCompetitionStatsController(final FoldingStatsCore foldingStatsCore,
                                          final LeaderboardStatsGenerator leaderboardStatsGenerator,
                                          final StatsScheduler statsScheduler,
                                          final UserStatsParser userStatsParser,
                                          final UserStatsResetter userStatsResetter) {
        this.foldingStatsCore = foldingStatsCore;
        this.leaderboardStatsGenerator = leaderboardStatsGenerator;
        this.statsScheduler = statsScheduler;
        this.userStatsParser = userStatsParser;
        this.userStatsResetter = userStatsResetter;
    }

    /**
     * {@code GET} request to retrieve the <code>Team Competition</code> overall {@link CompetitionSummary}.
     *
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link CompetitionSummary}
     */
    @GetMapping(produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getTeamCompetitionStats() {
        LOGGER.debug("GET request received to show TC stats");

        try {
            final CompetitionSummary competitionSummary = foldingStatsCore.getCompetitionSummary();
            return ok(competitionSummary);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error retrieving full TC stats", e);
            return serverError();
        }
    }

    /**
     * {@code GET} request to retrieve the <code>Team Competition</code> {@link UserSummary} for the given {@link User}.
     *
     * @param userId the ID of the {@link User} whose {@link UserSummary} is to be retrieved
     * @param request the {@link HttpServletRequest}
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link UserSummary}
     */
    @GetMapping(value = "/users/{userId}", produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getTeamCompetitionStatsForUser(@PathVariable("userId") final String userId,
                                                                 final HttpServletRequest request) {
        LOGGER.debug("GET request received to show TC stats for user received at '{}'", request.getRequestURL());

        try {
            final IdResult idResult = IntegerParser.parsePositive(userId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<User> optionalUser = foldingStatsCore.getUserWithoutPasskey(parsedId);
            if (optionalUser.isEmpty()) {
                LOGGER.error("No user found with ID: {}", parsedId);
                return notFound();
            }
            final User user = optionalUser.get();

            final CompetitionSummary competitionSummary = foldingStatsCore.getCompetitionSummary();
            final Collection<UserSummary> userSummaries = competitionSummary.getTeams()
                .stream()
                .flatMap(teamResult -> teamResult.getActiveUsers().stream())
                .collect(toList());

            for (final UserSummary userSummary : userSummaries) {
                if (userSummary.getUser().getId() == user.getId()) {
                    return ok(userSummary);
                }
            }

            return notFound();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error retrieving TC stats for users", e);
            return serverError();
        }
    }

    /**
     * {@code PATCH} request to update an existing {@link UserSummary} with an {@link OffsetTcStats}.
     *
     * @param userId        the ID of the {@link UserSummary} to be updated
     * @param offsetTcStats the {@link OffsetTcStats} to be applied
     * @param request the {@link HttpServletRequest}
     * @return {@link org.springframework.http.HttpStatus#OK}
     */
    @PatchMapping(value = "/users/{userId}", consumes = MediaType.APPLICATION_JSON_VALUE, produces = MediaType.APPLICATION_JSON_VALUE)
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> updateUserWithOffset(@PathVariable("userId") final String userId,
                                                       @RequestBody(required = false) final OffsetTcStats offsetTcStats,
                                                       final HttpServletRequest request) {
        LOGGER.debug("PATCH request to update offset for user received at '{}': {}", request.getRequestURL(), offsetTcStats);

        if (offsetTcStats == null || offsetTcStats.isEmpty()) {
            LOGGER.error("Payload is null");
            return nullRequest();
        }

        try {
            final IdResult idResult = IntegerParser.parsePositive(userId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<User> optionalUser = foldingStatsCore.getUserWithPasskey(parsedId);
            if (optionalUser.isEmpty()) {
                LOGGER.error("No user found with ID: {}", parsedId);
                return notFound();
            }

            final User user = optionalUser.get();
            final Hardware hardware = user.getHardware();
            final OffsetTcStats offsetTcStatsToPersist = OffsetTcStats.updateWithHardwareMultiplier(offsetTcStats, hardware.getMultiplier());
            final OffsetTcStats createdOffsetStats = foldingStatsCore.createOrUpdateOffsetStats(user, offsetTcStatsToPersist);

            SystemStateManager.next(SystemState.UPDATING_STATS);
            userStatsParser.parseTcStatsForUserAndWait(user);
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            LOGGER.info("Updated user with ID {} with points offset: {}", userId, createdOffsetStats);
            return ok();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error updating user with ID: {}", userId, e);
            return serverError();
        }
    }

    /**
     * {@code GET} request to retrieve the <code>Team Competition</code> {@link TeamLeaderboardEntry}s.
     *
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link TeamLeaderboardEntry}s
     */
    @GetMapping(value = "/leaderboard", produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getTeamLeaderboard() {
        LOGGER.debug("GET request received to show TC leaderboard");

        try {
            final List<TeamLeaderboardEntry> teamSummaries = leaderboardStatsGenerator.generateTeamLeaderboards();
            return ok(teamSummaries);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error retrieving TC leaderboard", e);
            return serverError();
        }
    }

    /**
     * {@code GET} request to retrieve the <code>Team Competition</code> {@link UserCategoryLeaderboardEntry}s by {@link Category}.
     *
     * @return {@link org.springframework.http.HttpStatus#OK} containing the {@link UserCategoryLeaderboardEntry}s
     */
    @GetMapping(value = "/category", produces = MediaType.APPLICATION_JSON_VALUE)
    @ReadRequired
    @PermitAll
    public ResponseEntity<String> getCategoryLeaderboard() {
        LOGGER.debug("GET request received to show TC category leaderboard");

        try {
            final Map<Category, List<UserCategoryLeaderboardEntry>> categoryLeaderboard =
                leaderboardStatsGenerator.generateUserCategoryLeaderboards();
            return ok(categoryLeaderboard);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error retrieving TC stats", e);
            return serverError();
        }
    }

    /**
     * {@code POST} request to manually update the <code>Team Competition</code> stats.
     *
     * @param async whether the execution should be performed asynchronously or synchronously
     * @return {@link org.springframework.http.HttpStatus#OK}
     */
    @PostMapping("/manual/update")
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> updateStats(@RequestParam(value = "async", required = false, defaultValue = "false") final String async) {
        LOGGER.info("GET request received to manually update TC stats");

        try {
            final ProcessingType processingType = Boolean.parseBoolean(async) ? ProcessingType.ASYNCHRONOUS : ProcessingType.SYNCHRONOUS;
            statsScheduler.manualTeamCompetitionStatsParsing(processingType);
            return ok();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error manually parsing TC stats", e);
            return serverError();
        }
    }

    /**
     * {@code POST} request to manually reset the <code>Team Competition</code> stats.
     *
     * @return {@link org.springframework.http.HttpStatus#OK}
     */
    @PostMapping("/manual/reset")
    @WriteRequired
    @RolesAllowed("admin")
    public ResponseEntity<String> resetStats() {
        LOGGER.info("GET request received to manually reset TC stats");

        try {
            SystemStateManager.next(SystemState.RESETTING_STATS);
            userStatsResetter.resetTeamCompetitionStats();
            SystemStateManager.next(SystemState.WRITE_EXECUTED);
            return ok();
        } catch (final Exception e) {
            LOGGER.error("Unexpected error manually resetting TC stats", e);
            return serverError();
        }
    }
}
