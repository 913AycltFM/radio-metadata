# iMediaTouch (OMT) input

## Overview

Radio Metadata reads the iMediaTouch On-Air **XML file export**. This is a file-based input, not an API, TCP listener, or UDP receiver. iMediaTouch's On-Air software can export XML containing the current playout item and associated metadata. The documented playlist structure uses a `PlayList` root with one or more `Entry` elements.

A representative current-item entry from iMedia's published interface documentation is:

```xml
<?xml version="1.0" encoding="ISO-8859-1" ?>
<PlayList>
  <Entry Event="00" Type="Playing" Category="COM" Id="2587"
         Title="CLEARANCE OFFER" Artist="ACCESS FURNITURE"
         Album="" Composer="" MusicId="" Duration="58000"
         StartTime="Thu Feb 14 10:02:13 2008" />
</PlayList>
```

The example is a commercial, not a music track. It demonstrates why `Category` and the playing-state attributes matter: stations may want to filter commercials, IDs, sweepers, or other non-music items rather than treating every current item as a song.

## Configure iMediaTouch On-Air

1. Open iMediaTouch On-Air and open its configuration.
2. Open the **Internet** configuration section.
3. Find the XML output/file settings (the exact labels can vary by software version).
4. Set an output file path on the iMediaTouch computer, for example `C:\NowPlaying\imediatouch.xml`.
5. Enable the XML file output, save the configuration, and restart/refresh On-Air if required by the installed version.
6. Confirm that the file is created and updated while an item is playing.

The published iMediaTouch/MetaRadio setup walkthrough specifically notes that the XML file path must be on the local hard drive of the iMediaTouch machine, rather than directly on a network share. If Radio Metadata runs on another computer, expose the completed file through a read-only Windows share and make that share available to the Linux host (for example, by mounting it). The `radiometa` service account must have read permission. Do not configure the playout software to write directly to a network share unless the installed iMediaTouch version's own documentation explicitly supports that arrangement.

## Configure Radio Metadata

1. Open **Input Systems** and add an input.
2. Select **iMediaTouch (OMT)**.
3. Give the input a station-specific name.
4. Enter the full path to the exported XML file as seen by the Radio Metadata server. For a mounted Windows share, use the Linux mount path, not the original Windows drive-letter path.
5. Choose a polling interval between 1 and 300 seconds and save.

For multiple iMediaTouch stations, use a distinct XML file for each station and create a separate Radio Metadata input for each file.

## XML fields

The published XML example and interface notes identify these fields:

| XML attribute | Meaning |
| --- | --- |
| `Event` | Event sequence/state identifier; the current item in the documented single-packet output is `00`. |
| `Type` | Item state, such as `Playing`, `Not Played`, or `Played` in playlist exports. |
| `Category` | iMediaTouch category, useful for distinguishing music from commercials and other assets. |
| `Id` | Library item identifier. |
| `Title` | Item title. |
| `Artist` | Artist or associated item information. |
| `Album` | Album metadata, when populated. |
| `Composer` | Composer metadata, when populated. |
| `MusicId` | Music identifier, when populated. |
| `Duration` | Duration in milliseconds in the published example. |
| `StartTime` | Playout start time as a text timestamp in the published example. |

The input should use the active/playing entry, not a queued future item or a previously played entry. Empty optional attributes are normal. A station should validate its own export file and asset categories before enabling automatic metadata distribution.

## Troubleshooting

- **File not found:** check the exact path configured in Radio Metadata and confirm the file exists on the Linux host.
- **Permission denied:** verify the mount/share is available after boot and that the `radiometa` service account can read the file.
- **Stale metadata:** confirm iMediaTouch is refreshing the XML output during playout and that the file is not a one-time static export.
- **Commercials or IDs appear as songs:** use the `Category` value with Radio Metadata Data Rules to filter the station's non-music categories. Do not assume category codes are identical across stations.
- **No current item:** inspect the XML for an `Entry` with `Type="Playing"` and the expected current event. Confirm the export is enabled in the On-Air Internet/XML configuration.

## File export versus network output

iMediaTouch documentation also describes an **XML Commercial Substitution (single packet)** output sent to a configured transmitter IP address. That is a separate network-oriented workflow used by downstream transmitter/streaming integrations. It does not establish a generic XML-over-UDP receiver protocol for Radio Metadata, so this input guide covers the documented XML file workflow only. Do not point a UDP listener at the iMediaTouch output or guess a port/framing format.

## References

- [iMediaTouch current playout XML capability](https://www.imedia.software/imediatouch/) — vendor product page describing XML output of current title, artist, and album.
- [iMediaTouch On-Air XML example and field descriptions](https://www.imedia.software/wp-content/uploads/2025/06/Ad-Replacement-Software-Interfacing.docx) — vendor interface document showing the `PlayList/Entry` structure, attributes, event state, and duration units.
- [Configuring iMediaTouch Now-Playing XML Data](https://www.mediarealm.com.au/articles/metaradio-imediatouch-now-playing/) — step-by-step file export and shared-file deployment guidance.
- [Futuri OMT/iMediaTouch Now Playing Export](https://futurimedia.freshdesk.com/support/solutions/articles/44001312287-advanced-automation-integration-now-playing-from-omt-imediatouch-futuri-streaming-) — separate XML commercial-substitution single-packet transmitter workflow.
- [Pira: Media Touch XML metadata](https://pira.cz/rds/show.asp?art=guide_text_16) — confirms the `PlayList/Entry` path and `Title`, `Artist`, and `Category` attributes in a real-world consumer.
