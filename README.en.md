# Alice ChatGPT Voice Bridge

[Русская документация](README.md)

An experimental Windows integration by [VasyTarasov](https://github.com/VasyTarasov): say **“Алиса, GPT”** to start a ChatGPT web Voice conversation through a rooted Yandex Station, then wake Alice again to return to its normal assistant.

The kit includes a Chrome MV3 extension, a Python SSH audio bridge, device-control helpers, a shared speaker panel, source-level `ytm-alice` hooks, examples and regression tests. It uses the user's existing ChatGPT login and Voice entitlement; no API key is required. The PC stays on. Two configured speakers share one active conversation at a time.

Only the owned browser window is hidden. A normal fresh chat is created and deleted after the conversation; this is not Incognito or Temporary Chat. Failed cleanup blocks a new session rather than deleting an unrelated chat. PCM is transient, but ChatGPT still receives and processes the conversation under its own service behavior.

Validated on two Station Mini 2 devices (`yandex,station-mini2`), firmware `0.369.1.46.4778262943.20261013.299`, Windows 11, Python 3.12 and Chrome. The first device has user-confirmed speech interaction; the second has a physical microphone probe and a synthetic end-to-end audio test. The sanitized source kit has offline tests; installation on a clean machine, other models and reboot recovery are not claimed as validated.

Start with [SETUP](docs/SETUP.md), [architecture](docs/ARCHITECTURE.md), [browser behavior](docs/BROWSER.md), [validation boundaries](docs/VALIDATION.md) and [privacy](docs/PRIVACY.md). Root access is a prerequisite, not supplied by this project. Source kit v0.1.0 contains extension v0.5.3.

MIT for original integration code; preserve upstream notices. The upstream VQE tap and firmware binaries are not redistributed. See [THIRD_PARTY](THIRD_PARTY.md).

Suggested citation: **VasyTarasov. Alice ChatGPT Voice Bridge, v0.1.0 (2026). https://github.com/VasyTarasov/alice-chatgpt-voice-bridge**
