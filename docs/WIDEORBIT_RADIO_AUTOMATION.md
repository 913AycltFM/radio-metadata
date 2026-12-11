# WideOrbit Radio Automation input

Radio Metadata supports WideOrbit (WO Automation for Radio) now-playing metadata through either the documented XML file export or XML-over-TCP push workflow.

## Supported event types

- **Start Play** — current item metadata. Required.
- **Stack Change** — upcoming item metadata. Optional; when configured, its title updates the current station's `next_title` field.

The adapter reads the documented `<nowplaying>` XML document and maps `title`, `artist`, `duration`, `media_type`, `category`, and `cart`. WideOrbit's example duration is expressed in milliseconds; Radio Metadata converts it to seconds.

## Option A: XML file export

1. In Radio Metadata, add **WideOrbit Radio Automation** and choose **XML file export (polling)**.
2. Enter the destination station ID.
3. Set the absolute path to the Start Play XML file, for example `/mnt/wideorbit/wo_startplay.xml`.
4. Optionally set a separate Stack Change XML file, for example `/mnt/wideorbit/wo_stackchange.xml`.
5. Ensure the Radio Metadata service account can read both files. If WideOrbit runs on Windows and Radio Metadata runs on Linux, use a Windows network share mounted on the Linux host.
6. In WideOrbit Central Server Configuration, create an Event Driver with:
   - Event Export Trigger: **Start Play**
   - Output: **All Outputs**
   - Media Type: **ALL**
   - Export Type: **XML**
7. Create an Event Rule Set Mapping for the selected Device Server and Radio Station. Choose the Start Play Event Driver, set Mapping Type to **File**, and use the exact Now Playing file path configured in Radio Metadata.
8. For upcoming metadata, create a second Event Driver with Event Export Trigger **Stack Change** and Export Type **XML**. Map it to the optional upcoming XML file.

### File replacement behavior

WideOrbit installations may append each event to the XML file instead of replacing it. The integration guide documents the Device Server setting `behavior_code = 1;` in the relevant file-writer block in `C:\DeviceServer\ddserver.cfg` to make the file replace its contents. Apply this only to the matching file-writer configuration and follow the station's normal change/restart procedure for the WOAR Device Server service.

## Option B: TCP/XML push

1. In Radio Metadata, add **WideOrbit Radio Automation** and choose **TCP/XML push**.
2. Enter the destination station ID.
3. Set the Now Playing listening port (default `12345`). Optionally set a different Stack Change port (default `12346`).
4. Save the input. Radio Metadata starts the TCP listeners for the enabled input.
5. In WideOrbit Central Server Configuration, open **Devices → Ports** and create a port for Start Play:
   - Host Name: the LAN IP address of the Radio Metadata server
   - Port Number: the Now Playing listening port
   - Connection Timeout: `10`
   - Write Only: `true`
6. Create a second Device Server port for Stack Change if using upcoming metadata.
7. Create the Start Play and optional Stack Change XML Event Drivers as described above.
8. Under **Event Rule Set Mappings**, map each Event Driver to its corresponding TCP Port. Set **Radio Automation System is: Client** and select the matching remote port.

WideOrbit is the TCP client; Radio Metadata listens for the incoming XML. The listener accepts repeated `<nowplaying>` documents on a connection and reconnects are handled by the sender.

## XML example

The Start Play event uses WideOrbit's standard XML message shape:

```xml
<nowplaying>
  <sched_time>56904606</sched_time>
  <air_time>57128000</air_time>
  <stack_pos></stack_pos>
  <title>Song Title Goes Here</title>
  <artist>Song Artist Goes Here</artist>
  <trivia></trivia>
  <category>MUS</category>
  <cart>1234</cart>
  <intro>5</intro>
  <end></end>
  <station>WABC</station>
  <duration>160143</duration>
  <media_type>SONG</media_type>
  <milliseconds_left></milliseconds_left>
</nowplaying>
```

Radio Metadata stores `title` and `artist`, converts `duration` from milliseconds to seconds, and uses `media_type` (or `category` when media_type is absent) as the asset type. The `station` field in the XML is retained as source context; the destination station ID is the station ID configured in Radio Metadata.

## Limits and behavior

- XML documents are limited to 64 KiB; TCP receive buffers are limited to 256 KiB.
- The XML root must be `nowplaying`, and a non-empty `title` is required.
- File mode polls the current XML file using the configured input polling interval.
- TCP mode uses a listener per configured event type. Use different ports for Start Play and Stack Change.
- Upcoming events update `next_title` without creating a second song-history entry.
- This is a metadata connector only. It does not control WideOrbit playout or transmit audio/RF.

## Verification status

Automated tests cover configuration validation, XML parsing, duration conversion, current-track history and dispatch, upcoming-track updates, and file-based current/upcoming parsing.

The XML shape and file/TCP configuration workflow are documented in the MetaRadio/WideOrbit integration guide. A live WO Automation for Radio installation has not yet been used for interoperability testing; hardware/vendor certification is not claimed.

## Reference

- [WideOrbit Radio Automation: Connecting Now-Playing Song Data](https://www.mediarealm.com.au/articles/wideorbit-radio-automation-connecting-now-playing-song-data/)
