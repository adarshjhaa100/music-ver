import os
import sys
import time
import argparse
import subprocess
import numpy as np
import librosa
import soundfile as sf
from scipy.signal import medfilt
import warnings

# Suppress warnings for cleaner output
warnings.filterwarnings("ignore")

class StemSeparator:
    def __init__(self, output_dir="output"):
        self.output_dir = output_dir
        if not os.path.exists(self.output_dir):
            os.makedirs(self.output_dir)

    def separate(self, audio_path, model_name="umxhq"):
        """
        Separates the audio file into stems using OpenUnmix (umx) library directly.
        """
        print(f"[*] Starting Stem Separation for: {audio_path}")
        print(f"[*] Model: {model_name}")
        
        try:
            import torch
            import torchaudio
            from openunmix import utils, predict, data
        except ImportError as e:
            print(f"[-] Required libraries not found: {e}")
            print("[-] Please install openunmix: pip install openunmix torchcodec")
            return None

        try:
            # Check for output directory
            track_name = os.path.splitext(os.path.basename(audio_path))[0]
            outdir = os.path.join(self.output_dir, track_name)
            os.makedirs(outdir, exist_ok=True)

            device = "cpu" # Force CPU for safety
            
            # Load separator
            print(f"[*] Loading model {model_name}...")
            separator = utils.load_separator(
                model_str_or_path=model_name,
                device=device,
                pretrained=True
            )
            separator.freeze()
            separator.to(device)

            # Load audio
            print(f"[*] Loading audio {audio_path}...")
            # data.load_audio uses torchaudio.load internally.
            # With torchcodec installed, this should work.
            audio, rate = data.load_audio(audio_path)
            
            # Separate
            print(f"[*] Separating stems (this may take a while)...")
            estimates = predict.separate(
                audio=audio,
                rate=rate,
                separator=separator,
                device=device
            )
            
            # Save stems
            print(f"[*] Saving stems to {outdir}...")
            for target, estimate in estimates.items():
                target_path = os.path.join(outdir, f"{target}.wav")
                torchaudio.save(
                    target_path,
                    torch.squeeze(estimate).to("cpu"),
                    sample_rate=separator.sample_rate,
                )
            
            print(f"[+] Separation complete. Stems saved to: {outdir}")
            return outdir

        except Exception as e:
            print(f"[-] Error during separation: {e}")
            return None

import hashlib
import json
import shutil
from datetime import datetime

