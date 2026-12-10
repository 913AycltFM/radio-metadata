# ACRCloud music recognition input

Radio Metadata can optionally identify music playing on a live internet audio stream using the ACRCloud Identify API. The connector captures a short audio sample with FFmpeg, signs an Identify Protocol v1 request, and converts a recognized track into Radio Metadata's normal artist/title/album fields.

This integration is optional. Existing automation inputs work without ACRCloud credentials or an ACRCloud account. ACRCloud is a third-party service; recognition usage may consume the credits or paid quota associated with your ACRCloud project.

## Requirements

- An ACRCloud Audio & Video Recognition project with access to the music recognition database.
- The project's **host**, **access key**, and **access secret** from the ACRCloud console.
- A reachable HTTP or HTTPS live audio stream URL (for example, an MP3/AAC Icecast or SHOUTcast stream).
- FFmpeg installed on the Radio Metadata server.

On Ubuntu/Debian, install FFmpeg with:

```bash
sudo apt-get update
sudo apt-get install -y ffmpeg
```

## Configure

1. In the ACRCloud console, create or open an Audio & Video Recognition project and copy its project host, access key, and access secret.
2. In Radio Metadata, open **Inputs → Add metadata input**.
3. Choose **ACRCloud music recognition (audio stream)**.
4. Enter the public or LAN-reachable HTTP(S) audio stream URL.
5. Enter the ACRCloud project host (hostname only, without `https://` or a path), access key, and access secret.
6. Choose an audio sample length between 8 and 15 seconds.
7. Set the poll interval to at least 30 seconds. A 60-second interval is a reasonable starting point.
8. Save the input and use **Test connection** to capture and recognize a sample.

The access key and secret are stored in the server-side input configuration and are not returned by the input-list API. When editing an existing ACRCloud input, leave both credential fields blank to keep the saved credentials, or enter both to replace them.

## How it works

- At each poll, Radio Metadata asks FFmpeg to capture a short mono MP3 sample from the configured stream.
- Radio Metadata signs the sample request with HMAC-SHA1 as required by ACRCloud Identify Protocol v1 and submits it over HTTPS.
- A recognized result is normalized to artist, title, and album and enters the normal song-history, merge, rules, and output-delivery pipeline.
- A no-match response is treated as a successful recognition check, not as a track change. It does not erase the previous song from history or send blank metadata.
- Stream capture and recognition failures are reported as input errors.

## Operational notes

- Each poll sends an audio sample to ACRCloud. The configured poll interval therefore affects third-party API usage and any account quota or charges. Do not set it aggressively.
- ACRCloud recognition depends on a usable audio stream and on the music being identifiable in the database. Speech, silence, live performances, remixes, and obscure recordings may not produce a match.
- The Radio Metadata server must be able to reach the stream URL and the ACRCloud project host.
- The stream URL is fetched by FFmpeg on the server. Configure only audio streams you trust and are authorized to analyze.
- This connector recognizes music; it does not identify every spoken segment or replace automation metadata when that metadata is already available.

## Protocol reference

The request follows [ACRCloud Identify API documentation](https://docs.acrcloud.com/reference/identification-api/identification-api), including the signed `POST /v1/identify` multipart request and the recommended short sample duration.
