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

package me.zodac.folding.svc.tc.scheduled;

import java.time.LocalDateTime;
import java.time.ZoneId;
import java.time.ZonedDateTime;
import java.time.temporal.ChronoUnit;
import java.util.Date;
import java.util.List;
import java.util.NavigableSet;
import org.springframework.scheduling.Trigger;
import org.springframework.scheduling.TriggerContext;

/**
 * A {@link Trigger} defined by a calendar-based schedule, where each field of the schedule is defined by one of:
 * <ul>
 *     <li><b>*</b>, meaning every value of the field</li>
 *     <li>a single value, like <b>23</b> (or a name, like <b>Dec</b> or <b>Sun</b>, for the month and day-of-week fields)</li>
 *     <li>a comma-separated list of values or ranges, like <b>1,15,20-25</b></li>
 *     <li>a range, like <b>3-31</b>, which wraps around the end of the field's range if the start is greater than the end</li>
 *     <li>an interval, like <b>0&#47;15</b> or <b>*&#47;15</b>, which is permitted for the second, minute and hour fields only</li>
 * </ul>
 *
 * <p>
 * The day-of-month field additionally accepts <b>Last</b>, a negative value counting back from the last day of the month (like <b>-3</b>),
 * <b>Last &lt;day-of-week&gt;</b> and <b>&lt;n&gt;st|nd|rd|th &lt;day-of-week&gt;</b>.
 *
 * <p>
 * All fields are evaluated in the time-zone supplied to the {@link CalendarTrigger}, while the current time is read from the system clock.
 */
public final class CalendarTrigger implements Trigger {

    private static final int MAX_ITERATIONS = 100_000;
    private final String second;
    private final String minute;
    private final String hour;
    private final String dayOfMonth;
    private final String month;
    private final String dayOfWeek;
    private final String year;
    private final ZoneId zoneId;

    private final NavigableSet<Integer> seconds;
    private final NavigableSet<Integer> minutes;
    private final NavigableSet<Integer> hours;
    private final NavigableSet<Integer> months;
    private final NavigableSet<Integer> daysOfWeek;
    private final NavigableSet<Integer> years;
    private final List<String> dayOfMonthTokens;

    private CalendarTrigger(final Builder builder) {
        second = builder.secondField;
        minute = builder.minuteField;
        hour = builder.hourField;
        dayOfMonth = builder.dayOfMonthField;
        month = builder.monthField;
        dayOfWeek = builder.dayOfWeekField;
        year = builder.yearField;
        zoneId = builder.zoneId;

        seconds = ScheduleFields.parseValues(second, 0, 59, true);
        minutes = ScheduleFields.parseValues(minute, 0, 59, true);
        hours = ScheduleFields.parseValues(hour, 0, 23, true);
        months = ScheduleFields.parseMonths(month);
        daysOfWeek = ScheduleFields.parseDaysOfWeek(dayOfWeek);
        years = ScheduleFields.parseYears(year);
        dayOfMonthTokens = ScheduleFields.splitTokens(dayOfMonth);
    }

    /**
     * Creates a {@link Builder} for a {@link CalendarTrigger}, with every field defaulting to <b>*</b> other than the second, minute and hour,
     * which default to <b>0</b>.
     *
     * @return the {@link Builder}
     */
    public static Builder builder() {
        return new Builder();
    }

    @Override
    public Date nextExecutionTime(final TriggerContext triggerContext) {
        Date lastExecution = triggerContext.lastCompletionTime();
        if (lastExecution == null) {
            lastExecution = new Date();
        } else {
            final Date lastScheduled = triggerContext.lastScheduledExecutionTime();
            if (lastScheduled != null && lastExecution.before(lastScheduled)) {
                lastExecution = lastScheduled;
            }
        }

        final ZonedDateTime from = ZonedDateTime.ofInstant(lastExecution.toInstant(), zoneId)
            .truncatedTo(ChronoUnit.SECONDS)
            .plusSeconds(1);

        final ZonedDateTime next = next(from);
        return next == null ? null : Date.from(next.toInstant());
    }

    private ZonedDateTime next(final ZonedDateTime from) {
        ZonedDateTime candidate = from;

        for (int i = 0; i < MAX_ITERATIONS; i++) {
            if (isAfterLastYear(candidate)) {
                return null;
            }

            final ZonedDateTime advanced = advanceToMatch(candidate);
            if (advanced.equals(candidate)) {
                return candidate;
            }
            candidate = advanced;
        }

        return null;
    }

    /**
     * Checks whether the schedule defines a <b>year</b> field with no value at or after the year of the supplied candidate, meaning the schedule can
     * never fire again.
     *
     * @param candidate the candidate to check
     * @return <b>true</b> if the schedule has no further years
     */
    private boolean isAfterLastYear(final ZonedDateTime candidate) {
        return !years.isEmpty() && !years.contains(candidate.getYear()) && years.ceiling(candidate.getYear()) == null;
    }

    /**
     * Moves the supplied candidate forwards to the next point in time that may match the schedule, field by field. The supplied candidate itself is
     * returned if it matches every field of the schedule.
     *
     * @param candidate the candidate to advance
     * @return the supplied candidate if it matches the schedule, otherwise the next candidate to check
     */
    private ZonedDateTime advanceToMatch(final ZonedDateTime candidate) {
        if (!years.isEmpty() && !years.contains(candidate.getYear())) {
            return startOfYear(candidate.plusYears(1));
        }

        if (!months.contains(candidate.getMonthValue())) {
            return startOfMonth(candidate.plusMonths(1));
        }

        if (!isDayMatched(candidate)) {
            return startOfDay(candidate.plusDays(1));
        }

        return advanceToMatchingTime(candidate);
    }

