---
title: Deepfake Detection
sdk: docker
app_port: 7860
---

# Veriscope 2

Doomsnight 2026 · Tier 3 · Problem 04 · Multimodal misinformation and deepfake screening

## Windows

Extract all files and double-click START_WINDOWS.bat. Read START_HERE.txt for startup and recovery details. The bundled CPython 3.12.10 x64 interpreter runs the setup script, downloads checksum-verified Windows wheels from PyPI and model files from Hugging Face and GitHub, and launches the server locally. It leaves the system Python unchanged. The initial download is around 750 MB, so set up before the demo. The server normally uses http://127.0.0.1:5050 and chooses another free local port if necessary.

The download includes source, a sample image, fitted portrait weights, a pinned runtime and dependency manifests. Larger pretrained model files are fetched on first launch. No key or sign-in is needed. An internet connection is optional after setup except for published fact checks.

## Manual setup on Linux, macOS or Windows

Use Python 3.12 in a virtual environment in the project directory. Install the required local inference libraries and launch the server.

    python -m pip install -r requirements.txt
    python setup_models.py
    python -m unittest -v
    python app.py --open

For a fully set up Windows folder, tests can also be run with runtime\\python.exe -m unittest -v from the project directory. See EVALUATION.md for the measured error rates and instructions to reproduce them. The scripts under eval are separate from the app and require additional packages.

## Two-minute walkthrough

1. Select **Try astronaut demo**. Caption A deliberately describes a dog. Caption B describes an astronaut. The reference is a manual description of the NASA photograph. Compare the caption rankings with the passage comparison. Even this public-domain photograph can produce a high visual score.
2. Change the claim to the astronaut description. Clear the alternative and rerun. The visual signal remains independent of what the caption says.
3. Select **Reset** and try a short MP4 with English speech. Review the timestamps, visual sensitivity map and synthetic speech windows independently. The strongest visual frame and voice window may occur at different times.
4. For a text-only example, use the claim “कुत्ता नहीं सो रहा है।” with the reference “कुत्ता सो रहा है।” or “కుక్క నిద్రపోవడం లేదు.” with “కుక్క నిద్రపోతోంది.”. The claim negates the reference. These are simple demonstration sentences.
5. For a published-source search enter a claim, enable search and use a targeted keyword such as Chandrayaan. Read the publisher's article before relying on the excerpt. If you have a specific source, paste the relevant passage directly. Search finds related articles even if they deal with a different event.
6. Enable **Save results in this browser** before analyzing to keep the report. Select **History** to reopen or remove it. PDF pages are rendered as images so that browser-shaped Hindi and Telugu can be preserved. JSON contains raw scores, thumbnails and links.

## How each check works

- **Image and video** use full-frame RGB resized to 224×224 for a two-class ViT. The display uses class 1 softmax and reports the mean and highest scores. Up to ten frames at segment midpoints are sampled. Portrait mode uses a second classifier for a manually chosen, tightly cropped, square face image.
- **Visual explanation** blurs one of 16 regions at a time in the highest-scoring sample. Orange corresponds to positive score drops. A highlight shows model sensitivity, which can arise from an ordinary face or texture. It cannot certify which pixels were changed.
- **Captions** use CLIP on a center crop. The score is cosine similarity averaged across samples. A difference under 0.01 is shown as a near tie. Use short English captions. For Hindi or Telugu claims, supply the separate English visual description. Truth, identity, location and time require additional evidence.
- **Audio** decodes to mono at 16 kHz. Silero estimates speech activity. A window needs at least 25% speech and a clip needs at least one second. The Tamarillo English model uses normalized speech and temperature 1.9555. The app averages eligible windows and calls for review starting at 20%. Scores are not probabilities. Up to four windows, each at most four seconds, come from the first minute. There is no continuous monitoring, transcription, speaker identification or lip-sync analysis.
- **Text** uses MobileBERT for English and mDeBERTa for Devanagari or Telugu script. Natural language inference compares a claim with a reference. Hindi and especially Telugu are experimental. Agreement with a false passage is possible. The app cannot determine truth in the absence of reliable evidence.
- **Online mode** derives keywords or uses your own keywords and searches two public WordPress endpoints, Factly and Alt News. It ranks by keyword overlap and date and compares up to four retrieved excerpts. Search results may be irrelevant, delayed, unavailable or incomplete. Quoted claims can reverse the apparent meaning of a correction. Review the linked article.
- **Limits** include an 80 MB request cap, still JPEG, PNG or WebP up to 24 MP, and common MP4, MOV, M4V, AVI, MKV and WebM files with a known duration up to ten minutes and 9 MP per frame. Audio formats include WAV, FLAC, MP3, AAC, M4A, Ogg and Opus. Actual decoding depends on the codecs. Keep English visual descriptions below 77 tokens and text pairs below 512 tokens including model markers.

## Data and privacy

Use the app on localhost with trusted files. Source search is off by default and sends search terms to the two publishers when enabled. Model processing is local. A file fingerprint and sample thumbnails are returned to the browser. The server does not maintain an upload archive. The operating system may use temporary files. History uses IndexedDB and is specific to the browser profile and local address including port. Anyone sharing that profile could see saved reports. Deleting a history item does not delete downloaded copies. Treat exported reports as sensitive.

## Components and credits

- Embedded Windows interpreter from [Python.org](https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip). See runtime/LICENSE.txt. The python312._pth file enables local libraries and the app directory.
- Model and wheel names, download locations and SHA-256 hashes are recorded in manifest.json and windows.json. Windows startup installs only the components used for local inference. It does not install the full model development toolchain.
- [Vision Transformer](https://huggingface.co/onnx-community/Deep-Fake-Detector-v2-Model-ONNX) from prithivMLmods, [CLIP](https://huggingface.co/Xenova/clip-vit-base-patch32) from OpenAI, [MobileBERT](https://huggingface.co/Xenova/mobilebert-uncased-mnli) from Typeform, [mDeBERTa](https://huggingface.co/onnx-community/mDeBERTa-v3-base-xnli-multilingual-nli-2mil7-ONNX) from Moritz Laurer, [Silero VAD](https://github.com/snakers4/silero-vad) and [Tamarillo](https://huggingface.co/Tamarillo/voice-deepfake-guard-tiny-en).
- Original local portrait classifier trained for research on the dataset described in EVALUATION.md. Check all data and model terms before commercial use or redistribution, particularly the MobileBERT fine-tune whose upstream model card lacks a clear license.
- Public-domain NASA portrait of astronaut Eileen Collins via [scikit-image](https://github.com/scikit-image/scikit-image/blob/v0.22.0/skimage/data/astronaut.png).
