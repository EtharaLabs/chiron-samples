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

package me.zodac.folding.rest.exception;

import com.fasterxml.jackson.core.JsonLocation;
import com.fasterxml.jackson.core.JsonProcessingException;
import com.fasterxml.jackson.databind.exc.InvalidFormatException;
import com.fasterxml.jackson.databind.exc.MismatchedInputException;
import org.springframework.http.converter.HttpMessageNotReadableException;

/**
 * Utility class which describes why a request payload could not be read as the JSON object an endpoint expects.
 */
final class UnreadablePayloadDescriber {

    private UnreadablePayloadDescriber() {

    }

    /**
     * Describes the cause of an {@link HttpMessageNotReadableException}.
     *
     * @param e the {@link HttpMessageNotReadableException} to describe
     * @return the description of the failure
     */
    static String describe(final HttpMessageNotReadableException e) {
        final Throwable cause = e.getCause();

        if (cause instanceof InvalidFormatException) {
            final InvalidFormatException invalidFormat = (InvalidFormatException) cause;
            return String.format("JSON deserialization error: unable to read value '%s' as type: %s%s",
                escaped(invalidFormat.getValue()), invalidFormat.getTargetType().getName(), locationOf(invalidFormat));
        }

        if (cause instanceof MismatchedInputException) {
            final MismatchedInputException mismatchedInput = (MismatchedInputException) cause;
            final Class<?> targetType = mismatchedInput.getTargetType();
            return String.format("JSON deserialization error: unable to read JSON into type: %s%s",
                targetType == null ? "unknown" : targetType.getName(), locationOf(mismatchedInput));
        }

        if (cause instanceof JsonProcessingException) {
            final JsonProcessingException jsonProcessing = (JsonProcessingException) cause;
            return String.format("JSON deserialization error: invalid JSON%s", locationOf(jsonProcessing));
        }

        return "JSON deserialization error: no readable payload supplied";
    }

    /**
     * The description is sent as HTML, so any value taken from the payload has its markup escaped.
     *
     * @param value the value from the payload
     * @return the escaped value
     */
    private static String escaped(final Object value) {
        return String.valueOf(value)
            .replace("&", "&#x26;")
            .replace("<", "&#x3C;")
            .replace(">", "&#x3E;")
            .replace("\"", "&#x22;")
            .replace("'", "&#x27;");
    }

    private static String locationOf(final JsonProcessingException e) {
        final JsonLocation location = e.getLocation();
        if (location == null) {
            return "";
        }

        return String.format(" at (line no=%s, column no=%s, offset=%s)",
            location.getLineNr(), location.getColumnNr(), location.getCharOffset());
    }
}
