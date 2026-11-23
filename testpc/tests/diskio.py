"""Lectura y escritura sin caché del sistema, para medir la velocidad real de discos, USB y tarjetas.

En Windows usa CreateFileW con FILE_FLAG_NO_BUFFERING; en Linux, O_DIRECT. Si no es posible,
recurre a E/S normal con fsync (la lectura puede salir más rápida de lo real por la caché).
"""

import ctypes
import mmap
import os
import tempfile
import time

from ..platform_utils import IS_WINDOWS

CHUNK = 4 * 1024 * 1024  # 4 MB, múltiplo de cualquier tamaño de sector

if IS_WINDOWS:
    from ctypes import wintypes

    _k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    _k32.CreateFileW.restype = wintypes.HANDLE
    _k32.CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, ctypes.c_void_p,
                                 wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    _k32.VirtualAlloc.restype = ctypes.c_void_p
    _k32.VirtualAlloc.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD, wintypes.DWORD]
    _k32.VirtualFree.argtypes = [ctypes.c_void_p, ctypes.c_size_t, wintypes.DWORD]
    _k32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                              ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    _k32.WriteFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD,
                               ctypes.POINTER(wintypes.DWORD), ctypes.c_void_p]
    _k32.SetFilePointerEx.argtypes = [wintypes.HANDLE, ctypes.c_longlong, ctypes.c_void_p, wintypes.DWORD]
    _k32.CloseHandle.argtypes = [wintypes.HANDLE]
    _INVALID = ctypes.c_void_p(-1).value
    GENERIC_READ, GENERIC_WRITE = 0x80000000, 0x40000000
    SHARE_RW = 0x1 | 0x2
    CREATE_ALWAYS, OPEN_EXISTING = 2, 3
    NO_BUFFERING, WRITE_THROUGH = 0x20000000, 0x80000000


class RawIO:
    """Archivo o dispositivo abierto sin caché, con un búfer alineado de CHUNK bytes."""

    def __init__(self, path: str, write: bool = False, create: bool = False):
        self.direct = True
        self.path = path
        if IS_WINDOWS:
            access = GENERIC_READ | (GENERIC_WRITE if write else 0)
            disp = CREATE_ALWAYS if create else OPEN_EXISTING
            flags = NO_BUFFERING | (WRITE_THROUGH if write else 0)
            self.h = _k32.CreateFileW(path, access, SHARE_RW, None, disp, flags, None)
            if self.h in (None, _INVALID):
                raise OSError(ctypes.get_last_error(), f"No se puede abrir {path}")
            self.ptr = _k32.VirtualAlloc(None, CHUNK, 0x3000, 0x04)
            self.buf = (ctypes.c_char * CHUNK).from_address(self.ptr)
        else:
            flags = (os.O_RDWR if write else os.O_RDONLY) | (os.O_CREAT | os.O_TRUNC if create else 0)
            try:
                self.fd = os.open(path, flags | getattr(os, "O_DIRECT", 0), 0o600)
            except OSError:
                self.fd = os.open(path, flags, 0o600)
                self.direct = False
            if not hasattr(os, "O_DIRECT"):
                self.direct = False
            self.buf = mmap.mmap(-1, CHUNK)

    def fill_random(self):
        data = os.urandom(CHUNK)
        if IS_WINDOWS:
            ctypes.memmove(self.ptr, data, CHUNK)
        else:
            self.buf.seek(0)
            self.buf.write(data)

    def write_chunk(self) -> int:
        if IS_WINDOWS:
            n = wintypes.DWORD(0)
            if not _k32.WriteFile(self.h, self.ptr, CHUNK, ctypes.byref(n), None):
                raise OSError(ctypes.get_last_error(), "WriteFile")
            return n.value
        try:
            return os.write(self.fd, self.buf)
        except OSError:
            if not self.direct:
                raise
            # Algunos sistemas de archivos no admiten O_DIRECT al escribir: seguimos sin él
            pos = os.lseek(self.fd, 0, os.SEEK_CUR)
            os.close(self.fd)
            self.fd = os.open(self.path, os.O_RDWR)
            os.lseek(self.fd, pos, os.SEEK_SET)
            self.direct = False
            return os.write(self.fd, self.buf)

    def read_chunk(self) -> int:
        if IS_WINDOWS:
            n = wintypes.DWORD(0)
            if not _k32.ReadFile(self.h, self.ptr, CHUNK, ctypes.byref(n), None):
                raise OSError(ctypes.get_last_error(), "ReadFile")
            return n.value
        return os.readv(self.fd, [self.buf])

    def seek(self, offset: int):
        if IS_WINDOWS:
            _k32.SetFilePointerEx(self.h, offset, None, 0)
        else:
            os.lseek(self.fd, offset, os.SEEK_SET)

    def sync(self):
        if not IS_WINDOWS:
            os.fsync(self.fd)

    def close(self):
        try:
            if IS_WINDOWS:
                _k32.CloseHandle(self.h)
                _k32.VirtualFree(self.ptr, 0, 0x8000)
            else:
                os.close(self.fd)
                self.buf.close()
        except Exception:
            pass


def writable_test_dir(root: str) -> str:
    """Carpeta donde escribir el archivo de prueba en la unidad 'root'."""
    candidates = [root]
    tmp = tempfile.gettempdir()
    if os.path.splitdrive(tmp)[0].upper() == os.path.splitdrive(root)[0].upper() or root in ("/", ""):
        candidates.append(tmp)
    if not IS_WINDOWS:
        candidates += [os.path.expanduser("~"), tmp]
    for c in candidates:
        try:
            probe = os.path.join(c, ".testpc_probe")
            with open(probe, "w") as fh:
                fh.write("x")
            os.remove(probe)
            return c
        except OSError:
            continue
    raise OSError(tl_err())


def tl_err():
    from ..i18n import tl
    return tl("No se puede escribir en esta unidad", "This drive is not writable")


def seq_speed(folder: str, size_mb: int, progress=None, cancelled=lambda: False) -> dict:
    """Escribe y lee un archivo de size_mb MB. Devuelve MB/s de escritura y lectura."""
    path = os.path.join(folder, f"testpc_speed_{os.getpid()}.tmp")
    chunks = max(1, size_mb * 1024 * 1024 // CHUNK)
    res = {"write": 0.0, "read": 0.0, "direct": True, "mb": chunks * CHUNK // (1024 * 1024)}
    try:
        f = RawIO(path, write=True, create=True)
        f.fill_random()
        t0 = time.perf_counter()
        for i in range(chunks):
            if cancelled():
                f.close()
                return res
            f.write_chunk()
            if progress:
                progress(i / (2 * chunks))
        f.sync()
        elapsed = time.perf_counter() - t0
        res["direct"] = f.direct
        f.close()
        res["write"] = chunks * CHUNK / 1048576 / max(elapsed, 1e-6)

        f = RawIO(path)
        t0 = time.perf_counter()
        for i in range(chunks):
            if cancelled():
                break
            if f.read_chunk() <= 0:
                break
            if progress:
                progress(0.5 + i / (2 * chunks))
        elapsed = time.perf_counter() - t0
        res["direct"] = res["direct"] and f.direct
        f.close()
        res["read"] = chunks * CHUNK / 1048576 / max(elapsed, 1e-6)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    return res
