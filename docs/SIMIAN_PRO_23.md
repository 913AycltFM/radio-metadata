# BSI Simian Pro 2.3 integration

Radio Metadata reads the XML file produced by Simian Pro 2.3's Dynamic HTML feature. Simian writes the current item into a configured destination file; Radio Metadata polls that file and records changes for the selected station.

## Configure Radio Metadata

1. Add an input and choose **BSI Simian Pro 2.3 Dynamic HTML XML file**.
2. Enter an input name and destination station ID.
3. Enter the absolute path to the generated XML destination file as seen by the Radio Metadata server.
4. Set the polling interval (the default is 15 seconds), then save.
5. Ensure the Radio Metadata service account has read access to the file.

If Simian runs on a different Windows computer, place the output in a network share mounted on the Radio Metadata server. Enter the mounted Linux path, not a Windows drive-letter path.

## Configure Simian Pro 2.3

1. Stop playback before changing the Program Options settings.
2. Open **Tools → Program Options → HTML**.
3. Enable one of the **Dynamic HTML** slots.
4. Set the template filename and destination filename. The destination must be the same file configured in Radio Metadata (or the Windows-side path that maps to the server's mounted share).
5. Use the XML template below, populated with Simian's documented HTML macros.
6. Save the options and resume playback.

Example template:

```xml
<?xml version="1.0"?>
<MetaNow>
  <Type><![CDATA[<!--BSICATEGORY-->]]></Type>
  <StartTimestamp><![CDATA[<!--BSIDATE--> <!--BSITIME-->]]></StartTimestamp>
  <Duration><![CDATA[<!--BSILENGTH-->]]></Duration>
  <Title><![CDATA[<!--BSITITLE-->]]></Title>
  <Artist><![CDATA[<!--BSIARTIST-->]]></Artist>
  <Album><![CDATA[<!--BSIALBUM-->]]></Album>
  <Filename><![CDATA[<!--BSICURRENTFILE-->]]></Filename>
</MetaNow>
```

The example follows the published Simian Pro 2.3 Dynamic HTML workflow. The XML template is user-configurable in Simian; preserve the element names above unless the Radio Metadata parser is updated to match a different template.

## Field mapping

| XML element | Radio Metadata field |
|---|---|
| Type | asset type |
| StartTimestamp | retained as source timestamp text |
| Duration | duration in seconds (supports MM:SS, HH:MM:SS, or numeric seconds) |
| Title | title (required) |
| Artist | artist |
| Album | album |
| Filename | source filename |

Radio Metadata uses the time it reads the file as the received/played timestamp. The Simian StartTimestamp is retained separately as `played_at_text`; automatic conversion to an absolute timestamp is not claimed because the XML example does not carry an explicit timezone.

The XML file is limited to 256 KiB. Files must be UTF-8 (an optional UTF-8 BOM is accepted). The reader tolerates XML namespaces on the root and mapped child elements.

## Optional Simian network metadata output

Simian Pro 2.3 also documents template-based PAD metadata output over TCP or UDP. That is a separate integration mode from this file connector. This initial Radio Metadata connector does not claim to receive or parse arbitrary Simian TCP/UDP PAD packets. The documented file workflow is the first supported path; network transport can be added after the packet framing and template delivery behavior are verified with a real Simian feed.

## Troubleshooting

- Confirm Simian playback was stopped while enabling/configuring the Dynamic HTML slot.
- Confirm the destination filename matches the configured path and the file updates when the on-air item changes.
- Confirm the service account can read the file and every parent directory.
- Check that the generated file is valid XML with a `MetaNow` root and a non-empty `Title`.
- For a separate Windows Simian host, confirm the network share is mounted and readable by the service account.

## Scope and verification

This connector reads now-playing metadata only. It does not transfer audio, control Simian playback, or transmit RF. Automated tests cover representative XML parsing, namespace handling, field mapping, duration conversion, malformed/empty data, file-size limits, and input validation. Live interoperability with a physical Simian Pro 2.3 installation has not yet been verified.

References:
- [Media Realm: BSI Simian setup for now-playing XML](https://www.mediarealm.com.au/articles/metaradio-bsi-simian-nowplaying/)
- [BSI Simian 2.3 Pro manual](https://www.bsiusa.com/support/PDF/Simian230Pro.pdf)
- [BSI Simian version comparison](https://www.bsiusa.com/simian-version-comparison/)
