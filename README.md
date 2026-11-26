# Assetto Corsa Telemetry-to-Haptic DSP Engine

A Software-in-the-Loop (SIL) Digital Signal Processing pipeline that reads live physics telemetry from *Assetto Corsa* and *Assetto Corsa Competizione* via Windows Shared Memory (`acpmf_physics`) and synthesizes low-latency sub-bass tactile waveforms (`35 Hz – 90 Hz`) in real time.

Instead of relying on dedicated tactile hardware (such as ButtKicker bass shakers), this prototype routes synthesized low-frequency audio waves directly to wired headphones or an AUX speaker to simulate rear-axle traction feedback while visualizing the signal pipeline on a live oscilloscope.

---

## System Architecture

```text
[Assetto Corsa / ACC Physics Engine]
       │
       │  Writes C-struct binary telemetry every tick (~60–333 Hz)
       ▼
[Windows Shared Memory: Local\acpmf_physics]
       │
       ▼
[telemetry.py] ──► Unpacks raw RAM bytes via ctypes.Structure (wheelSlip, speedKmh, rpms)
       │
       ▼
[dsp.py]       ──► 1. Rear-axle isolation: (wheelSlip[2] + wheelSlip[3]) / 2
                   2. Deadzone & Normalization (0.15 to 1.20 -> 0.0 to 1.0)
                   3. Exponential Moving Average (EMA) low-pass smoothing
                   4. Continuous phase-locked sine wave synthesis (35 Hz – 90 Hz)
       │
       ├──► [Audio Output]       (256-sample hardware callback @ 44.1 kHz ≈ 5.8 ms buffer)
       ├──► [dashboard.py]       (Live 2-panel Matplotlib Oscilloscope @ ~20 FPS)
       └──► [CSV Flight Log]     (Downsampled ~17 Hz telemetry log -> analyze_session.py)
```

---

## Complete Technical Revision (How Every Piece Works)

### 1. Why Shared Memory (`telemetry.py`)?
* **The Mechanism:** Simulators like *Assetto Corsa* and *ACC* write live physics variables into a named block of Windows RAM (`Local\acpmf_physics`) so external tools can read them without modifying game files or screen-scraping pixels.
* **C-Struct Mapping (`ctypes.Structure`):** RAM stores raw binary bytes. `SPageFilePhysics` acts as a memory map that tells Python the exact byte layout (`packetId`, `gas`, `brake`, `fuel`, `gear`, `rpms`, `steerAngle`, `speedKmh`, `velocity[3]`, `accG[3]`, `wheelSlip[4]`), allowing near-zero-latency reads (`~0.01 ms`).
* **Tire Indexing:** `wheelSlip` is a 4-float array ordered `[Front-Left, Front-Right, Rear-Left, Rear-Right]`. Averaging indices `[2]` and `[3]` isolates rear-axle oversteer and wheelspin.

### 2. Signal Conditioning & DSP Math (`dsp.py`)
Raw physics telemetry jitters rapidly between frames. Feeding raw values straight into an audio buffer causes audible clicking and constant distracting rumble during normal cornering.

* **Deadzone (`0.15`):** Tires flex slightly during normal, high-grip cornering (`wheelSlip < 0.15`). Values below `0.15` are clamped to `0.0` so the output remains completely silent until the rear tires genuinely begin breaking traction.
* **Normalization (`0.15` to `1.20` $\rightarrow$ `0.0` to `1.0`):** Maps the active slip range onto a standardized `0%–100%` intensity scale:
  $$\text{target} = \min\left(\frac{\text{raw\_slip} - 0.15}{1.05},\ 1.0\right)$$
* **Exponential Moving Average (EMA Low-Pass Filter):** Smooths abrupt frame-to-frame spikes so volume transitions never pop or click:
  $$\text{intensity}_t = (\alpha \cdot \text{target}_t) + ((1 - \alpha) \cdot \text{intensity}_{t-1}) \quad (\alpha = 0.15)$$
* **Frequency & Amplitude Modulation:** As smoothed intensity rises from `0.0` to `1.0`, frequency shifts linearly from `35 Hz` (deep, slow rumble) to `90 Hz` (tight, urgent tire judder), while wave amplitude scales up to `0.6` (`60%` max gain to prevent audio clipping).
* **Continuous Phase Accumulation:** Sound waves are computed as $\sin(\phi)$. Resetting $\phi = 0$ every `5.8 ms` audio buffer creates audible discontinuities (static clicks). By storing `self.phase` at the end of each 256-sample chunk and continuing from that exact angle in the next chunk, frequency shifts smoothly without glitches.

### 3. Decoupled Real-Time Threading (`dashboard.py`)
* **Why Terminal `print()` Lags:** Printing text at `60+ Hz` forces the terminal UI to redraw constantly, creating I/O backlogs, display lag, and high memory usage.
* **The Solution:** `sounddevice.OutputStream` runs in a dedicated high-priority C audio thread (`blocksize=256` at `44,100 Hz`), while `matplotlib.animation.FuncAnimation` updates the visual oscilloscope independently on the main thread at `~20 FPS` (`interval=50 ms`).

### 4. Post-Session Analysis (`analyze_session.py`)
* While driving, `dsp.py` logs every 10th audio callback (`~17 Hz`) to a timestamped `telemetry_log_<timestamp>.csv` file.
* `analyze_session.py` parses the latest log file to report **Samples Analyzed**, **Peak Speed (km/h)**, **Peak Rear Slip**, and **Traction Loss (%)** (percentage of session time spent above the `0.05` smoothed intensity threshold).

---

## Repository Structure

```text
ac-telemetry-haptic-dsp/
├── telemetry.py          # Windows Shared Memory (acpmf_physics) C-struct reader
├── dsp.py                # Deadzone filter, EMA smoother, phase-locked synth & CSV logger
├── dashboard.py          # Real-time 2-panel Matplotlib oscilloscope & audio stream runner
├── analyze_session.py    # Offline CLI summary tool for recorded CSV telemetry logs
├── requirements.txt      # Python dependencies (numpy, sounddevice, matplotlib)
├── .gitignore            # Excludes generated telemetry_log_*.csv files and __pycache__
└── README.md             # Architecture documentation and technical reference
```

---

## Setup & Usage

1. **Install dependencies:**
   ```bash
   pip install -r requirements.txt
   ```
2. **Start a driving session:** Launch *Assetto Corsa* or *Assetto Corsa Competizione* and load onto the track (shared memory populates once you are sitting in the car on asphalt).
3. **Run the live haptic engine and oscilloscope:**
   ```bash
   python dashboard.py
   ```
   *(Note: Use wired headphones or an AUX speaker for `<10 ms` latency; standard Bluetooth audio adds `100–250 ms` of codec buffering delay.)*
4. **Analyze your session:** Close the oscilloscope window to cleanly shut down the audio stream and save your CSV log, then run:
   ```bash
   python analyze_session.py
   ```
