package net.vantage.report.io;

import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.regex.Matcher;
import java.util.regex.Pattern;

/** Reads a seed array of objects with scalar fields. */
public final class FlatJsonReader {
    private static final Pattern TOKEN = Pattern.compile(
            "\\s*(?:\"((?:[^\"\\\\\\p{Cntrl}]|\\\\(?:[\"\\\\/bfnrt]|u[0-9a-fA-F]{4}))*)\""
            + "|(-?(?:0|[1-9][0-9]*)(?:\\.[0-9]+)?(?:[eE][+-]?[0-9]+)?|true|false|null|[\\[\\]{},:]))");
    private static final Pattern ESCAPE = Pattern.compile("\\\\(u[0-9a-fA-F]{4}|.)");

    private final String json;
    private final Matcher tokens;
    private int offset;

    private FlatJsonReader(String json) {
        this.json = json;
        this.tokens = TOKEN.matcher(json);
    }

    public static List<Map<String, String>> read(Path path) throws IOException {
        return new FlatJsonReader(Files.readString(path)).readArray();
    }

    private List<Map<String, String>> readArray() {
        List<Map<String, String>> rows = new ArrayList<>();
        expect("[");
        if (!take("]")) {
            do {
                rows.add(readObject());
            } while (take(","));
            expect("]");
        }
        if (!json.substring(offset).isBlank()) {
            throw invalid();
        }
        return rows;
    }

    private Map<String, String> readObject() {
        Map<String, String> fields = new LinkedHashMap<>();
        expect("{");
        if (!take("}")) {
            do {
                String key = quoted();
                expect(":");
                match();
                String value = tokens.group(1);
                if (value != null) {
                    fields.put(key, decode(value));
                } else {
                    String scalar = tokens.group(2);
                    if (scalar.length() == 1 && "[]{},:".contains(scalar)) {
                        throw invalid();
                    }
                    fields.put(key, "null".equals(scalar) ? null : scalar);
                }
            } while (take(","));
            expect("}");
        }
        return fields;
    }

    private boolean take(String expected) {
        if (tokens.region(offset, json.length()).lookingAt() && expected.equals(tokens.group(2))) {
            offset = tokens.end();
            return true;
        }
        return false;
    }

    private void expect(String expected) {
        if (!take(expected)) {
            throw invalid();
        }
    }

    private String quoted() {
        match();
        String value = tokens.group(1);
        if (value == null) {
            throw invalid();
        }
        return decode(value);
    }

    private void match() {
        if (!tokens.region(offset, json.length()).lookingAt()) {
            throw invalid();
        }
        offset = tokens.end();
    }

    private IllegalArgumentException invalid() {
        return new IllegalArgumentException("invalid flat seed JSON near character " + offset);
    }

    private static String decode(String value) {
        return ESCAPE.matcher(value).replaceAll(escape -> {
            String code = escape.group(1);
            switch (code) {
                case "b": return "\b";
                case "f": return "\f";
                case "n": return "\n";
                case "r": return "\r";
                case "t": return "\t";
                default:
                    return Matcher.quoteReplacement(code.length() == 1 ? code
                            : String.valueOf((char) Integer.parseInt(code.substring(1), 16)));
            }
        });
    }
}