class VersionControl:
    def __init__(self, repo_dir=".audiover"):
        self.repo_dir = repo_dir
        self.objects_dir = os.path.join(repo_dir, "objects")
        self.commits_dir = os.path.join(repo_dir, "commits")
        self.refs_dir = os.path.join(repo_dir, "refs")
        self.head_file = os.path.join(self.repo_dir, "HEAD")
        
        self._init_repo()

    def _init_repo(self):
        os.makedirs(self.objects_dir, exist_ok=True)
        os.makedirs(self.commits_dir, exist_ok=True)
        os.makedirs(self.refs_dir, exist_ok=True)
        if not os.path.exists(self.head_file):
            with open(self.head_file, "w") as f:
                f.write("") # Empty HEAD initially

    def _hash_file(self, file_path):
        sha256 = hashlib.sha256()
        with open(file_path, "rb") as f:
            while True:
                data = f.read(65536)
                if not data: break
                sha256.update(data)
        return sha256.hexdigest()

    def _save_blob(self, file_path):
        """Saves the file as a blob in objects directory."""
        file_hash = self._hash_file(file_path)
        blob_path = os.path.join(self.objects_dir, file_hash)
        if not os.path.exists(blob_path):
            shutil.copy2(file_path, blob_path)
        return file_hash

    def get_head(self):
        with open(self.head_file, "r") as f:
            return f.read().strip()

    def set_head(self, commit_hash):
        with open(self.head_file, "w") as f:
            f.write(commit_hash)

    def commit(self, file_path, message, version_name, report_path):
        parent_hash = self.get_head()
        file_hash = self._save_blob(file_path) # Store the audio file itself

        commit_data = {
            "version": version_name,
            "timestamp": int(time.time()),
            "message": message,
            "file_hash": file_hash,
            "report_path": report_path,
            "parent": parent_hash
        }
        
        # Hash the commit data to get commit ID
        commit_json = json.dumps(commit_data, sort_keys=True)
        commit_hash = hashlib.sha256(commit_json.encode()).hexdigest()
        
        # Save commit object
        with open(os.path.join(self.commits_dir, commit_hash), "w") as f:
            f.write(commit_json)
            
        # Update HEAD
        self.set_head(commit_hash)
        print(f"[+] Commit created: {commit_hash[:7]} ({version_name})")
        return commit_hash

    def log(self):
        current_hash = self.get_head()
        if not current_hash:
            print("[-] No commits found.")
            return

        print("Commit History:")
        while current_hash:
            commit_path = os.path.join(self.commits_dir, current_hash)
            if not os.path.exists(commit_path):
                break
                
            with open(commit_path, "r") as f:
                data = json.loads(f.read())
            
            ts = datetime.fromtimestamp(data['timestamp']).strftime('%Y-%m-%d %H:%M:%S')
            print(f"* {current_hash[:7]} - {data['version']} ({ts})")
            print(f"  | Message: {data['message']}")
            print(f"  | File: {data['file_hash'][:7]}...")
            print("")
            
            current_hash = data['parent']

    def revert(self, commit_hash, output_path):
        # Allow partial hashes
        if len(commit_hash) < 64:
            # Find matching commit
            matches = [f for f in os.listdir(self.commits_dir) if f.startswith(commit_hash)]
            if len(matches) == 0:
                print(f"[-] Commit {commit_hash} not found.")
                return
            if len(matches) > 1:
                print(f"[-] Ambiguous commit hash {commit_hash}.")
                return
            commit_hash = matches[0]

        commit_path = os.path.join(self.commits_dir, commit_hash)
        if not os.path.exists(commit_path):
             print(f"[-] Commit {commit_hash} not found.")
             return

        with open(commit_path, "r") as f:
            data = json.loads(f.read())
        
        file_hash = data['file_hash']
        blob_path = os.path.join(self.objects_dir, file_hash)
        
        if not os.path.exists(blob_path):
             print(f"[-] Blob {file_hash} missing (data corruption?).")
             return
             
        shutil.copy2(blob_path, output_path)
        print(f"[+] Reverted file from commit {commit_hash[:7]} to {output_path}")

class ReportGenerator:
    def __init__(self, output_dir=".audiover"):
        self.output_dir = output_dir
        # Ensure directories exist via VersionControl init or here
        self.reports_dir = os.path.join(self.output_dir, "reports")
        os.makedirs(self.reports_dir, exist_ok=True)

    def save_report(self, changes, version_name):
        timestamp = int(time.time())
        filename = f"{version_name}_{timestamp}.txt"
        report_path = os.path.join(self.reports_dir, filename)
        
        with open(report_path, "w") as f:
            f.write(f"Audio Diff Report\n")
            f.write(f"Version: {version_name}\n")
            f.write(f"Timestamp: {timestamp}\n")
            f.write("="*30 + "\n\n")
            
            if not changes:
                f.write("No significant audio changes detected.\n")
            else:
                f.write("Detected Changes:\n")
                for change in changes:
                    f.write(f"- {change}\n")
        
        print(f"[+] Report saved to: {report_path}")
        return report_path

import difflib

class LyricsDiffer:
    def __init__(self, model_size="base"):
        self.model_size = model_size
        self.model = None

    def _load_model(self):
        if self.model is None:
            import whisper
            print(f"[*] Loading Whisper model ({self.model_size})...")
            self.model = whisper.load_model(self.model_size)

    def transcribe(self, audio_path):
        self._load_model()
        print(f"[*] Transcribing {audio_path}...")
        result = self.model.transcribe(audio_path)
        return result["text"].strip()

    def compare_lyrics(self, old_path, new_path):
        try:
            old_text = self.transcribe(old_path)
            new_text = self.transcribe(new_path)
        except Exception as e:
            print(f"[-] Transcription failed: {e}")
            return []

        if old_text == new_text:
            return []

        print("[*] Lyrics changes detected:")
        diff = difflib.unified_diff(
            old_text.splitlines(),
            new_text.splitlines(),
            fromfile='Old Lyrics',
            tofile='New Lyrics',
            lineterm=''
        )
        
        changes = []
        for line in diff:
            print(f"    {line}")
            changes.append(line)
            
        return changes

