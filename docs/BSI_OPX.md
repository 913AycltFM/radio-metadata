# BSI OpX integration

Radio Metadata includes a dedicated BSI OpX input for TCP/IP PAD delivery and XML file export.

## TCP/IP PAD push

1. Create an input and choose **BSI OpX (TCP/XML PAD or XML file)**.
2. Set **Metadata delivery method** to **TCP/IP PAD push**.
3. Enter the destination station ID and TCP listening port (default `3605`).
4. Configure the OpX PAD metadata output to send to the Radio Metadata server's LAN IP address and the selected port.
5. Allow inbound TCP from the OpX machine on that port. Keep it on a trusted network; do not expose it to the public internet.

The listener accepts one XML document per TCP connection, up to 64 KiB. Each accepted message is parsed and dispatched immediately.

## XML file export

1. Choose **XML file export**.
2. Enter the absolute path of the XML file written by OpX.
3. Ensure the Radio Metadata service account can read the file.
4. Set the polling interval.

## XML field mapping

XML element paths are configurable because station export templates can differ. The default mapping expects simple element names:

```json
{
  "artist": "artist",
  "title": "title",
  "album": "album",
  "duration": "duration",
  "art": "art",
  "asset_type": "type",
  "dj": "dj",
  "next_title": "next_title"
}
```

Paths are relative to the XML root, support slash-separated nested elements, and ignore XML namespaces. The mapped **title** element is required. Duration accepts seconds, milliseconds, or `HH:MM:SS`.

## Verification status

Automated tests use representative XML fixtures and exercise both TCP delivery and file polling. They verify parsing, field mapping, duration normalization, history capture, and dispatch. Live compatibility has not been tested against an OpX installation. Confirm the exact exported XML element paths and TCP message behavior with the station's OpX configuration before production use.