    private ZonedDateTime advanceToMatchingTime(final ZonedDateTime candidate) {
        final Integer nextHour = hours.ceiling(candidate.getHour());
        if (nextHour == null) {
            return startOfDay(candidate.plusDays(1));
        }
        if (nextHour > candidate.getHour()) {
            return withTime(candidate, nextHour, minutes.first(), seconds.first());
        }

        final Integer nextMinute = minutes.ceiling(candidate.getMinute());
        if (nextMinute == null) {
            return startOfHour(candidate.plusHours(1));
        }
        if (nextMinute > candidate.getMinute()) {
            return withTime(candidate, candidate.getHour(), nextMinute, seconds.first());
        }

        final Integer nextSecond = seconds.ceiling(candidate.getSecond());
        if (nextSecond == null) {
            return startOfMinute(candidate.plusMinutes(1));
        }
        return withTime(candidate, candidate.getHour(), candidate.getMinute(), nextSecond);
    }

    private boolean isDayMatched(final ZonedDateTime candidate) {
        return isDayOfMonthMatched(candidate) && isDayOfWeekMatched(candidate);
    }

    private boolean isDayOfWeekMatched(final ZonedDateTime candidate) {
        // java.time uses 1 (Monday) to 7 (Sunday), while the schedule uses 0 (Sunday) to 6 (Saturday)
        final int scheduleDayOfWeek = candidate.getDayOfWeek().getValue() % 7;
        return daysOfWeek.contains(scheduleDayOfWeek);
    }

    private boolean isDayOfMonthMatched(final ZonedDateTime candidate) {
        if (dayOfMonthTokens.isEmpty()) {
            return true;
        }

        for (final String token : dayOfMonthTokens) {
            if (isDayOfMonthTokenMatched(token, candidate)) {
                return true;
            }
        }
        return false;
    }

    private boolean isDayOfMonthTokenMatched(final String token, final ZonedDateTime candidate) {
        if ("*".equals(token)) {
            return true;
        }

        final int rangeSeparator = ScheduleFields.indexOfRangeSeparator(token);
        if (rangeSeparator > 0) {
            final int start = ScheduleFields.dayOfMonthValue(token.substring(0, rangeSeparator).trim(), candidate);
            final int end = ScheduleFields.dayOfMonthValue(token.substring(rangeSeparator + 1).trim(), candidate);
            final int day = candidate.getDayOfMonth();

            if (start <= end) {
                return day >= start && day <= end;
            }
            return day >= start || day <= end;
        }

        return candidate.getDayOfMonth() == ScheduleFields.dayOfMonthValue(token, candidate);
    }

    private ZonedDateTime withTime(final ZonedDateTime input, final int newHour, final int newMinute, final int newSecond) {
        final LocalDateTime localDateTime = input.toLocalDate().atTime(newHour, newMinute, newSecond);
        return localDateTime.atZone(zoneId);
    }

    private static ZonedDateTime startOfYear(final ZonedDateTime input) {
        return startOfDay(input.withDayOfYear(1));
    }

    private static ZonedDateTime startOfMonth(final ZonedDateTime input) {
        return startOfDay(input.withDayOfMonth(1));
    }

    private static ZonedDateTime startOfDay(final ZonedDateTime input) {
        return input.truncatedTo(ChronoUnit.DAYS);
    }

    private static ZonedDateTime startOfHour(final ZonedDateTime input) {
        return input.truncatedTo(ChronoUnit.HOURS);
    }

    private static ZonedDateTime startOfMinute(final ZonedDateTime input) {
        return input.truncatedTo(ChronoUnit.MINUTES);
    }

    @Override
    public String toString() {
        return String.format("second: '%s'; minute: '%s'; hour: '%s'; dayOfMonth: '%s'; month: '%s'; dayOfWeek: '%s'; year: '%s'; timezone: '%s'",
            second, minute, hour, dayOfMonth, month, dayOfWeek, year, zoneId);
    }

    /**
     * Builder for a {@link CalendarTrigger}.
     */
    public static final class Builder {

        private String secondField = "0";
        private String minuteField = "0";
        private String hourField = "0";
        private String dayOfMonthField = "*";
        private String monthField = "*";
        private String dayOfWeekField = "*";
        private String yearField = "*";
        private ZoneId zoneId = ZoneId.of("UTC");

        private Builder() {

        }

        /**
         * Defines the <b>second</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder second(final String input) {
            secondField = input;
            return this;
        }

        /**
         * Defines the <b>minute</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder minute(final String input) {
            minuteField = input;
            return this;
        }

        /**
         * Defines the <b>hour</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder hour(final String input) {
            hourField = input;
            return this;
        }

        /**
         * Defines the <b>dayOfMonth</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder dayOfMonth(final String input) {
            dayOfMonthField = input;
            return this;
        }

        /**
         * Defines the <b>month</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder month(final String input) {
            monthField = input;
            return this;
        }

        /**
         * Defines the <b>dayOfWeek</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder dayOfWeek(final String input) {
            dayOfWeekField = input;
            return this;
        }

        /**
         * Defines the <b>year</b> field of the schedule.
         *
         * @param input the field value
         * @return the {@link Builder}
         */
        public Builder year(final String input) {
            yearField = input;
            return this;
        }

        /**
         * Defines the time-zone in which the schedule is evaluated.
         *
         * @param input the time-zone ID
         * @return the {@link Builder}
         */
        public Builder timezone(final String input) {
            zoneId = ZoneId.of(input);
            return this;
        }

        /**
         * Creates the {@link CalendarTrigger}.
         *
         * @return the created {@link CalendarTrigger}
         */
        public CalendarTrigger build() {
            return new CalendarTrigger(this);
        }
    }
}
