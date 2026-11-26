import csv
import time
from collections import deque
import numpy as np

class HapticDSP:
    def __init__(self, sample_rate=44100, deadzone=0.15, max_slip=1.20, alpha=0.15):
        self.fs = sample_rate
        self.deadzone = deadzone
        self.max_slip = max_slip
        self.alpha = alpha
        
        self.phase = 0.0
        self.intensity = 0.0
        self.freq = 35.0
        
        # Shared buffers for the live visualizer (last 150 frames)
        self.slip_history = deque([0.0] * 150, maxlen=150)
        self.intensity_history = deque([0.0] * 150, maxlen=150)
        self.latest_wave = np.zeros(256)
        
        # CSV Data Logger
        self.log_file = open(f"telemetry_log_{int(time.time())}.csv", "w", newline="")
        self.writer = csv.writer(self.log_file)
        self.writer.writerow(["timestamp", "speed_kmh", "rear_slip", "haptic_intensity", "freq_hz"])
        self.start_time = time.time()
        self.frame_count = 0

    def process_frame(self, telemetry, frames):
        raw_slip = telemetry["rear_slip"]
        
        # 1. Deadzone & Normalization
        if raw_slip < self.deadzone:
            target = 0.0
        else:
            target = min((raw_slip - self.deadzone) / (self.max_slip - self.deadzone), 1.0)
            
        # 2. EMA Smoothing
        self.intensity = (self.alpha * target) + ((1.0 - self.alpha) * self.intensity)
        
        # 3. Frequency Mapping (35 Hz -> 90 Hz)
        self.freq = 35.0 + (self.intensity * 55.0)
        
        # 4. Continuous Phase-Locked Sine Wave
        step = (2.0 * np.pi * self.freq) / self.fs
        phases = self.phase + np.arange(frames) * step
        self.phase = (phases[-1] + step) % (2.0 * np.pi)
        wave = (self.intensity * 0.6) * np.sin(phases)
        
        # Update visual buffers & log every 10th audio callback (~17 Hz)
        self.frame_count += 1
        if self.frame_count % 10 == 0:
            self.slip_history.append(raw_slip)
            self.intensity_history.append(self.intensity)
            self.latest_wave = wave.copy()
            self.writer.writerow([
                round(time.time() - self.start_time, 3),
                round(telemetry["speed"], 1),
                round(raw_slip, 4),
                round(self.intensity, 4),
                round(self.freq, 1)
            ])
            
        return wave

    def close(self):
        self.log_file.close()