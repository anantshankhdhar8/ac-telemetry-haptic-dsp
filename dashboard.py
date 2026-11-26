import sounddevice as sd
import matplotlib.pyplot as plt
from matplotlib.animation import FuncAnimation
from telemetry import TelemetryReader
from dsp import HapticDSP

reader = TelemetryReader()
dsp = HapticDSP()

def audio_callback(outdata, frames, time_info, status):
    telemetry = reader.read()
    wave = dsp.process_frame(telemetry, frames)
    outdata[:, 0] = wave
    outdata[:, 1] = wave

# Setup 2-Panel Live Oscilloscope
plt.style.use("dark_background")
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(9, 5))
fig.canvas.manager.set_window_title("Haptic Telemetry Oscilloscope")

line_slip, = ax1.plot([], [], color="#00d4ff", label="Raw Rear Slip")
line_int, = ax1.plot([], [], color="#ff4b4b", linewidth=2, label="Haptic Intensity (0-1)")
ax1.axhline(dsp.deadzone, color="#888888", linestyle="--", linewidth=1, label="Deadzone (0.15)")
ax1.set_ylim(0, 1.5)
ax1.set_xlim(0, 150)
ax1.set_title("Telemetry Signal vs. Haptic Trigger")
ax1.legend(loc="upper left")

line_wave, = ax2.plot([], [], color="#00ff88", linewidth=1.5)
ax2.set_ylim(-0.7, 0.7)
ax2.set_xlim(0, 256)
ax2.set_title("Live Output Waveform (Earphones)")
ax2.set_xlabel("Audio Buffer Samples (5.8 ms window)")

def update_plot(frame):
    x_hist = range(len(dsp.slip_history))
    line_slip.set_data(x_hist, list(dsp.slip_history))
    line_int.set_data(x_hist, list(dsp.intensity_history))
    line_wave.set_data(range(len(dsp.latest_wave)), dsp.latest_wave)
    ax2.set_title(f"Live Output Waveform | Frequency: {dsp.freq:.1f} Hz | Intensity: {dsp.intensity*100:.0f}%")
    return line_slip, line_int, line_wave

if __name__ == "__main__":
    stream = sd.OutputStream(samplerate=44100, channels=2, blocksize=256, callback=audio_callback)
    stream.start()
    
    # Update visual dashboard at ~20 FPS without blocking audio
    ani = FuncAnimation(fig, update_plot, interval=50, blit=False, cache_frame_data=False)
    plt.tight_layout()
    
    try:
        plt.show()
    finally:
        stream.stop()
        stream.close()
        dsp.close()
        reader.close()
        print("Clean shutdown. CSV telemetry log saved.")