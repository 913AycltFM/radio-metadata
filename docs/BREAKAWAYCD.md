# BreakawayCD MQTT input

## Status

**Implemented: configurable MQTT JSON subscriber.** This provides the transport and mapping needed to receive a JSON now-playing message from a BreakawayCD MQTT topic. It is not yet a verified plug-and-play BreakawayCD profile because the vendor's public documentation does not publish the exact topic name, JSON schema, or active-deck selection semantics.

## Configure in Radio Metadata

1. Open **Input Systems** and add an input named for the BreakawayCD source.
2. Select **BreakawayCD (MQTT JSON topic)**.
3. Enter the destination station ID used by your Radio Metadata outputs.
4. Enter the MQTT broker host, port, and exact topic from the BreakawayCD configuration. The default port shown is 1883; use the port configured by your installation.
5. If the broker requires authentication, enter both username and password. Enable TLS when the broker is configured for TLS.
6. Choose the subscription QoS (0, 1, or 2).
7. Map the JSON keys to Radio Metadata fields. Nested keys use dot notation, such as `track.artist` and `track.title`. The title mapping is required.
8. Save the input and enable it. The input becomes online after a valid mapped message is received.

The password is stored in the private input configuration. When editing an existing input, leave the password blank to retain the saved password.

## Supported mapped fields

| Radio Metadata field | Purpose |
|---|---|
| artist | Artist or performer |
| title | Track title (required) |
| album | Album |
| art | Artwork URL |
| duration | Duration in seconds or a supported time string |
| asset_type | Content type; defaults to Music |
| dj | DJ / presenter |
| next_title | Upcoming title |

The payload must be a UTF-8 JSON object. Each mapping value is a dot-separated path through nested JSON objects. Arrays are not currently traversed.

## Protocol boundary

The official BreakawayCD product information confirms an MQTT data topic, an integrated MQTT server, and HTTP GET now-playing output. It does not publish the actual topic name, payload schema, authentication behavior, or how the active/on-air deck is identified when multiple decks are loaded.

For that reason, Radio Metadata does not invent a BreakawayCD topic or claim that a guessed field mapping is vendor-certified. Obtain the exact topic and one representative JSON message from the installation, then enter those values in the connector. If the payload contains multiple deck states, map only the active/on-air deck's fields.

The MQTT connection runs continuously in the background and reconnects when the broker or input configuration changes. Keep the broker reachable from the Radio Metadata server and restrict network access to trusted systems.

## References

- [BreakawayCD official product page](https://www.breakawaysoftware.com/breakawaycd) — documents MQTT now-playing topic, HTTP GET output, and the built-in MQTT server.
- [BreakawayCD product listing](https://www.breakawaysoftware.com/store/p/breakawaycd-3-deck-professional-cd-player-r7fbx) — describes external metadata integration.