class AudioDiffer:
    def __init__(self):
        self.lyrics_differ = LyricsDiffer()

    def load_audio(self, path, sr=22050):
        try:
            y, sr = librosa.load(path, sr=sr, mono=True)
            return y, sr
        except Exception as e:
            print(f"[-] Error loading {path}: {e}")
            return None, None

    def align_signals(self, y1, y2):
        l1 = len(y1)
        l2 = len(y2)
        if l1 == l2:
            return y1, y2
        
        target_len = max(l1, l2)
        y1_padded = np.pad(y1, (0, target_len - l1))
        y2_padded = np.pad(y2, (0, target_len - l2))
        return y1_padded, y2_padded

    def _detect_audio_events(self, y_old, y_new, sr=22050):
        """
        Compares two audio signals and returns a list of detected change events.
        """
        if y_old is None or y_new is None:
            return []

        y_old, y_new = self.align_signals(y_old, y_new)
        diff_signal = y_new - y_old
        
        hop_length = 512
        frame_length = 2048
        rms_diff = librosa.feature.rms(y=diff_signal, frame_length=frame_length, hop_length=hop_length)[0]
        
        rms_db = librosa.amplitude_to_db(rms_diff, ref=np.max)
        threshold_db = -60
        significant_indices = np.where(rms_db > threshold_db)[0]
        
        events_list = []
        if len(significant_indices) == 0:
            return events_list

        events = self._group_indices_to_events(significant_indices, hop_length, sr)
        
        for start_time, end_time in events:
            start_sample = int(start_time * sr)
            end_sample = int(end_time * sr)
            segment = diff_signal[start_sample:end_sample]
            
            if len(segment) == 0: continue

            desc = self._classify_segment(segment, sr)
            change_str = f"[{self._format_time(start_time)} - {self._format_time(end_time)}]: {desc}"
            events_list.append(change_str)
            
        return events_list

    def compare_stems(self, old_path, new_path, sr=22050):
        print("[*] Running Deep Diff: Separating stems for comparison...")
        separator = StemSeparator(output_dir=".audiover/tmp")
        
        # Separate old file
        print(f"    - Separating {old_path}...")
        old_stems_dir = separator.separate(old_path)
        
        # Separate new file
        print(f"    - Separating {new_path}...")
        new_stems_dir = separator.separate(new_path)
        
        if not old_stems_dir or not new_stems_dir:
            print("[-] Stem separation failed. Skipping stem comparison.")
            return []
            
        changes = []
        targets = ["vocals", "drums", "bass", "other"]
        
        for target in targets:
            print(f"    - Comparing {target} stems...")
            old_stem = os.path.join(old_stems_dir, f"{target}.wav")
            new_stem = os.path.join(new_stems_dir, f"{target}.wav")
            
            if not os.path.exists(old_stem) or not os.path.exists(new_stem):
                continue
                
            y_old, _ = self.load_audio(old_stem, sr)
            y_new, _ = self.load_audio(new_stem, sr)
            
            # Reuse the detailed detection logic
            stem_events = self._detect_audio_events(y_old, y_new, sr)
            
            if stem_events:
                 changes.append(f"Stem '{target}':")
                 for event in stem_events:
                     changes.append(f"  - {event}")
            else:
                 # changes.append(f"Stem '{target}': No significant changes.")
                 pass

        # Cleanup
        try:
            shutil.rmtree(old_stems_dir)
            shutil.rmtree(new_stems_dir)
        except:
            pass
            
        return changes

    def analyze_diff(self, old_path, new_path, version_name, sr=22050, check_stems=False):
        print(f"[*] Analyzing differences between:\n    Old: {old_path}\n    New: {new_path}")
        
        y_old, _ = self.load_audio(old_path, sr)
        y_new, _ = self.load_audio(new_path, sr)
        
        changes = []
        summary_msg = ""
        
        # 1. Main Mix Analysis
        mix_events = self._detect_audio_events(y_old, y_new, sr)
        
        if not mix_events:
            print("[+] No significant audio changes detected in mix.")
            summary_msg = "No audio changes"
        else:
            print("[*] Detected changes in mix:")
            for event in mix_events:
                print(f"    - {event}")
                changes.append(event)
            summary_msg = f"{len(changes)} audio changes detected"

        # 2. Lyric Analysis
        print("[*] Checking for lyric changes (this may take a moment)...")
        lyric_changes = self.lyrics_differ.compare_lyrics(old_path, new_path)
        if lyric_changes:
            changes.append("--- Lyric Changes ---")
            changes.extend(lyric_changes)
            summary_msg += ", lyrics changed"

        # 3. Deep Analysis (Stems)
        if check_stems:
            stem_changes = self.compare_stems(old_path, new_path, sr)
            if stem_changes:
                changes.append("--- Stem Changes (Deep Analysis) ---")
                changes.extend(stem_changes)
                summary_msg += ", stems changed"

        # Save report
        reporter = ReportGenerator()
        report_path = reporter.save_report(changes, version_name)

        # Version Control Commit
        vcs = VersionControl()
        vcs.commit(new_path, summary_msg, version_name, report_path)



    def _group_indices_to_events(self, indices, hop_length, sr, min_gap_frames=10):
        events = []
        if len(indices) == 0:
            return events

        start_idx = indices[0]
        prev_idx = indices[0]
        
        for idx in indices[1:]:
            if idx - prev_idx > min_gap_frames:
                start_time = librosa.frames_to_time(start_idx, sr=sr, hop_length=hop_length)
                end_time = librosa.frames_to_time(prev_idx, sr=sr, hop_length=hop_length)
                events.append((start_time, end_time))
                start_idx = idx
            prev_idx = idx
            
        start_time = librosa.frames_to_time(start_idx, sr=sr, hop_length=hop_length)
        end_time = librosa.frames_to_time(prev_idx, sr=sr, hop_length=hop_length)
        events.append((start_time, end_time))
        
        return events

    def _classify_segment(self, segment, sr):
        spectral_centroid = librosa.feature.spectral_centroid(y=segment, sr=sr)
        avg_centroid = np.mean(spectral_centroid)
        
        if avg_centroid < 200:
            return "Low-frequency change (Bass/Kick)"
        elif avg_centroid < 2000:
            return "Mid-range change (Vocals/Guitars/Keys)"
        else:
            return "High-frequency change (Cymbals/Air/Hi-hats)"

    def _format_time(self, seconds):
        m, s = divmod(seconds, 60)
        return f"{int(m)}:{int(s):02d}"

