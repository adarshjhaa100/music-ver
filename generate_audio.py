import numpy as np
import soundfile as sf
import os

def generate_sine_wave(freq, duration, sr=22050):
    t = np.linspace(0, duration, int(sr * duration), endpoint=False)
    return 0.5 * np.sin(2 * np.pi * freq * t)

def create_test_files():
    if not os.path.exists("test_audio"):
        os.makedirs("test_audio")

    sr = 22050
    duration = 125.0 # 2 minutes 5 seconds

    print("Generating long mix (125s)...")
    # Base: Sine wave
    mix = generate_sine_wave(440, duration, sr)
    
    # Add some "drums" (low freq bursts) every 1s
    kick = generate_sine_wave(60, 0.1, sr)
    for i in range(0, int(duration)):
        s = int(i * sr)
        mix[s:s+len(kick)] += kick * 0.8

    sf.write("test_audio/long_mix.wav", mix, sr)
    print("Long mix created: test_audio/long_mix.wav")

if __name__ == "__main__":
    create_test_files()
