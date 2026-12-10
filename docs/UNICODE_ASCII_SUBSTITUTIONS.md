# Unicode and ASCII Text Substitutions

Radio Metadata can normalize metadata for legacy destinations that accept only
printable ASCII. This is configured through the existing station-aware Data Rules
pipeline, so substitutions are applied before HTTP and matching RDS output delivery.

## Enable ASCII transliteration

1. Open **Data Rules** in the dashboard.
2. Add a rule and choose the station ID, or use `*` for all stations.
3. Choose the metadata field (artist, title, album, artwork URL, next track,
   duration, or asset type).
4. Select **Transliterate Unicode to ASCII**.
5. Set its priority and enable it.

The action decomposes accented Latin characters and applies readable substitutions
for common characters that do not decompose, including ß, Æ, Œ, Ø, Ł, thorn,
curly quotes, typographic dashes, ellipses, bullets, and common symbols. Unsupported
non-ASCII characters are omitted. Existing printable ASCII is preserved.

## Custom substitutions

For station-specific or field-specific custom mappings, add a **Replace text** rule.
Enter the exact Unicode text in **Find text** and the desired output in **Replace
text**. For example, replace a station's custom logo/brand glyph or a special
character with the ASCII spelling expected by a legacy encoder. Use separate rules
for separate substitutions and order them by priority.

## Preview before delivery

Use the rule's **Preview** action to test sample metadata. The preview reports the
transformed metadata and applied rule IDs without sending anything to an output.
Rules are applied in priority order and can be global or station-specific.
