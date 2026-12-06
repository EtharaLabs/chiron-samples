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

import static java.lang.Integer.parseInt;
import static me.zodac.folding.rest.response.Responses.badRequest;
import static me.zodac.folding.rest.response.Responses.cachedOk;
import static me.zodac.folding.rest.response.Responses.notFound;
import static me.zodac.folding.rest.response.Responses.serverError;

import java.time.DateTimeException;
import java.time.Month;
import java.time.Year;
import java.time.YearMonth;
import java.time.format.DateTimeParseException;
import java.util.ArrayList;
import java.util.Collection;
import java.util.List;
import java.util.Optional;
import java.util.concurrent.TimeUnit;
import me.zodac.folding.api.state.ReadRequired;
import me.zodac.folding.api.tc.Team;
import me.zodac.folding.api.tc.User;
import me.zodac.folding.service.api.FoldingStatsCore;
import me.zodac.folding.rest.api.tc.historic.HistoricStats;
import me.zodac.folding.rest.endpoint.util.IdResult;
import me.zodac.folding.rest.endpoint.util.IntegerParser;
import org.apache.logging.log4j.LogManager;
import org.apache.logging.log4j.Logger;



@org.springframework.web.bind.annotation.RestController
public class HistoricStatsEndpoint {

    private static final Logger LOGGER = LogManager.getLogger();

    // Stat updates occur every hour, so we must invalidate responses every hour
    private static final int CACHE_EXPIRATION_TIME = (int) TimeUnit.HOURS.toSeconds(1);

    @org.springframework.beans.factory.annotation.Autowired
    private javax.servlet.http.HttpServletRequest uriContext;

