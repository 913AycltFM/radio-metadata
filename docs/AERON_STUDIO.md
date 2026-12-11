# AerOn Studio input

Radio Metadata includes a dedicated **AerOn Studio XML OnAir file** reader. AerOn Studio exports its now-playing information through the **Automation → Export HTML / XML / Text** templates. Configure the XML OnAir template to write a file, then point Radio Metadata at that file.

## 1. Configure AerOn Studio

1. In AerOn Studio, open **Tools → Preferences**.
2. Select **Automation → Export HTML / XML / Text**.
3. Add or enable the AerOn XML OnAir template (the source template is commonly named `XmlOnAir.txt`).
4. Set its destination to a file that can be read by the Radio Metadata server, for example `D:\\Aeron Data\\Export\\Target\\MetaRadio.xml`.
5. Ensure the template is active so AerOn refreshes the export as the on-air item changes.

AerOn Studio's documented XML export uses an `ExchangeFormat` root. The active item is represented by a `TrackInfo` element; previous items use `TrackInfoLast`, and upcoming items use `TrackInfoNext`. Track metadata is commonly carried in attributes such as `Title`, `Artist`, and `TrackLength`.

Example of the documented export structure:

```xml
<?xml version="1.0" encoding="UTF-8" standalone="true"?>
<ExchangeFormat>
  <TrackInfoLast Title="Previous Track" Artist="Previous Artist" TrackLength="03:10"/>
  <TrackInfo Title="Current Track" Artist="Current Artist" TrackLength="03:34"/>
  <TrackInfoNext Title="Next Track" Artist="Next Artist" TrackLength="04:01"/>
</ExchangeFormat>
```

The parser also accepts these fields as child elements and handles XML namespaces. Track length in `MM:SS` or `HH:MM:SS` format is converted to seconds. Optional `Album`, `SongType`/`Type`, and `AudioID`/`Filename` values are read when present.

## 2. Make the file readable

The export must be on a filesystem path accessible to the Radio Metadata service account. If AerOn Studio runs on a Windows PC and Radio Metadata runs on Linux, share the export folder and mount it on the Linux server. Enter the mounted absolute path in the dashboard.

## 3. Add the input

In **Inputs → Add metadata input**:

1. Select **AerOn Studio**.
2. Enter the absolute path to the exported XML OnAir file.
3. Choose a polling interval and save.

The AerOn connector reads the documented current `TrackInfo` record directly; no custom XML field mapping is required.

## Limitations

- This is a file-based XML integration. It does not connect to AerOn Studio's database or proprietary internal interfaces.
- The export file must be readable by the Radio Metadata service account.
- Automated tests use representative XML based on the AerOn Studio manual. Live interoperability with an installed AerOn Studio system has not yet been verified.
- If a customized template changes the documented element names or record layout, it may require a future parser adjustment.

## References

- [AerOn Studio manual — XML export format](https://update.aeronstudio.nl/doc/aeron_studio_manual.pdf#page=197)
- [Media Realm — Aeron Studio now-playing setup](https://www.mediarealm.com.au/articles/metaradio-aeron-studio-now-playing/)
