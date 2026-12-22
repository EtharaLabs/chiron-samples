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

import java.time.ZonedDateTime;
import java.util.ArrayList;
import java.util.Collection;
import java.util.Collections;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Locale;
import java.util.Map;
import java.util.NavigableSet;
import java.util.TreeSet;

/**
 * Parser for the individual fields of the schedule of a {@link CalendarTrigger}.
 */
final class ScheduleFields {

    private static final String EVERY_VALUE = "*";
    private static final String LAST_VALUE = "last";
    private static final int DAYS_IN_WEEK = 7;
    private static final int NO_MATCHING_DAY = -1;
    private static final Map<String, Integer> MONTH_NAMES = monthNames();
    private static final Map<String, Integer> DAY_NAMES = dayNames();

    private ScheduleFields() {

    }

    /**
     * Parses a numeric field of the schedule, like the <b>second</b> or the <b>hour</b>.
     *
     * @param field               the field value
     * @param minimum             the minimum permitted value of the field
     * @param maximum             the maximum permitted value of the field
     * @param intervalsPermitted  whether the field permits an interval, like <b>0&#47;15</b>
     * @return the values of the field, in ascending order
     */
    static NavigableSet<Integer> parseValues(final String field, final int minimum, final int maximum, final boolean intervalsPermitted) {
        return parseField(field, minimum, maximum, null, intervalsPermitted);
    }

    /**
     * Parses the <b>month</b> field of the schedule, which also accepts month names, like <b>Dec</b>.
     *
     * @param field the field value
     * @return the months of the field, in ascending order
     */
    static NavigableSet<Integer> parseMonths(final String field) {
        return parseField(field, 1, 12, MONTH_NAMES, false);
    }

    /**
     * Parses the <b>dayOfWeek</b> field of the schedule, which also accepts day names, like <b>Sun</b>. Both <b>0</b> and <b>7</b> refer to Sunday,
     * so the values are normalised to <b>0</b> to <b>6</b>.
     *
     * @param field the field value
     * @return the days of the week of the field, in ascending order
     */
    static NavigableSet<Integer> parseDaysOfWeek(final String field) {
        final NavigableSet<Integer> normalised = new TreeSet<>();
        for (final int value : parseField(field, 0, DAYS_IN_WEEK, DAY_NAMES, false)) {
            normalised.add(value % DAYS_IN_WEEK);
        }
        return normalised;
    }

    /**
     * Parses the <b>year</b> field of the schedule.
     *
     * @param field the field value
     * @return the years of the field in ascending order, or an empty {@link NavigableSet} if the field matches every year
     */
    static NavigableSet<Integer> parseYears(final String field) {
        if (EVERY_VALUE.equals(field.trim())) {
            return Collections.emptyNavigableSet();
        }
        return parseField(field, 1, 9999, null, false);
    }

    /**
     * Splits a field of the schedule into its comma-separated tokens.
     *
     * @param field the field value
     * @return the tokens of the field
     */
    static List<String> splitTokens(final String field) {
        final List<String> tokens = new ArrayList<>();
        for (final String token : field.split(",")) {
            final String trimmed = token.trim();
            if (!trimmed.isEmpty()) {
                tokens.add(trimmed);
            }
        }
        return tokens;
    }

    /**
     * Finds the index of the <b>-</b> separating a range, skipping a <b>-</b> which starts a negative day-of-month value.
     *
     * @param token the token to check
     * @return the index of the range separator, or <b>-1</b> if the token is not a range
     */
    static int indexOfRangeSeparator(final String token) {
        for (int i = 1; i < token.length(); i++) {
            if (token.charAt(i) == '-' && token.charAt(i - 1) != ' ') {
                return i;
            }
        }
        return NO_MATCHING_DAY;
    }

    /**
     * Resolves a single token of the <b>dayOfMonth</b> field of the schedule into a day of the month of the supplied candidate. In addition to a
     * numeric value, the token may be:
     * <ul>
     *     <li><b>Last</b>, meaning the last day of the month</li>
     *     <li>a negative value, counting back from the last day of the month</li>
     *     <li><b>Last &lt;day-of-week&gt;</b> or <b>&lt;n&gt;st|nd|rd|th &lt;day-of-week&gt;</b></li>
     * </ul>
     *
     * @param token     the token to resolve
     * @param candidate the candidate whose month defines the available days
     * @return the day of the month, or <b>-1</b> if the token refers to a day which the month does not have
     */
    static int dayOfMonthValue(final String token, final ZonedDateTime candidate) {
        final int lengthOfMonth = candidate.toLocalDate().lengthOfMonth();
        final String value = token.trim();

        if (LAST_VALUE.equalsIgnoreCase(value)) {
            return lengthOfMonth;
        }

        final String[] parts = value.split("\\s+");
        if (parts.length == 2 && DAY_NAMES.containsKey(parts[1].toLowerCase(Locale.UK))) {
            return relativeDayOfWeek(parts[0], parts[1], candidate, lengthOfMonth);
        }

        final int parsed = Integer.parseInt(value);
        if (parsed < 0) {
            return lengthOfMonth + parsed + 1;
        }
        return parsed;
    }

