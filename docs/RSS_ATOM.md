# RSS / Atom input

Radio Metadata can poll an RSS or Atom feed and use one entry as metadata. This is a general feed reader, not a real-time playout-system protocol. It is suitable only when the feed publisher exposes entries that represent the station metadata you want to publish; ordinary news or podcast feeds will not automatically identify the song currently on air.

## Configure

1. Open **Input Systems** and add **RSS / Atom feed (polling)**.
2. Enter a name and the full HTTP or HTTPS feed URL.
3. Set the polling interval. The supported range is 1–300 seconds.
4. Configure the field mapping as a JSON object. The default mapping is:
   
   ```json
   {
     "artist": "author",
     "title": "title",
     "album": "category",
     "art": "image"
   }
   ```

5. Select **Test connection** before saving. The test reads the feed without adding a song-history record.

## Feed formats and entry selection

The reader supports RSS 2.0 `channel/item`, RSS 1.0/RDF `item`, and Atom `feed/entry` documents. XML element names are matched without requiring a particular namespace prefix, so a Dublin Core element such as `dc:creator` can be mapped as `creator` or used as the author fallback.

When one or more entries contain a recognized date, Radio Metadata selects the entry with the newest available timestamp. It recognizes RSS `pubDate` and common `date` fields, plus Atom `updated` and `published`. If no entry has a parseable date, it uses the first entry in the feed. Atom itself does not assign meaning to entry order, so dated entries are preferred.

Atom entry authors are read from the entry's `author/name`; when an entry has no author, the feed-level Atom author is used. Dublin Core `creator` is also accepted as an author fallback.

## Field mapping

The mapping keys are Radio Metadata fields; values are element names from the selected entry. For example:

```json
{
  "title": "title",
  "artist": "creator",
  "album": "category",
  "art": "image",
  "duration": "duration"
}
```

Common entry elements include:

- `title` — required metadata title.
- `author` or `creator` — artist, presenter, or author text.
- `category` — optional category/album text.
- `description` or `summary` — descriptive text.
- `duration` — optional duration in seconds.
- `image` — image URL text, where provided.

Artwork URLs in RSS `enclosure`, Media RSS `thumbnail`/`content`, and Atom enclosure-link attributes are recognized as image fallbacks. The connector records the URL; it does not download the enclosure media file.

## Limits and behavior

- Feed response body limit: 256 KiB.
- Feed requests use the configured input polling interval.
- A successful read requires a non-empty mapped title.
- Empty feeds, malformed XML, HTTP errors, oversized responses, or missing titles leave the input offline and report an error.
- RSS/Atom feeds can be cached or updated less frequently than the configured poll interval. Polling more often does not make the publisher update its feed more frequently.
- Feed entry dates describe publication or modification, not necessarily the start time of a song or live playout event.

RSS 2.0 describes item dates and GUIDs as optional fields; Atom 1.0 defines entry titles and publication/update metadata. Radio Metadata uses dates for choosing a current candidate, but it does not treat an RSS GUID as proof that an entry is currently on air.

## Compatibility note

This connector is a generic syndication-feed input. It is not a certified integration with a specific radio automation system and should not be described as live playout metadata unless the station's feed publisher documents that behavior.