    @org.springframework.beans.factory.annotation.Autowired
    @org.springframework.context.annotation.Lazy
    private FoldingStatsCore foldingStatsCore;

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/historic/users/{userId}/{year}/{month}/{day}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getUserHistoricStatsHourly(@org.springframework.web.bind.annotation.PathVariable("userId") final String userId,
                                               @org.springframework.web.bind.annotation.PathVariable("year") final String year,
                                               @org.springframework.web.bind.annotation.PathVariable("month") final String month,
                                               @org.springframework.web.bind.annotation.PathVariable("day") final String day,
                                               final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request received to show hourly TC user stats at '{}'", uriContext.getRequestURL());

        try {
            final int dayAsInt = parseInt(day);
            final int monthAsInt = parseInt(month);
            final int yearAsInt = Year.parse(year).getValue();

            final YearMonth date = YearMonth.of(yearAsInt, monthAsInt);
            if (!date.isValidDay(dayAsInt)) {
                final String errorMessage = String.format("The day '%s' is not a valid day for %s/%s", day, year, month);
                LOGGER.error(errorMessage);
                return badRequest(errorMessage);
            }

            final IdResult idResult = IntegerParser.parsePositive(userId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<User> user = foldingStatsCore.getUserWithPasskey(parsedId);
            if (user.isEmpty()) {
                LOGGER.error("No user found with ID: {}", parsedId);
                return notFound();
            }

            final Collection<HistoricStats> historicStats = foldingStatsCore.getHistoricStats(user.get(), Year.parse(year), Month.of(monthAsInt),
                dayAsInt);
            return cachedOk(historicStats, request, CACHE_EXPIRATION_TIME);
        } catch (final DateTimeParseException e) {
            final String errorMessage = String.format("The year '%s' is not a valid format", year);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final DateTimeException e) {
            final String errorMessage = String.format("The month '%s' is not a valid format", month);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final NumberFormatException e) {
            final String errorMessage = String.format("The month '%s' or day '%s' is not a valid format", month, day);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting user with ID: {}", userId, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/historic/users/{userId}/{year}/{month}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getUserHistoricStatsDaily(@org.springframework.web.bind.annotation.PathVariable("userId") final String userId,
                                              @org.springframework.web.bind.annotation.PathVariable("year") final String year,
                                              @org.springframework.web.bind.annotation.PathVariable("month") final String month,
                                              final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request received to show daily TC user stats at '{}'", uriContext.getRequestURL());

        try {
            final IdResult idResult = IntegerParser.parsePositive(userId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<User> user = foldingStatsCore.getUserWithPasskey(parsedId);
            if (user.isEmpty()) {
                LOGGER.error("No user found with ID: {}", parsedId);
                return notFound();
            }

            final Collection<HistoricStats> historicStats =
                foldingStatsCore.getHistoricStats(user.get(), Year.parse(year), Month.of(parseInt(month)));
            return cachedOk(historicStats, request, CACHE_EXPIRATION_TIME);
        } catch (final DateTimeParseException e) {
            final String errorMessage = String.format("The year '%s' is not a valid format", year);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final DateTimeException | NumberFormatException e) {
            final String errorMessage = String.format("The month '%s' is not a valid format", month);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting user with ID: {}", userId, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/historic/users/{userId}/{year}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getUserHistoricStatsMonthly(@org.springframework.web.bind.annotation.PathVariable("userId") final String userId,
                                                @org.springframework.web.bind.annotation.PathVariable("year") final String year,
                                                final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request received to show monthly TC user stats at '{}'", uriContext.getRequestURL());

        try {
            final IdResult idResult = IntegerParser.parsePositive(userId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<User> user = foldingStatsCore.getUserWithPasskey(parsedId);
            if (user.isEmpty()) {
                LOGGER.error("No user found with ID: {}", parsedId);
                return notFound();
            }

            final Collection<HistoricStats> historicStats = foldingStatsCore.getHistoricStats(user.get(), Year.parse(year));
            return cachedOk(historicStats, request, CACHE_EXPIRATION_TIME);
        } catch (final DateTimeParseException e) {
            final String errorMessage = String.format("The year '%s' is not a valid format", year);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting user with ID: {}", userId, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/historic/teams/{teamId}/{year}/{month}/{day}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getTeamHistoricStatsHourly(@org.springframework.web.bind.annotation.PathVariable("teamId") final String teamId,
                                               @org.springframework.web.bind.annotation.PathVariable("year") final String year,
                                               @org.springframework.web.bind.annotation.PathVariable("month") final String month,
                                               @org.springframework.web.bind.annotation.PathVariable("day") final String day,
                                               final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request received to show hourly TC user stats at '{}'", uriContext.getRequestURL());

        try {
            final int dayAsInt = parseInt(day);
            final int monthAsInt = parseInt(month);
            final int yearAsInt = Year.parse(year).getValue();

            final YearMonth date = YearMonth.of(yearAsInt, monthAsInt);
            if (!date.isValidDay(dayAsInt)) {
                final String errorMessage = String.format("The day '%s' is not a valid day for %s/%s", day, year, month);
                LOGGER.error(errorMessage);
                return badRequest(errorMessage);
            }

            final IdResult idResult = IntegerParser.parsePositive(teamId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<Team> teamOptional = foldingStatsCore.getTeam(parsedId);
            if (teamOptional.isEmpty()) {
                LOGGER.error("No team found with ID: {}", parsedId);
                return notFound();
            }
            final Team team = teamOptional.get();

            final Collection<User> teamUsers = foldingStatsCore.getUsersOnTeam(team);
            final List<HistoricStats> teamHourlyStats = new ArrayList<>(teamUsers.size());

            for (final User user : teamUsers) {
                LOGGER.debug("Getting historic stats for user with ID: {}", user.getId());
                final Collection<HistoricStats> dailyStats =
                    foldingStatsCore.getHistoricStats(user, Year.parse(year), Month.of(monthAsInt), dayAsInt);
                teamHourlyStats.addAll(dailyStats);
            }

            final Collection<HistoricStats> combinedHistoricStats = HistoricStats.combine(teamHourlyStats);
            return cachedOk(combinedHistoricStats, request, CACHE_EXPIRATION_TIME);
        } catch (final DateTimeParseException e) {
            final String errorMessage = String.format("The year '%s' is not a valid format", year);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final DateTimeException e) {
            final String errorMessage = String.format("The month '%s' is not a valid format", month);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final NumberFormatException e) {
            final String errorMessage = String.format("The month '%s' or day '%s' is not a valid format", month, day);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting team with ID: {}", teamId, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/historic/teams/{teamId}/{year}/{month}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getTeamHistoricStatsDaily(@org.springframework.web.bind.annotation.PathVariable("teamId") final String teamId,
                                              @org.springframework.web.bind.annotation.PathVariable("year") final String year,
                                              @org.springframework.web.bind.annotation.PathVariable("month") final String month,
                                              final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.debug("GET request received to show daily TC user stats at '{}'", uriContext.getRequestURL());

        try {
            final IdResult idResult = IntegerParser.parsePositive(teamId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<Team> teamOptional = foldingStatsCore.getTeam(parsedId);
            if (teamOptional.isEmpty()) {
                LOGGER.error("No team found with ID: {}", parsedId);
                return notFound();
            }
            final Team team = teamOptional.get();

            final Collection<User> teamUsers = foldingStatsCore.getUsersOnTeam(team);
            final List<HistoricStats> teamDailyStats = new ArrayList<>(teamUsers.size());

            for (final User user : teamUsers) {
                LOGGER.debug("Getting historic stats for user with ID: {}", user.getId());
                final Collection<HistoricStats> dailyStats = foldingStatsCore.getHistoricStats(user, Year.parse(year), Month.of(parseInt(month)));
                teamDailyStats.addAll(dailyStats);
            }

            final Collection<HistoricStats> combinedHistoricStats = HistoricStats.combine(teamDailyStats);
            return cachedOk(combinedHistoricStats, request, CACHE_EXPIRATION_TIME);
        } catch (final DateTimeParseException e) {
            final String errorMessage = String.format("The year '%s' is not a valid format", year);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final DateTimeException | NumberFormatException e) {
            final String errorMessage = String.format("The month '%s' is not a valid format", month);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting team with ID: {}", teamId, e);
            return serverError();
        }
    }

    
    @org.springframework.web.bind.annotation.RequestMapping(path="/historic/teams/{teamId}/{year}", method=org.springframework.web.bind.annotation.RequestMethod.GET, produces="application/json")
    @ReadRequired
    public org.springframework.http.ResponseEntity<String> getTeamHistoricStatsMonthly(@org.springframework.web.bind.annotation.PathVariable("teamId") final String teamId,
                                                @org.springframework.web.bind.annotation.PathVariable("year") final String year,
                                                final org.springframework.web.context.request.ServletWebRequest request) {
        LOGGER.info("GET request received to show monthly TC team stats at '{}'", uriContext.getRequestURL());

        try {
            final IdResult idResult = IntegerParser.parsePositive(teamId);
            if (idResult.isFailure()) {
                return idResult.getFailureResponse();
            }
            final int parsedId = idResult.getId();

            final Optional<Team> teamOptional = foldingStatsCore.getTeam(parsedId);
            if (teamOptional.isEmpty()) {
                LOGGER.error("No team found with ID: {}", parsedId);
                return notFound();
            }
            final Team team = teamOptional.get();

            final Collection<User> teamUsers = foldingStatsCore.getUsersOnTeam(team);
            final List<HistoricStats> teamMonthlyStats = new ArrayList<>(teamUsers.size());

            for (final User user : teamUsers) {
                LOGGER.debug("Getting historic stats for user with ID: {}", user.getId());
                final Collection<HistoricStats> monthlyStats = foldingStatsCore.getHistoricStats(user, Year.parse(year));
                teamMonthlyStats.addAll(monthlyStats);
            }

            final Collection<HistoricStats> combinedHistoricStats = HistoricStats.combine(teamMonthlyStats);
            return cachedOk(combinedHistoricStats, request, CACHE_EXPIRATION_TIME);
        } catch (final DateTimeParseException e) {
            final String errorMessage = String.format("The year '%s' is not a valid format", year);
            LOGGER.debug(errorMessage, e);
            LOGGER.error(errorMessage);
            return badRequest(errorMessage);
        } catch (final Exception e) {
            LOGGER.error("Unexpected error getting team with ID: {}", teamId, e);
            return serverError();
        }
    }
}
