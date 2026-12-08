"""Windows-native desktop helpers: High-DPI, DPAPI encrypted key store, rotating crash logs, updates."""
from __future__ import annotations

import ctypes
import ctypes.wintypes as wintypes
import json
import logging
from logging.handlers import RotatingFileHandler
import os
from pathlib import Path
import re
import subprocess
import sys
import urllib.error
import urllib.request

_SECRET_PATTERNS = [
    re.compile(r'AIza[0-9A-Za-z\-_]{20,}'),
    re.compile(r'(?i)(api[_-]?key|x-goog-api-key|authorization)["\s:=]+[^\s"\',}]+'),
]


def enable_high_dpi() -> bool:
    """Enable per-monitor / system DPI awareness on Windows before creating tk.Tk."""
    if sys.platform != 'win32':
        return False
    try:
        # PROCESS_PER_MONITOR_DPI_AWARE = 2, PROCESS_SYSTEM_DPI_AWARE = 1
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
        return True
    except Exception:
        try:
            ctypes.windll.user32.SetProcessDPIAware()
            return True
        except Exception:
            return False


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [('cbData', wintypes.DWORD), ('pbData', ctypes.POINTER(ctypes.c_char))]


def dpapi_protect(data: bytes) -> bytes:
    """Encrypt bytes for the current Windows user via CryptProtectData."""
    if sys.platform != 'win32':
        raise RuntimeError('Windows DPAPI is available on Windows only')
    if not data:
        return b''
    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    # CRYPTPROTECT_UI_FORBIDDEN = 0x01
    if not crypt32.CryptProtectData(
        ctypes.byref(blob_in), 'PDF REO Studio', None, None, None, 0x01, ctypes.byref(blob_out)
    ):
        raise RuntimeError('Windows DPAPI encryption failed')
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def dpapi_unprotect(data: bytes) -> bytes:
    """Decrypt bytes previously protected with dpapi_protect for the current Windows user."""
    if sys.platform != 'win32':
        raise RuntimeError('Windows DPAPI is available on Windows only')
    if not data:
        return b''
    buf = ctypes.create_string_buffer(data, len(data))
    blob_in = _DATA_BLOB(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    blob_out = _DATA_BLOB()
    crypt32 = ctypes.windll.crypt32
    kernel32 = ctypes.windll.kernel32
    if not crypt32.CryptUnprotectData(
        ctypes.byref(blob_in), None, None, None, None, 0x01, ctypes.byref(blob_out)
    ):
        raise RuntimeError('Windows DPAPI decryption failed')
    try:
        return ctypes.string_at(blob_out.pbData, blob_out.cbData)
    finally:
        kernel32.LocalFree(blob_out.pbData)


def save_encrypted_key(pref_dir: Path, api_key: str) -> bool:
    """Persist API key encrypted with Windows DPAPI (opt-in only)."""
    target = Path(pref_dir) / 'gemini_key.dpapi'
    key = (api_key or '').strip()
    if not key:
        clear_encrypted_key(pref_dir)
        return False
    protected = dpapi_protect(key.encode('utf-8'))
    tmp = target.with_suffix('.tmp')
    tmp.write_bytes(protected)
    os.replace(tmp, target)
    return True


def load_encrypted_key(pref_dir: Path) -> str:
    """Load API key from Windows DPAPI file if present; return '' on missing or failure."""
    target = Path(pref_dir) / 'gemini_key.dpapi'
    if sys.platform != 'win32' or not target.exists():
        return ''
    try:
        raw = target.read_bytes()
        return dpapi_unprotect(raw).decode('utf-8').strip()
    except Exception:
        return ''


def clear_encrypted_key(pref_dir: Path) -> None:
    target = Path(pref_dir) / 'gemini_key.dpapi'
    try:
        target.unlink(missing_ok=True)
    except OSError:
        pass


def redact_secrets(text: str) -> str:
    cleaned = str(text or '')
    for pat in _SECRET_PATTERNS:
        cleaned = pat.sub('[REDACTED]', cleaned)
    return cleaned


def close_crash_logging() -> None:
    logger = logging.getLogger('pdf_reo_studio')
    for h in list(logger.handlers):
        try:
            h.flush()
            h.close()
        except Exception:
            pass
        logger.removeHandler(h)


def setup_crash_logging(pref_dir: Path) -> logging.Logger:
    """Configure a rotating log under pref_dir/logs/reo.log with secret redaction (delay=True avoids Windows file locks)."""
    log_dir = Path(pref_dir) / 'logs'
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / 'reo.log'
    logger = logging.getLogger('pdf_reo_studio')
    logger.setLevel(logging.INFO)
    existing = [h for h in logger.handlers if isinstance(h, RotatingFileHandler)]
    if existing and Path(existing[0].baseFilename) != log_file:
        close_crash_logging()
        existing = []
    if not existing:
        handler = RotatingFileHandler(
            log_file, maxBytes=512 * 1024, backupCount=3, encoding='utf-8', delay=True
        )
        handler.setFormatter(logging.Formatter('%(asctime)s [%(levelname)s] %(message)s'))
        logger.addHandler(handler)
    return logger


def log_exception(pref_dir: Path, context: str, exc_text: str) -> None:
    try:
        logger = setup_crash_logging(pref_dir)
        logger.error('%s: %s', context, redact_secrets(exc_text))
        for h in logger.handlers:
            h.flush()
    except Exception:
        pass


def read_recent_log(pref_dir: Path, max_chars: int = 12000) -> str:
    log_file = Path(pref_dir) / 'logs' / 'reo.log'
    if not log_file.exists():
        return 'ยังไม่มีบันทึกข้อผิดพลาด (No crash log recorded yet)'
    text = log_file.read_text(encoding='utf-8', errors='replace')
    return redact_secrets(text[-max_chars:])


def open_folder_in_explorer(path: Path) -> None:
    folder = Path(path)
    folder.mkdir(parents=True, exist_ok=True)
    if sys.platform == 'win32':
        os.startfile(str(folder))
    elif sys.platform == 'darwin':
        subprocess.Popen(['open', str(folder)])
    else:
        subprocess.Popen(['xdg-open', str(folder)])


def open_printer_properties(printer_name: str) -> None:
    """Open native Windows Printer Properties dialog for the selected printer."""
    if sys.platform != 'win32':
        raise RuntimeError('รองรับ Windows เท่านั้น')
    if not printer_name or not printer_name.strip():
        raise ValueError('กรุณาเลือกเครื่องพิมพ์ก่อน')
    subprocess.Popen(
        ['rundll32.exe', 'printui.dll,PrintUIEntry', '/p', '/n', printer_name.strip()],
        creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0),
    )


