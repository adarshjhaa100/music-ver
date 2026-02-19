# Master Harness: Remix Readiness Tool

## 1. System Design

### 1.1 Overview
The Remix Readiness Tool constitutes a Python-based utility aimed at music collaboration. It facilitates:
1.  **Stem Separation**: Breaking down a mixed audio file into constituent stems (Vocals, Drums, Bass, Other).
2.  **Audio Diffing**: Comparing two versions of a mix to identify and describe changes (e.g., volume boosts, added instrumentation) without manual listening.

### 1.2 Architecture
-   **Language**: Python 3.9+
-   **Core Libraries**: 
    -   `demucs` (specifically `demucs.separate`) for stem separation.
    -   `librosa` & `numpy` for audio analysis and diffing.
    -   `soundfile` for audio I/O.
-   **Modules (in `remix_readiness.py`)**:
    -   `StemSeparator`: Wrapper around the separation model.
    -   `AudioDiffer`: Logic for comparing audio signals, detecting event timeframes, and classifying spectral energy changes.
    -   `ReportGenerator`: Formats the diff analysis into natural language.

### 1.3 Data Flow
1.  **Input**: Paths to `original_mix.wav` and/or `new_mix.wav`.
2.  **Process (Separation)**: Input file -> Demucs Model -> 4 output wav files.
3.  **Process (Diff)**: (Old File, New File) -> STFT Analysis -> Difference Spectrogram -> Event Detection -> Classification -> Text Output.
4.  **Output**: Console logs / Text Report / Generated Audio Stems.

## 2. Operational Behavior

### 2.1 Stem Separation Mode
-   **Command**: `separate <input_file>`
-   **Behavior**: 
    -   Loads the model (lazy loading to save resources).
    -   Infers stems.
    -   Saves stems to `output/<track_name>/`.
    -   Returns paths to generated files.

### 2.2 Audio Diff Mode
-   **Command**: `diff <old_file> <new_file> --version <version_name>`
-   **Behavior**: 
    -   analysis as before.
    -   **Persistence**: Saves a text report to `.audiover/reports/<version_name>_<timestamp>.txt`.
    -   **Structure**:
        -   `.audiover/` (Hidden directory)
            -   `reports/` (Diff reports)
            -   `objects/` (Content-addressable storage for audio files)
            -   `commits/` (JSON commit objects linked by parent hash)
            -   `HEAD` (Pointer to latest commit)

### 2.3 Version Control Commands
-   **Log**: `log`
    -   Displays commit history (Hash, Version, Timestamp, Message).
-   **Revert**: `revert <commit_hash> <output_path>`
    -   Restores the audio file associated with a specific commit to the output path.

## 3. Tests

### 3.1 Unit Tests
-   `test_stem_separation_load`: Verify model loads without error.
-   `test_diff_silence`: Diffing two identical files should return "No changes detected".
-   `test_diff_gain`: Diffing file A and file A (+3dB) should detect "Global gain increase".
-   `test_diff_segment`: Diffing file A and file A (with 2s silence inserted) should detect change at that timestamp.

### 3.2 Integration Tests
-   **Full Flow**: Run separation on dummy audio -> Verify 4 output files exist.
-   **Diff Flow**: Generate synthetic Sine wave A and Sine wave B (A + added high freq noise). Run diff. Expect report "High frequency content added at 0:00".

## 4. Test Results (2026-02-19)

### 4.1 Audio Diff Test
-   **Test Case**: Synthetic sine waves.
    -   `base.wav`: 440Hz sine wave.
    -   `modified.wav`: 440Hz sine wave + 880Hz burst (2s-3s).
-   **Command**: `python remix_readiness.py diff test_audio/base.wav test_audio/modified.wav`
-   **Outcome**: PASSED.
    -   Output: `Detected changes: - [0:01 - 0:03]: Mid-range change (Vocals/Guitars/Keys)`
    -   Analysis: The tool correctly identified the time range (approx 2s) and frequency content (880Hz falls into Mid-range < 2000Hz).

### 4.2 Report Persistence Test (2026-02-19)
-   **Test Case**: `diff --version "v2_test"`
-   **Command**: `python remix_readiness.py diff test_audio/base.wav test_audio/modified.wav --version "v2_test"`
-   **Outcome**: PASSED.
### 4.3 Large File Test (35s)
-   **Test Case**: `diff --version "v4_long_test"`
-   **Audio**: 35s base vs modified (High freq at 10s, Low freq at 25s).
-   **Outcome**: PASSED.
    -   Output:
        -   `[0:09 - 0:12]: Mid-range change`
        -   `[0:24 - 0:28]: Low-frequency change`
### 4.4 Lyrics Diff Test
-   **Test Case**: `diff --version "v6_lyrics_test"`
-   **Outcome**: PASSED.
    -   Successfully loaded Whisper model, transcribed audio, and integrated results into the report/commit workflow.
### 4.5 Real Lyrics Diff Test (Speech)
-   **Test Case**: `diff --version "v7_real_lyrics"`
-   **Audio**: Generated speech ("original" vs "remix").
-   **Outcome**: PASSED.
    -   Accurately transcribed and diffed the spoken text.
    -   Reported:
        ```
### 4.6 Full Feature Large File Test (75s)
-   **Test Case**: `diff --version "v8_full_test_75s"`
-   **Audio**: 75s mixed content (Music + Speech).
-   **Outcome**: PASSED.
    -   Simultaneously detected audio frequency changes and lyric changes.
    -   Example Lyric Diff:
        ```
        - original song ... stable ... calm
        + remix song ... shifting ... energetic
        ```
    -   Example Audio Diff:
        -   `[0:00 - 0:15]: High-frequency change`

### 4.7 Stem Separation Test (Large File)
-   **Test Case**: `separate test_audio/long_mix.wav`
-   **Outcome**: PASSED (OpenUnmix).
    -   Successfully separated 125s file into 4 stems.
    -   Integration: Uses python-native `openunmix` library call to avoid CLI dependency issues.
    -   Dependencies: `openunmix`, `torch`, `torchcodec` installed.
