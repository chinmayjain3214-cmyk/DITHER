<p align="center">
  <img src="assets/dither.png" alt="" width="76">
</p>

<h1 align="center">DITHER</h1>

<p align="center">
  <strong>Turn photos, videos and live camera feeds into colour ASCII art on Windows.</strong><br>
  Render locally, compare against the original and export at full resolution.
</p>

<p align="center">
  <a href="https://github.com/chinmayjain3214-cmyk/DITHER/releases/download/v1.0.1/DITHER-1.0.1-Web-Setup-x64.exe"><strong>Download for Windows x64</strong></a> &nbsp;·&nbsp;
  <a href="INSTALLATION.md">Installation</a> &nbsp;·&nbsp;
  <a href="USER_GUIDE.md">User guide</a> &nbsp;·&nbsp;
  <a href="https://github.com/chinmayjain3214-cmyk/DITHER/releases/tag/v1.0.1">Release notes &amp; checksums</a>
</p>

[![A ringed planet rendered in coloured text above a mountain skyline](qa/v1/orbit-48.png)](examples/orbit.png)

<p align="center">
  <em>Orbit, rendered in DITHER</em> &nbsp;·&nbsp;
  <a href="examples/orbit.png">Full-size still</a> &nbsp;·&nbsp;
  <a href="examples/v1/simple-orbit.mp4">Six-second MP4</a> &nbsp;·&nbsp;
  <a href="examples/v1/">More examples</a>
</p>

## Get started

1. Download the [Windows installer](https://github.com/chinmayjain3214-cmyk/DITHER/releases/download/v1.0.1/DITHER-1.0.1-Web-Setup-x64.exe). Version 1.0.1 is an unsigned release candidate tested on Windows 11 x64.
2. Run setup with an internet connection and at least 1 GB free. It downloads about 190 MB of verified dependencies. No separate Python installation or account is needed.
3. Launch **DITHER** from Start. Choose **Simple → Open Image**, drop in a photo and drag **Compare Original** to inspect the result. Choose **Save Image** for a full-size PNG.

The studio works offline after installation. The optional [virtual camera](INSTALLATION.md#virtual-camera) is only needed to send live artwork to another app.

## Two ways to render

| Simple | Advanced |
| --- | --- |
| [![Simple mode with the comparison divider over a portrait](qa/v1/simple-compare.png)](qa/v1/simple-compare.png) | [![Advanced editor with a live preview and rendering controls](qa/v1/image.png)](qa/v1/image.png) |
| DITHER picks the grid, colours and detail level. Preview a photo, convert a movie or start a live view. | Choose the alphabet, font and cell density. Refine a subject mask, adjust the canvas and save your settings as a preset. |

- **Still images** — Export PNG, JPEG, WebP, outlined SVG or a Unicode text grid. Use transparency for overlays or crop to a wallpaper size.
- **Video** — Preview, seek and export MP4, WebM or GIF. DITHER follows frame timestamps and supports the first audio track in MP4 and WebM.
- **Live camera** — Take snapshots, record silent MP4 or send the rendered feed to a compatible x64 DirectShow client.
- **Rendering** — Choose Precision, Classic, Braille or a custom alphabet. A native CPU renderer works without a dedicated GPU. OpenCL acceleration is optional.

## Help and development

| I want to… | Start here |
| --- | --- |
| Install, update or remove DITHER | [Windows installation](INSTALLATION.md) |
| Learn the controls or fix a green camera preview | [User guide](USER_GUIDE.md) |
| Check device compatibility or report a problem | [Known issues](KNOWN_ISSUES.md) · [Issue tracker](https://github.com/chinmayjain3214-cmyk/DITHER/issues) |
| Run from source or build an installer | [Build instructions](BUILD_INSTRUCTIONS.md) · [Architecture](ARCHITECTURE.md) |
| Review test coverage and open work | [Testing](TESTING.md) · [Development plan](DEVELOPMENT_PLAN.md) |

## Privacy and licensing

Media processing and subject detection run on your PC. Recent paths are opt-in. See [local data and recovery](USER_GUIDE.md#local-data-and-recovery) for what DITHER stores.

No project-wide license has been selected. Fonts, models, test images and other dependencies have their own [licenses and credits](THIRD_PARTY_LICENSES.md).
