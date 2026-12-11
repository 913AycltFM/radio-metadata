# Myriad OCP Pro input

Radio Metadata supports two Myriad-related paths:

1. **Myriad OCP Pro TCP/IP output** — the native OCP template workflow. This is the preferred Myriad OCP integration.
2. **Myriad Playout Billboard XML file** — a separate file-polling option that does not require OCP Pro.

## Myriad OCP Pro TCP/IP output

The TCP receiver accepts the MetaRadio-compatible `<MetaRadioNow>` XML template populated by OCP tags. The field names and OCP tag variables below are based on the publicly shared MetaRadio Myriad OCP template:

```xml
<?xml version="1.0"?>
<MetaRadioNow>
  <Title><OCP_NOW_ITEMTITLE></Title>
  <Artist><OCP_NOW_ARTISTNAMES></Artist>
  <Duration><OCP_NOW_DURATIONSECS></Duration>
  <StartTimestamp><OCP_SPECIAL_NOW_yyyy-mm-dd hh:nn:ss></StartTimestamp>
  <Type><OCP_NOW_ITEMTYPEDESCRIPTION_1></Type>
  <PlayoutId><OCP_NOW_ITEMNUMBER></PlayoutId>
</MetaRadioNow>
```

### Configure Radio Metadata

1. Open **Inputs** and add **Myriad OCP Pro MetaRadioNow XML (TCP push)**.
2. Enter the destination station ID used by your Radio Metadata outputs.
3. Set the TCP listener port (default **3604**) and save.
4. Ensure the Radio Metadata host firewall allows inbound TCP on that port from the Myriad OCP computer only.

### Configure Myriad OCP Pro

1. In OCP Pro, open the service for the station.
2. Add an **IP / Serial** output and select TCP/IP as the transport.
3. Use the Radio Metadata server's reachable IP address or DNS name and the listener port configured above.
4. Create an XML template using the exact `MetaRadioNow` structure above and select it as the output template.
5. Enable the output and verify that a new current item is delivered when the Myriad log advances.

The template's standard fields are:

| XML element | OCP tag | Radio Metadata field |
| --- | --- | --- |
| `Title` | `OCP_NOW_ITEMTITLE` | Current title (required) |
| `Artist` | `OCP_NOW_ARTISTNAMES` | Artist |
| `Duration` | `OCP_NOW_DURATIONSECS` | Duration in seconds |
| `StartTimestamp` | `OCP_SPECIAL_NOW_yyyy-mm-dd hh:nn:ss` | Original Myriad start-time text |
| `Type` | `OCP_NOW_ITEMTYPEDESCRIPTION_1` | Asset type / item description |
| `PlayoutId` | `OCP_NOW_ITEMNUMBER` | Playout record identifier |

Radio Metadata also accepts an optional `Album` element if your own OCP template can populate it. The stock template above does not include album data.

### Network security

- The OCP Pro TCP listener is plain TCP, not TLS.
- Keep the listener on a trusted studio LAN or VPN.
- Restrict the firewall rule to the Myriad OCP computer's IP address.
- Do not expose the listener directly to the public internet.
- The receiver accepts bounded XML messages up to 64 KiB and supports multiple `MetaRadioNow` documents on a connection.

## Myriad Playout Billboard XML file option

If you do not have OCP Pro, add **Myriad Playout Billboard XML file (polling)** instead. In Myriad Playout Station Settings, enable **Write Now Playing to a Billboard file** on the OCP tab. Point Radio Metadata to the generated XML file and configure the field mapping to match the actual file created by your Myriad installation.

The Billboard file's exact element structure should be verified from the file produced by your own Myriad Playout version; the file connector deliberately retains configurable field mapping rather than assuming the OCP TCP template's XML schema.

## Verification status

The TCP parser and listener are covered by automated tests for the published MetaRadioNow template shape, XML entity/CDATA handling, duration parsing, missing titles, malformed XML, split TCP chunks, payload-size limits, station routing, and saved port configuration.

The public template provides the message structure, but the final interoperability check still requires sending a real OCP Pro output from a running Myriad system. The TCP listener is implemented; it is not described as vendor-certified.
