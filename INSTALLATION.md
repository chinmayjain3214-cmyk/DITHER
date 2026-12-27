# Install DITHER on Windows

[Download DITHER 1.0.1 for Windows x64](https://github.com/chinmayjain3214-cmyk/DITHER/releases/download/v1.0.1/DITHER-1.0.1-Web-Setup-x64.exe) · [All downloads and SHA-256 checksums](https://github.com/chinmayjain3214-cmyk/DITHER/releases/tag/v1.0.1)

## Requirements

- **Windows 11 x64** is the tested platform. Other editions and hardware are listed in [Known issues](KNOWN_ISSUES.md).
- **1 GB of free space** for setup. For video, allow extra space for a temporary movie and a saved copy.
- **Internet during setup** for about 190 MB from `www.python.org` and `files.pythonhosted.org`. DITHER installs a private Python runtime and checks each download against a fixed SHA-256 digest. The editor works offline afterward.
- A webcam is optional. Camera access requires Windows permission. The optional virtual camera installer requires administrator approval.

## Install the studio

1. From the [release page](https://github.com/chinmayjain3214-cmyk/DITHER/releases/tag/v1.0.1), download **DITHER-1.0.1-Web-Setup-x64.exe** under **Assets**. The source archives are for developers.
2. Check the file using the instructions below. This release candidate is unsigned. Follow your device's software policy if Windows displays a warning.
3. Run the installer. Accept the default folder `%LOCALAPPDATA%\Programs\DITHER` or choose a fresh folder that your account can write to. Keep its path under 100 characters.
4. Leave setup open while it downloads and checks the runtime and seven packages. Select **Finish** and open **DITHER** from the Start menu.

![DITHER home screen showing the mode selector and media choices](qa/v1/landing.png)

## Try it with a sample

Download the [sample cat photo](https://github.com/chinmayjain3214-cmyk/DITHER/raw/refs/heads/main/tests/chelsea.png). Choose **Simple → Open Image**, select the file and drag **Compare Original**. Click **Save Image** to make a PNG. Switch to **Advanced** to adjust the character set and colours.

For a movie, choose **Open Video** and wait for conversion. Use **Save Video** before returning Home, opening another file or quitting. Those actions discard the temporary movie.

## Verify a download

In PowerShell, change to the folder containing the installer. Compare the entire SHA-256 value below with the matching filename in [SHA256SUMS.txt](https://github.com/chinmayjain3214-cmyk/DITHER/releases/download/v1.0.1/SHA256SUMS.txt).

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath .\DITHER-1.0.1-Web-Setup-x64.exe
```

For the optional camera, use the camera filename in the same command. If the digest differs, discard the download and fetch the file again from the release page.

## Virtual camera

**Skip this section** for photos, movies, webcam previews, snapshots and recording. Use the optional component to send DITHER's output to a compatible 64-bit DirectShow app.

1. Close apps using cameras. If **DITHER Camera 1.0.0** is already installed, keep it and skip to step 3. The 1.0.1 orientation fix is in the studio.
2. Download [DITHER-1.0.0-Camera-x64.exe](https://github.com/chinmayjain3214-cmyk/DITHER/releases/download/v1.0.1/DITHER-1.0.0-Camera-x64.exe), verify it and run it with administrator approval. It uses Unity Capture and cannot coexist with another registration of that filter.
3. In DITHER choose **Simple → Open Camera**, select the physical webcam and wait for a moving preview. Click **Start Virtual Camera**. In Advanced, click **Start camera** and then **DITHER Camera** next to Record.
4. Open the receiving app and choose **DITHER Camera** as its video input. Stay in the camera workspace while sharing. You can minimize DITHER.
5. Stop virtual output when finished. Home and closing DITHER also stop capture. Camera recordings contain no microphone audio.

The DirectShow test checks orientation and reconnection using synthetic frames. Compatibility with individual calling apps, including Google Meet, still needs a live check.

## Troubleshooting

| Symptom | What to check |
| --- | --- |
| Setup reports an existing installation | Close DITHER. Remove the previous studio from **Settings → Apps → Installed apps**. Keep the optional camera. |
| Setup stops at step 11 or 12 | Open the installer's details. Check internet access to the hosts above, free space and the download error. A checksum failure stops setup. |
| Setup stops at step 13 | Check that Windows x64 can load the runtime libraries. Include the import error from setup details in your report. |
| Camera is unavailable | Check **Settings → Privacy & security → Camera**, allow desktop apps to access the camera and close apps using the physical device. |
| Green image or **VIRTUAL WAITING** | Start the virtual output inside DITHER, then reselect **DITHER Camera** or toggle the receiving app's video off and on. See [camera troubleshooting](USER_GUIDE.md#green-camera-preview-in-a-calling-app). |
| Hardware encoding fails | Choose **Auto** or **CPU** for encoding. See [hardware limitations](KNOWN_ISSUES.md). |

If the problem persists, [open an issue](https://github.com/chinmayjain3214-cmyk/DITHER/issues/new/choose) with your Windows version, DITHER version, steps and error text. Remove personal file paths, meeting links and private images before posting.

## Update or remove

Save any open work and close DITHER. In **Settings → Apps → Installed apps**, uninstall **DITHER** before running a newer installer. Exports and preferences are preserved. To remove the optional virtual camera, close camera clients and uninstall **DITHER Camera** separately.

DITHER stores preferences, presets and local logs in `%LOCALAPPDATA%\Dither` by default. See [local data and recovery](USER_GUIDE.md#local-data-and-recovery).

[Run from source](BUILD_INSTRUCTIONS.md) · [User guide](USER_GUIDE.md) · [Project home](README.md)