def parse_version(tag: str) -> tuple[int, ...]:
    nums = re.findall(r'\d+', str(tag or ''))
    return tuple(int(x) for x in nums[:4]) if nums else (0,)


def check_github_updates(
    repo: str = 'ErrorAerolanna/PDF-REO-Studio-',
    current_version: str = '0.5.0',
    timeout: int = 15,
) -> dict:
    """Opt-in check against GitHub Releases API; never called automatically."""
    url = f'https://api.github.com/repos/{repo}/releases/latest'
    req = urllib.request.Request(
        url,
        headers={'User-Agent': f'PDF-REO-Studio/{current_version}', 'Accept': 'application/vnd.github+json'},
        method='GET',
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as ex:
        if ex.code == 404:
            return {
                'has_update': False,
                'latest': current_version,
                'current': current_version,
                'url': f'https://github.com/{repo}/releases',
                'note': 'ยังไม่มี Release สาธารณะ หรือ Repository ตั้งค่าเป็น Private',
            }
        raise RuntimeError(f'ตรวจสอบอัปเดตไม่สำเร็จ (HTTP {ex.code})') from None
    except (OSError, ValueError):
        raise RuntimeError('ติดต่อ GitHub ไม่สำเร็จ ตรวจสอบอินเทอร์เน็ต') from None

    latest = str(data.get('tag_name') or '').lstrip('vV') or current_version
    has_update = parse_version(latest) > parse_version(current_version)
    return {
        'has_update': has_update,
        'latest': latest,
        'current': current_version,
        'url': data.get('html_url') or f'https://github.com/{repo}/releases',
        'name': data.get('name') or latest,
        'note': 'พบเวอร์ชันใหม่' if has_update else 'คุณกำลังใช้เวอร์ชันล่าสุดแล้ว',
    }
