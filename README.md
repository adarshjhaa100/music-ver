# Remix Readiness Tool

This tool provides intelligent stem separation and audio diffing capabilities for music collaboration.

## Setup

1.  **Install Python Dependencies**:
    ```bash
    pip install -r requirements.txt
    ```

2.  **Install System Dependencies**:
    -   **FFmpeg** is required for audio processing.
    -   *macOS*: `brew install ffmpeg`
    -   *Windows*: Download from [ffmpeg.org](https://ffmpeg.org/download.html) and add to PATH.
    -   *Linux*: `sudo apt install ffmpeg`

## Usage

### 1. Stem Separation
Separate a mixed audio file into 4 stems (Vocals, Drums, Bass, Other).

```bash
python remix_readiness.py separate path/to/mix.wav
```
-   **Output**: Stems will be saved in `output/htdemucs/<track_name>/`.
-   **Model**: Defaults to `htdemucs` (high quality). use `--model` to specify others (e.g., `hdemucs_mmi`).

### 2. Audio Diff (Version Control)
Compare two versions of a mix to see what changed.

```bash
python remix_readiness.py diff old_mix.wav new_mix.wav
```
-   **Output**: A text report in the console detailing changes (e.g., "Low-frequency change detected at 1:15").

## Project Structure
-   `remix_readiness.py`: Main script.
-   `harness/`: Contains system design and test plans.
-   `requirements.txt`: Python dependencies.