    private static int relativeDayOfWeek(final String ordinal, final String name, final ZonedDateTime candidate, final int lengthOfMonth) {
        final int targetDayOfWeek = DAY_NAMES.get(name.toLowerCase(Locale.UK)) % DAYS_IN_WEEK;
        final List<Integer> days = new ArrayList<>();

        for (int day = 1; day <= lengthOfMonth; day++) {
            final int dayOfWeekForDay = candidate.toLocalDate().withDayOfMonth(day).getDayOfWeek().getValue() % DAYS_IN_WEEK;
            if (dayOfWeekForDay == targetDayOfWeek) {
                days.add(day);
            }
        }

        if (days.isEmpty()) {
            return NO_MATCHING_DAY;
        }

        if (LAST_VALUE.equalsIgnoreCase(ordinal)) {
            return days.get(days.size() - 1);
        }

        final int index = Integer.parseInt(ordinal.replaceAll("\\D", "")) - 1;
        return index >= 0 && index < days.size() ? days.get(index) : NO_MATCHING_DAY;
    }

    private static NavigableSet<Integer> parseField(final String field,
                                                    final int minimum,
                                                    final int maximum,
                                                    final Map<String, Integer> names,
                                                    final boolean intervalsPermitted) {
        final NavigableSet<Integer> values = new TreeSet<>();

        for (final String token : splitTokens(field)) {
            parseToken(token, minimum, maximum, names, intervalsPermitted, values);
        }

        if (values.isEmpty()) {
            throw new IllegalArgumentException(String.format("Invalid schedule field: '%s'", field));
        }
        return values;
    }

    private static void parseToken(final String token,
                                   final int minimum,
                                   final int maximum,
                                   final Map<String, Integer> names,
                                   final boolean intervalsPermitted,
                                   final Collection<Integer> values) {
        if (EVERY_VALUE.equals(token)) {
            addAll(values, minimum, maximum);
            return;
        }

        final int intervalSeparator = token.indexOf('/');
        if (intervalsPermitted && intervalSeparator >= 0) {
            addInterval(token, intervalSeparator, minimum, maximum, names, values);
            return;
        }

        final int rangeSeparator = token.indexOf('-', 1);
        if (rangeSeparator > 0) {
            addRange(token, rangeSeparator, minimum, maximum, names, values);
            return;
        }

        values.add(value(token, names));
    }

    private static void addInterval(final String token,
                                    final int intervalSeparator,
                                    final int minimum,
                                    final int maximum,
                                    final Map<String, Integer> names,
                                    final Collection<Integer> values) {
        final String startToken = token.substring(0, intervalSeparator).trim();
        final int start = EVERY_VALUE.equals(startToken) ? minimum : value(startToken, names);
        final int interval = Integer.parseInt(token.substring(intervalSeparator + 1).trim());

        for (int i = start; i <= maximum; i += interval) {
            values.add(i);
        }
    }

    private static void addRange(final String token,
                                 final int rangeSeparator,
                                 final int minimum,
                                 final int maximum,
                                 final Map<String, Integer> names,
                                 final Collection<Integer> values) {
        final int start = value(token.substring(0, rangeSeparator).trim(), names);
        final int end = value(token.substring(rangeSeparator + 1).trim(), names);

        if (start <= end) {
            addAll(values, start, end);
        } else {
            // A range where the start is greater than the end wraps around the end of the field's range
            addAll(values, start, maximum);
            addAll(values, minimum, end);
        }
    }

    private static void addAll(final Collection<Integer> values, final int from, final int to) {
        for (int i = from; i <= to; i++) {
            values.add(i);
        }
    }

    private static int value(final String token, final Map<String, Integer> names) {
        if (names != null) {
            final Integer named = names.get(token.toLowerCase(Locale.UK));
            if (named != null) {
                return named;
            }
        }
        return Integer.parseInt(token);
    }

    private static Map<String, Integer> monthNames() {
        final Map<String, Integer> names = new LinkedHashMap<>();
        final String[] months = {"jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec"};
        for (int i = 0; i < months.length; i++) {
            names.put(months[i], i + 1);
        }
        return names;
    }

    private static Map<String, Integer> dayNames() {
        final Map<String, Integer> names = new LinkedHashMap<>();
        final String[] days = {"sun", "mon", "tue", "wed", "thu", "fri", "sat"};
        for (int i = 0; i < days.length; i++) {
            names.put(days[i], i);
        }
        return names;
    }
}
