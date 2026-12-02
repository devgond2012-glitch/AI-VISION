"""
PyAudio compatibility layer using sounddevice for Python versions without binary wheels.
Emulates PyAudio, paInt16, stream.read, stream.write.
"""
import numpy as np
import sounddevice as sd

paInt16 = 2
paFloat32 = 1

class Stream:
    def __init__(self, rate, channels, is_input=False, is_output=False, chunk=512):
        self.rate = rate
        self.channels = channels
        self.is_input = is_input
        self.is_output = is_output
        self.chunk = chunk
        self._closed = False
        
        if is_input:
            self._stream = sd.RawInputStream(
                samplerate=self.rate,
                channels=self.channels,
                dtype='int16',
                blocksize=self.chunk
            )
            self._stream.start()
        elif is_output:
            self._stream = sd.RawOutputStream(
                samplerate=self.rate,
                channels=self.channels,
                dtype='int16',
                blocksize=self.chunk
            )
            self._stream.start()
        else:
            self._stream = None

    def read(self, num_frames, exception_on_overflow=False):
        if not self._stream or self._closed:
            return b'\x00' * (num_frames * 2 * self.channels)
        data, overflowed = self._stream.read(num_frames)
        return bytes(data)

    def write(self, data):
        if not self._stream or self._closed:
            return
        self._stream.write(data)

    def stop_stream(self):
        if self._stream and not self._closed:
            try:
                self._stream.stop()
            except Exception:
                pass

    def close(self):
        if self._stream and not self._closed:
            try:
                self._stream.close()
            except Exception:
                pass
            self._closed = True

class PyAudio:
    paInt16 = paInt16
    paFloat32 = paFloat32

    def __init__(self):
        pass

    def open(self, format=None, channels=1, rate=16000, input=False, output=False, frames_per_buffer=512):
        return Stream(rate=rate, channels=channels, is_input=input, is_output=output, chunk=frames_per_buffer)

    def terminate(self):
        pass

