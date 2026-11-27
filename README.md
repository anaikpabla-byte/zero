# Zero

Zero is a personal AI assistant that runs on my own PC. I talk to it three ways: by voice from a palm-sized
device I carry, from Telegram on my phone, and from a web dashboard. Behind those three, one always-on service
does the thinking, mostly with AI models running locally on the PC, and runs my scheduled automations.

This repo explains how the system is put together and includes a small runnable sketch of its core. The full
code isn't published, because it's wired to my own accounts and data.

```mermaid
flowchart LR
    subgraph You
        D["Pocket device<br/>M5Stack StickS3<br/>mic, speaker, screen"]
        T["Telegram<br/>on my phone"]
        W["Web dashboard"]
    end
    subgraph PC["Home PC (always on)"]
        API["Brain service<br/>Python / FastAPI"]
        R{"Router"}
        F["Fast lane<br/>answers from live facts"]
        B["Full brain<br/>LLM with tools"]
        L["Local models<br/>Ollama on GPU + NPU"]
        S["Scheduled automations<br/>briefs, watchers, posting"]
        WD["Watchdog<br/>restarts, health checks"]
    end
    D -- "HTTPS + device key" --> API
    T -- "bot long-poll, owner only" --> API
    W --> API
    API --> R
    R --> F
    R --> B
    B --> L
    S --> API
    WD -. restarts .-> API
    API -- "speech + screen pages" --> D
    API -- "messages + buttons" --> T
```

## The pocket device

An **M5Stack StickS3** (48 x 24 x 15 mm, ESP32-S3, microphone, 1 W speaker, small LCD), running firmware I
wrote in C++ with PlatformIO and M5Unified.

- **Tap to talk, tap to stop.** The device records 16 kHz audio and sends it to the PC over HTTPS with a
  per-device key. The PC is reached from anywhere through a private tunnel, so nothing on my home network is
  opened up.
- **One streamed reply.** The PC answers with a single response: one JSON line first (what to show on screen,
  extra pages, any alerts), then raw 16 kHz audio as the voice is generated. The device starts speaking about
  1.5 s after I stop talking on simple questions, before the full answer exists.
- **Routing on the PC.** The speech is transcribed with Whisper. Clear wording is routed by rules, and only
  mixed wording asks a small model. "What's due today?" takes the **fast lane**, a quick model answering from a
  snapshot of live facts in under a second. Anything that needs tools or memory goes to the **full brain**. A
  clip the transcriber scores as noise is dropped instead of acted on.
- **Alerts without a phone call.** The device sleeps between uses and wakes on a timer to ask "anything for me?".
  When something needs me, it beeps and shows it.
- **Battery-aware.** Wake intervals stretch as the battery drops. Updates install over Wi-Fi only when the
  battery can survive them, because one early version browned out mid-update. Battery percent comes from a real
  LiPo discharge curve, not a straight line.

## Telegram

A Telegram bot is the main text channel. It's owner-only: messages from anyone else are ignored and logged.

- Ask questions, run commands, and approve things with inline buttons. Nothing gets posted publicly without a
  tap from me.
- Morning brief, trend digest and alerts arrive here.
- Location pins and live-location sharing feed location-aware automations, such as
  [jetwatch](https://github.com/anaikpabla-byte/jetwatch).

## How it runs on the PC

- **Brain service:** a Python FastAPI app. Each automation is a small module with its own state file, its own
  daemon thread or scheduled task, and its own tests.
- **Local models first:** chat and background jobs run on local models through Ollama on the GPU and NPU. A
  rotation of free cloud models takes over when a job needs more, with per-provider rate limits and cool-downs.
- **Watchdog:** a separate supervisor restarts the brain when asked through a flag file, and logs every
  restart with the old and new process ID.
- **Health checks:** a doctor module checks each subsystem every few minutes and fixes what it safely can.
- **Load check:** before any heavy job (render, install, model run), a check looks at CPU, GPU and committed
  memory, plus any other big job that's running. It waits instead of overloading the PC.
- **Off-site backup:** a daily backup to a private repo, with a secret scanner that blanks keys in the copy and
  refuses to push if anything is still found.

## Ground rules built into the system

1. Nothing public happens without a human tap (posts, emails, messages).
2. When a platform says no, the job stops and tells me instead of retrying.
3. Nothing is deleted for good. Old work moves to an archive folder.
4. Secrets stay in environment variables, never in code or logs.
5. Each module ships with tests that run offline.

## Run the sketch

`reference/hub.py` is a small, dependency-free version of the core loop. It takes in a message from a device or
Telegram, routes it to a fast lane or the full brain, and returns the screen JSON line followed by the audio
stream. Speech-to-text, the models and text-to-speech are stubs you plug in.

```bash
python reference/hub.py --selftest
DEVICE_KEY=dev python reference/hub.py     # then POST text to http://127.0.0.1:8765/ask with "Authorization: Bearer dev"
```
