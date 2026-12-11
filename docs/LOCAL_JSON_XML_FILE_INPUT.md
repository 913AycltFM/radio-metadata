# Local JSON / XML file input

## Overview

The Local JSON / XML File connector polls a metadata file that is already being written by a playout, automation, or metadata application. It is intended for a station that has a documented JSON or XML now-playing export but does not need a dedicated vendor-specific connector.

This connector is a **file reader**. It does not create the export file, control the playout system, accept network connections, or write metadata back to the source application.

## Prepare the source file

1. Configure the source application to write its now-playing metadata to a local file.
2. Prefer an export that is rewritten or atomically replaced whenever the current item changes.
3. Confirm the file is valid JSON or XML and contains the current item—not only a playlist, log history, or upcoming queue.
4. Keep a copy of a representative file so its actual structure can be inspected before configuring the field mapping.
5. Ensure the file is readable by the operating-system account running Radio Metadata.

Do not point the connector at a media playlist or a historical play log and assume it represents the live item. If the source writes only a playlist or log, use a dedicated parser or a documented export that clearly identifies the current item.

## Configure Radio Metadata

1. Open **Input Systems** and choose **Add Input**.
2. Select **Local JSON / XML File**.
3. Enter a descriptive name for the source and station.
4. Enter the full path to the file as seen by the Radio Metadata server.
5. Select the file format that matches the actual export, JSON or XML.
6. Configure the metadata field paths using the structure and field names in the source file. Map at least the artist and title fields when those values are available; map album, artwork, duration, or other optional values only when the file actually provides them.
7. Choose a polling interval from 1 to 300 seconds and save the input.

Field names and paths are source-specific. Do not copy paths from another station's file unless the XML/JSON structure is identical. If the file is nested, the configured path must follow the nesting shown in the real sample.

## Linux and Windows file access

Radio Metadata commonly runs as the restricted `radiometa` service account on Linux. If the source application runs on a Windows playout computer:

1. Configure the playout application to write the export to a local folder on its own computer.
2. Share that folder read-only on the network.
3. Mount the share on the Linux Radio Metadata host.
4. Grant the `radiometa` account read and directory-traversal permission.
5. Enter the mounted Linux path in the input configuration.

For example, if the Windows export is shared as `\\PLAYOUT-PC\NowPlaying\current.json` and mounted at `/mnt/playout-nowplaying`, configure `/mnt/playout-nowplaying/current.json`. The example is illustrative; use the actual share and mount path from the station.

Avoid granting Radio Metadata write access to the playout computer's export folder when read access is sufficient. Keep network shares and credentials private, and ensure the mount is available after server reboot before the Radio Metadata service starts polling.

## Safe file-writing practices

The source application should avoid exposing a partially written document to the poller. Prefer a source feature that writes to a temporary file and renames it into place, or otherwise guarantees a complete file before updating it. If the source rewrites a file in place, a poll can coincide with the write; a transient parse failure should be investigated by checking whether the source produces complete, well-formed files.

Use a reasonable file size and avoid pointing the connector at untrusted paths. Do not place credentials, private listener information, or unrelated personal data in a metadata export.

## Troubleshooting

- **File not found:** verify the exact path from the Radio Metadata host, not just from the playout computer.
- **Permission denied:** check file permissions, parent-directory traversal permissions, share permissions, and the service account's access.
- **Invalid JSON/XML:** validate the actual file and confirm that the source has finished writing it.
- **Artist or title is blank:** inspect the real file and correct the configured field path; field names and nesting are not universal.
- **Old track remains displayed:** confirm that the source updates the file on each item change and that the configured polling interval is appropriate.
- **Upcoming or historical item is displayed:** use the source's explicit current/playing record rather than the next item or most recent historical record.
- **Works manually but not after reboot:** ensure the network share is mounted and readable before the Radio Metadata service starts.

## Scope and verification

This generic connector supports JSON and XML files within the parser and mapping options exposed by the installed Radio Metadata version. It does not imply compatibility with every vendor's playlist, log, or proprietary XML format. Vendor-specific exports may require a dedicated connector to select the correct current item, interpret state/category fields, and normalize timestamps or durations.

Test with a representative file from the actual source application. Automated parser tests using sample fixtures do not replace live verification against the station's export.

## Related integrations

Use a dedicated connector when Radio Metadata already has a documented parser for the source format—for example, iMediaTouch OMT, Jazler RadioStar/SOHO, StationPlaylist Studio, SAM Broadcaster, or other listed vendor integrations. A dedicated guide should take precedence over this generic guide when it describes the source's exact export format.
