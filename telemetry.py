import mmap
import ctypes

class SPageFilePhysics(ctypes.Structure):
    _fields_ = [
        ("packetId", ctypes.c_int),
        ("gas", ctypes.c_float),
        ("brake", ctypes.c_float),
        ("fuel", ctypes.c_float),
        ("gear", ctypes.c_int),
        ("rpms", ctypes.c_int),
        ("steerAngle", ctypes.c_float),
        ("speedKmh", ctypes.c_float),
        ("velocity", ctypes.c_float * 3),
        ("accG", ctypes.c_float * 3),
        ("wheelSlip", ctypes.c_float * 4),
    ]

class TelemetryReader:
    def __init__(self):
        self.size = ctypes.sizeof(SPageFilePhysics)
        self.shm = mmap.mmap(-1, self.size, "Local\\acpmf_physics")

    def read(self):
        self.shm.seek(0)
        data = SPageFilePhysics.from_buffer_copy(self.shm.read(self.size))
        rear_slip = (data.wheelSlip[2] + data.wheelSlip[3]) / 2.0
        return {
            "packet": data.packetId,
            "speed": data.speedKmh,
            "rpm": data.rpms,
            "rear_slip": rear_slip,
        }

    def close(self):
        self.shm.close()