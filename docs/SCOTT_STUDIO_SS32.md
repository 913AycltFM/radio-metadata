# Scott Studio SS32 integration

Radio Metadata receives Scott Studio SS32 now-playing metadata through the documented SS32 TCP/IP output. The connector is a TCP listener; SS32 is configured as the client and sends the XML now-playing document to this server.

## Configure Radio Metadata

1. Add an input and choose **Scott Studio SS32 (Type-E XML over TCP)**.
2. Enter a name and destination station ID.
3. Set the TCP listening port (default **5005**).
4. Save the input. Radio Metadata starts a listener on the configured port.

Each SS32 station/feed needs its own unique listening port and station ID. The listener binds to the application host interface; keep the port reachable only from the trusted automation network. Do not expose it to the public internet. Allow the selected TCP port through the host firewall between SS32 and Radio Metadata.

## Configure Scott Studio SS32

1. Open the SS32 **Now Playing** configuration window.
2. Set **Host Mode** to **Off**.
3. Set **Destination IP Address** to the LAN IP address of the Radio Metadata server.
4. Set **Destination IP Port** to the same port configured in Radio Metadata (default 5005).
5. Under **Routing**, check **Format E** in the **IP** column.
6. Set **Test Version** to **Off**.
7. Save the settings and restart SS32 if required.

This follows the published Scott Studio SS32 Type-E integration instructions: SS32 is the TCP client and Radio Metadata is the host/listener. The SS32 setup article describes the Type-E routing and destination host/port. See [Media Realm's SS32 setup guide](https://www.mediarealm.com.au/articles/metaradio-scott-studio-ss32-nowplaying/).

## XML fields

The parser accepts the SS32 NowPlaying XML structure with Events and SS32Event records. It selects the first valid event at position 0 as the current event, falling back to the first valid event if position zero is absent. The published XML sample contains these fields:

| XML element | Radio Metadata field |
|---|---|
| Title | title (required) |
| Artist | artist |
| Len (MM:SS) | duration, converted to seconds |
| Type | asset type |
| CatId | category ID |
| CutId | cart/cut ID |
| Intro | intro |
| Trivia | trivia |
| SecondsRemaining | seconds remaining |

The connector accepts multiple complete NowPlaying XML documents on one TCP connection, including documents split across TCP packets. Each XML document is limited to 64 KiB; the connection buffer is limited to 256 KiB.

The XML element structure is based on the published SS32/DSM32 Now Playing XML example in the [DEVA SmartGen instruction manual](https://manuals.plus/m/bca32230ecb54f62a96a44e10108862d0b1ce34c65e211c2b129468aa5d479f9.pdf), alongside the Type-E TCP setup described in the [Media Realm guide](https://www.mediarealm.com.au/articles/metaradio-scott-studio-ss32-nowplaying/). SS32/DSM32 versions and export configurations can vary; confirm the sample fields against the XML emitted by the station.

## Troubleshooting

- Confirm the destination IP is the Radio Metadata server's LAN address, not 127.0.0.1 unless SS32 and Radio Metadata run on the same host.
- Confirm the SS32 destination port exactly matches the configured listener port.
- Confirm Host Mode Off, Format E selected under IP routing, and Test Version Off.
- Check the Radio Metadata service log for listener startup, port conflicts, or rejected XML messages.
- Use a unique port for each configured SS32 station. A port already used by another Radio Metadata TCP input cannot be shared.

## Scope and verification

This connector handles now-playing metadata only. It does not transfer or encode audio, control the playout system, or transmit RF.

Automated tests cover representative SS32 XML parsing, current-event selection, duration conversion, split TCP packets, repeated XML documents, validation, and input configuration. Live interoperability with a physical Scott Studio SS32 installation has not yet been verified. WideOrbit Radio Automation is a separate compatibility target; this connector does not claim WideOrbit support.