def verify_requirements(command):
    try:
        import librosa
        import soundfile
        import torch
        
        print("DEBUG: Imports done")

        if command == "separate":
             pass

        return True
    except ImportError as e:
        print(f"[-] Missing dependency: {e.name}")
        print("    Please run: pip install -r requirements.txt")
        return False

def main():
    parser = argparse.ArgumentParser(description="Remix Readiness Tool: Stem Separation & Audio Diff")
    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Separate Command
    sep_parser = subparsers.add_parser("separate", help="Separate audio into stems")
    sep_parser.add_argument("input_file", help="Path to the input audio file")
    sep_parser.add_argument("--model", default="htdemucs", help="Demucs model to use (default: htdemucs)")

    # Diff Command
    diff_parser = subparsers.add_parser("diff", help="Compare two audio files")
    diff_parser.add_argument("old_file", help="Path to the original/old mix")
    diff_parser.add_argument("new_file", help="Path to the new mix")
    diff_parser.add_argument("--version", default="v1", help="Custom version name for the report (default: v1)")

    # Log Command
    log_parser = subparsers.add_parser("log", help="Show commit history")

    # Revert Command
    revert_parser = subparsers.add_parser("revert", help="Revert a file to a specific commit")
    revert_parser.add_argument("commit", help="Commit hash (full or partial)")
    revert_parser.add_argument("output", help="Output path for reverted audio")

    args = parser.parse_args()

    if not args.command:
        parser.print_help()
        return

    if not verify_requirements(args.command):
        return

    if args.command == "separate":
        if not os.path.exists(args.input_file):
            print(f"[-] Input file not found: {args.input_file}")
            return
        
        separator = StemSeparator()
        # model argument is now for OpenUnmix model (e.g., umxhq, umxl)
        model = args.model if args.model != "htdemucs" else "umxhq"
        separator.separate(args.input_file, model)

    elif args.command == "diff":
        if not os.path.exists(args.old_file):
            print(f"[-] Old file not found: {args.old_file}")
            return
        if not os.path.exists(args.new_file):
            print(f"[-] New file not found: {args.new_file}")
            return

        differ = AudioDiffer()
        differ.analyze_diff(args.old_file, args.new_file, args.version)
        
    elif args.command == "log":
        vcs = VersionControl()
        vcs.log()
        
    elif args.command == "revert":
        vcs = VersionControl()
        vcs.revert(args.commit, args.output)

if __name__ == "__main__":
    main()
