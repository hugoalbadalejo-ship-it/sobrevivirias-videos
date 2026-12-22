# -*- coding: utf-8 -*-
"""
Optimizer Pro - Optimizador de FPS, latencia e input lag para Windows 10/11.

Principios de diseño:
  * Antes de tocar un valor se guarda el original en disco. Si no se puede guardar, no se toca.
  * Si un ajuste falla a medias, se deshace lo que ese ajuste ya había cambiado.
  * Después de escribir se vuelve a leer: solo se da por bueno lo que se ha comprobado.
  * Nada de Windows Update, Defender, servicios, controladores ni opciones de arranque.
"""
from __future__ import annotations

import ctypes
import functools
import gc
import ipaddress
import json
import logging
import logging.handlers
import os
import queue
import re
import socket
import statistics
import struct
import subprocess
import sys
import threading
import time
import traceback
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Tuple

IS_WINDOWS = os.name == "nt"
if IS_WINDOWS:
    import winreg
else:  # Permite importar el módulo fuera de Windows; main() se niega a ejecutarse.
    winreg = None  # type: ignore[assignment]

try:
    import customtkinter as ctk
except ImportError:
    ctk = None  # type: ignore[assignment]

APP_NAME = "Optimizer Pro"
APP_VERSION = "1.0.0"
INSTALL_HINT = "python -m pip install --upgrade customtkinter"

DATA_DIR = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "OptimizerPro"
BACKUP_FILE = DATA_DIR / "backup.json"
LOG_FILE = DATA_DIR / "optimizer.log"

file_log = logging.getLogger("optimizer")
file_log.setLevel(logging.INFO)
file_log.addHandler(logging.NullHandler())


def setup_file_log() -> None:
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        handler = logging.handlers.RotatingFileHandler(
            LOG_FILE, maxBytes=512_000, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-7s %(message)s"))
        file_log.addHandler(handler)
    except OSError:
        pass  # Sin archivo de log la app sigue siendo utilizable.


class TweakError(Exception):
    """Error esperado, con un mensaje pensado para el usuario."""


class NotSupported(TweakError):
    """El equipo o la edición de Windows no admite este ajuste."""


# =============================================================================
#  Sistema: administrador, procesos externos
# =============================================================================

def message_box(text: str, icon: int = 0x10) -> None:
    if IS_WINDOWS:
        ctypes.windll.user32.MessageBoxW(None, text, APP_NAME, icon)
    else:
        sys.stderr.write(text + "\n")


def is_admin() -> bool:
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def relaunch_as_admin() -> bool:
    """Relanza la app con UAC. Devuelve True si el usuario aceptó."""
    args = [a for a in sys.argv[1:] if a != "--elevated"] + ["--elevated"]
    exe = sys.executable
    if not getattr(sys, "frozen", False):
        args.insert(0, os.path.abspath(__file__))
        windowless = Path(exe).with_name("pythonw.exe")
        if windowless.exists():
            exe = str(windowless)
    shell_execute = ctypes.windll.shell32.ShellExecuteW
    shell_execute.restype = ctypes.c_void_p
    shell_execute.argtypes = [ctypes.c_void_p, ctypes.c_wchar_p, ctypes.c_wchar_p,
                              ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_int]
    result = shell_execute(None, "runas", exe, subprocess.list2cmdline(args), os.getcwd(), 1)
    return (result or 0) > 32


def already_running() -> bool:
    """Impide dos instancias a la vez: compartirían la misma copia de seguridad."""
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.restype = ctypes.c_void_p
    kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_wchar_p]
    already_running.handle = kernel32.CreateMutexW(None, 0, "OptimizerPro_SingleInstance")
    return ctypes.get_last_error() == 183  # ERROR_ALREADY_EXISTS


def session_user_mismatch() -> Optional[Tuple[str, str]]:
    """
    Si una cuenta estándar eleva con la contraseña de otra cuenta, HKCU pasa a ser el
    del administrador. Devuelve (usuario de la sesión, usuario del proceso) si difieren.
    """
    try:
        wts = ctypes.WinDLL("wtsapi32")
        buffer, size = ctypes.c_wchar_p(), ctypes.c_ulong()
        wts.WTSQuerySessionInformationW.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong, ctypes.c_int,
            ctypes.POINTER(ctypes.c_wchar_p), ctypes.POINTER(ctypes.c_ulong)]
        wts.WTSFreeMemory.argtypes = [ctypes.c_void_p]
        if not wts.WTSQuerySessionInformationW(None, 0xFFFFFFFF, 5,
                                               ctypes.byref(buffer), ctypes.byref(size)):
            return None
        session_user = buffer.value or ""
        wts.WTSFreeMemory(buffer)
        name, length = ctypes.create_unicode_buffer(257), ctypes.c_ulong(257)
        if not ctypes.windll.advapi32.GetUserNameW(name, ctypes.byref(length)):
            return None
        if session_user and session_user.lower() != name.value.lower():
            return session_user, name.value
    except (AttributeError, OSError):
        pass
    return None


def system_dir() -> Path:
    windows = Path(os.environ.get("SystemRoot") or r"C:\Windows")
    # Un Python de 32 bits en Windows de 64 vería SysWOW64 en lugar de System32.
    if os.environ.get("PROCESSOR_ARCHITEW6432"):
        return windows / "Sysnative"
    return windows / "System32"


def run_command(args: List[str], timeout: int = 60, encoding: str = "oem") -> str:
    """Ejecuta un comando sin ventana. Lanza TweakError si falla o tarda demasiado."""
    name = Path(args[0]).name
    try:
        proc = subprocess.run(
            args, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            timeout=timeout, creationflags=0x08000000 if IS_WINDOWS else 0)
    except subprocess.TimeoutExpired:
        raise TweakError(f"{name} no respondió en {timeout} s") from None
    except OSError as exc:
        raise TweakError(f"No se pudo ejecutar {name}: {exc}") from exc
    out = proc.stdout.decode(encoding, "replace").strip()
    err = proc.stderr.decode(encoding, "replace").strip()
    if proc.returncode != 0:
        detail = (err or out or "sin detalles").splitlines()[0]
        raise TweakError(f"{name} devolvió el código {proc.returncode}: {detail}")
    return out


def powershell(script: str, timeout: int = 60) -> str:
    """Ejecuta un script de Windows PowerShell 5.1. El script no debe usar comillas dobles."""
    wrapped = (
        "$ErrorActionPreference='Stop'; $ProgressPreference='SilentlyContinue'; "
        "[Console]::OutputEncoding=[Text.Encoding]::UTF8; "
        "try { " + script + " } catch { [Console]::Error.WriteLine($_.Exception.Message); exit 1 }")
    exe = system_dir() / "WindowsPowerShell" / "v1.0" / "powershell.exe"
    return run_command([str(exe), "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", wrapped],
                       timeout=timeout, encoding="utf-8-sig")


def powercfg(*args: str) -> str:
    return run_command([str(system_dir() / "powercfg.exe"), *args], timeout=30)


# =============================================================================
#  Registro
# =============================================================================

HKCU, HKLM = "HKCU", "HKLM"
REG_SZ, REG_BINARY, REG_DWORD = 1, 3, 4
MISSING = object()  # "el valor no existe"


def _root(name: str) -> int:
    return {HKCU: winreg.HKEY_CURRENT_USER, HKLM: winreg.HKEY_LOCAL_MACHINE}[name]


def reg_read(root: str, path: str, name: str) -> Tuple[Any, int]:
    """Devuelve (valor, tipo), o (MISSING, 0) si la clave o el valor no existen."""
    try:
        with winreg.OpenKey(_root(root), path, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            return winreg.QueryValueEx(key, name)
    except FileNotFoundError:
        return MISSING, 0


def reg_write(root: str, path: str, name: str, value: Any, kind: int) -> None:
    with winreg.CreateKeyEx(_root(root), path, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
        winreg.SetValueEx(key, name, 0, kind, value)


def reg_delete(root: str, path: str, name: str) -> None:
    try:
        with winreg.OpenKey(_root(root), path, 0,
                            winreg.KEY_SET_VALUE | winreg.KEY_WOW64_64KEY) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        pass  # Ya no existía: es el estado que se buscaba.


def reg_key_exists(root: str, path: str) -> bool:
    try:
        with winreg.OpenKey(_root(root), path, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY):
            return True
    except OSError:
        return False


def reg_subkeys(root: str, path: str) -> List[str]:
    names: List[str] = []
    try:
        with winreg.OpenKey(_root(root), path, 0,
                            winreg.KEY_READ | winreg.KEY_WOW64_64KEY) as key:
            while True:
                names.append(winreg.EnumKey(key, len(names)))
    except OSError:
        return names


@dataclass(frozen=True)
class RegValue:
    """
    Un valor del registro. `target` y `default` pueden ser un valor fijo o una función
    que recibe el valor actual (para cambiar solo unos bits). default=MISSING lo borra.
    """
    root: str
    path: str
    name: str
    kind: int
    target: Any
    default: Any = MISSING

    @property
    def ident(self) -> str:
        return f"{self.root}\\{self.path}\\{self.name}"

    def read(self) -> Tuple[Any, int]:
        return reg_read(self.root, self.path, self.name)

    def resolve(self, wanted: Any) -> Any:
        return wanted(self.read()[0]) if callable(wanted) else wanted

    def write(self, value: Any, kind: Optional[int] = None) -> None:
        if value is MISSING:
            reg_delete(self.root, self.path, self.name)
        else:
            reg_write(self.root, self.path, self.name, value, self.kind if kind is None else kind)

    def is_applied(self) -> bool:
        current, kind = self.read()
        return current is not MISSING and kind == self.kind and current == self.resolve(self.target)


# =============================================================================
#  Copia de seguridad de los valores originales
# =============================================================================

def encode_value(value: Any, kind: int) -> Dict[str, Any]:
    if value is MISSING:
        return {"exists": False}
    if isinstance(value, (bytes, bytearray)):
        return {"exists": True, "type": kind, "hex": bytes(value).hex()}
    return {"exists": True, "type": kind, "value": value}


def decode_value(item: Dict[str, Any]) -> Tuple[Any, int]:
    if not item.get("exists"):
        return MISSING, 0
    if "hex" in item:
        return bytes.fromhex(item["hex"]), int(item["type"])
    return item["value"], int(item["type"])


class BackupStore:
    """Guarda el valor original de cada ajuste. El primero guardado nunca se sobrescribe."""

    def __init__(self, path: Path) -> None:
        self.path = path
        self.warning: Optional[str] = None
        self.data: Dict[str, Dict[str, Any]] = {}
        try:
            loaded = json.loads(path.read_text(encoding="utf-8"))["tweaks"]
            if not isinstance(loaded, dict) or not all(isinstance(v, dict) for v in loaded.values()):
                raise ValueError("formato no reconocido")
            self.data = loaded
        except FileNotFoundError:
            pass
        except (OSError, ValueError, KeyError, TypeError) as exc:
            damaged = path.with_name(f"backup.corrupto-{int(time.time())}.json")
            try:
                os.replace(path, damaged)
            except OSError:
                pass
            self.warning = (f"La copia de valores originales no se pudo leer ({exc}). Se ha apartado; "
                            "para revertir se usarán los valores por defecto de Windows.")

    def get(self, tweak_id: str) -> Dict[str, Any]:
        return self.data.get(tweak_id, {})

    def add(self, tweak_id: str, values: Dict[str, Any]) -> None:
        entry = self.data.setdefault(tweak_id, {})
        for key, value in values.items():
            entry.setdefault(key, value)
        self._save()

    def drop(self, tweak_id: str) -> None:
        if self.data.pop(tweak_id, None) is not None:
            self._save()

    def restore_entry(self, tweak_id: str, entry: Dict[str, Any]) -> None:
        if entry:
            self.data[tweak_id] = entry
            self._save()
        else:
            self.drop(tweak_id)

    def _save(self) -> None:
        """Escritura atómica: un corte de luz no deja el archivo a medias."""
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            temp = self.path.with_suffix(".tmp")
            with open(temp, "w", encoding="utf-8") as fh:
                json.dump({"version": 1, "tweaks": self.data}, fh, indent=2, ensure_ascii=False)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(temp, self.path)
        except OSError as exc:
            raise TweakError(f"No se pudo guardar la copia de seguridad: {exc}") from exc


# =============================================================================
#  Contexto de trabajo y adaptadores de red
# =============================================================================

GUID_RE = re.compile(r"[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}")
TCPIP = r"SYSTEM\CurrentControlSet\Services\Tcpip\Parameters\Interfaces"
TCPIP6 = r"SYSTEM\CurrentControlSet\Services\Tcpip6\Parameters\Interfaces"


@dataclass(frozen=True)
class Adapter:
    guid: str  # con llaves: {xxxxxxxx-...}
    alias: str


@dataclass
class Context:
    backup: BackupStore
    log: Callable[[str, str], None]
    _adapters: Optional[List[Adapter]] = field(default=None, repr=False)

    def adapters(self) -> List[Adapter]:
        """Adaptadores activos con salida a internet. Se consulta una vez por tarea."""
        if self._adapters is None:
            self._adapters = find_active_adapters()
        return self._adapters


def find_active_adapters() -> List[Adapter]:
    script = (
        "$idx = @(Get-NetRoute -DestinationPrefix '0.0.0.0/0','::/0' -ErrorAction SilentlyContinue "
        "| Select-Object -ExpandProperty InterfaceIndex -Unique); "
        "$list = @(foreach ($i in $idx) { Get-NetAdapter -InterfaceIndex $i -ErrorAction SilentlyContinue "
        "| Where-Object { $_.Status -eq 'Up' } "
        "| Select-Object @{n='Guid';e={[string]$_.InterfaceGuid}}, @{n='Alias';e={[string]$_.Name}} }); "
        "ConvertTo-Json -Compress -InputObject $list")
    try:
        items = json.loads(powershell(script, timeout=45) or "[]")
    except (TweakError, ValueError) as exc:
        file_log.warning("Get-NetAdapter falló, se usa el registro: %s", exc)
        items = None
    if items is not None:
        if isinstance(items, dict):  # PowerShell 5.1 a veces envuelve la lista en {"value": [...]}
            items = items.get("value", [items])
        return [Adapter("{" + m.group(0) + "}", str(i.get("Alias") or "Adaptador"))
                for i in items if isinstance(i, dict)
                and (m := GUID_RE.search(str(i.get("Guid", ""))))]
    # Plan B: interfaces con dirección IP y puerta de enlace según el registro.
    found = []
    for sub in reg_subkeys(HKLM, TCPIP):
        if not GUID_RE.search(sub):
            continue
        gateways = [reg_read(HKLM, f"{TCPIP}\\{sub}", n)[0] for n in ("DhcpDefaultGateway", "DefaultGateway")]
        if any(g is not MISSING and any(x and x != "0.0.0.0" for x in ([g] if isinstance(g, str) else g or []))
               for g in gateways):
            found.append(Adapter(sub, f"Adaptador {sub[1:9]}"))
    return found


# =============================================================================
#  Aplicación inmediata (sin cerrar sesión) mediante SystemParametersInfo
# =============================================================================

def spi(action: int, ui_param: int, pv_param: Any) -> None:
    """Refresca un ajuste en la sesión actual. El registro ya contiene el valor persistente."""
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    func = user32.SystemParametersInfoW
    func.argtypes = [ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p, ctypes.c_uint]
    func.restype = ctypes.c_int
    if not func(action, ui_param, pv_param, 0x02):  # SPIF_SENDCHANGE
        raise OSError(f"SystemParametersInfo(0x{action:X}) error {ctypes.get_last_error()}")


def _int(root: str, path: str, name: str, fallback: int) -> int:
    value = reg_read(root, path, name)[0]
    try:
        return int(value)
    except (TypeError, ValueError):
        return fallback


def broadcast_setting(area: str) -> None:
    func = ctypes.windll.user32.SendMessageTimeoutW
    func.argtypes = [ctypes.c_void_p, ctypes.c_uint, ctypes.c_size_t, ctypes.c_wchar_p,
                     ctypes.c_uint, ctypes.c_uint, ctypes.c_void_p]
    func(ctypes.c_void_p(0xFFFF), 0x001A, 0, area, 0x0002, 300, None)  # WM_SETTINGCHANGE


KEYBOARD = r"Control Panel\Keyboard"
MOUSE = r"Control Panel\Mouse"
DESKTOP = r"Control Panel\Desktop"
ACCESS = r"Control Panel\Accessibility"
METRICS = r"Control Panel\Desktop\WindowMetrics"


def live_keyboard() -> None:
    spi(0x0017, min(3, max(0, _int(HKCU, KEYBOARD, "KeyboardDelay", 1))), None)
    spi(0x000B, min(31, max(0, _int(HKCU, KEYBOARD, "KeyboardSpeed", 31))), None)


class _AccessKeys(ctypes.Structure):  # STICKYKEYS y TOGGLEKEYS
    _fields_ = [("cbSize", ctypes.c_uint), ("dwFlags", ctypes.c_uint)]


class _FilterKeys(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("dwFlags", ctypes.c_uint), ("iWaitMSec", ctypes.c_uint),
                ("iDelayMSec", ctypes.c_uint), ("iRepeatMSec", ctypes.c_uint), ("iBounceMSec", ctypes.c_uint)]


def live_accessibility() -> None:
    for struct_type, getter, setter, key, fallback in (
            (_AccessKeys, 0x003A, 0x003B, "StickyKeys", 510),
            (_FilterKeys, 0x0032, 0x0033, "Keyboard Response", 126),
            (_AccessKeys, 0x0034, 0x0035, "ToggleKeys", 62)):
        data = struct_type()
        data.cbSize = ctypes.sizeof(struct_type)
        spi(getter, data.cbSize, ctypes.byref(data))
        data.dwFlags = _int(HKCU, f"{ACCESS}\\{key}", "Flags", fallback)
        spi(setter, data.cbSize, ctypes.byref(data))


def live_mouse_acceleration() -> None:
    values = (ctypes.c_int * 3)(_int(HKCU, MOUSE, "MouseThreshold1", 6),
                                _int(HKCU, MOUSE, "MouseThreshold2", 10),
                                _int(HKCU, MOUSE, "MouseSpeed", 1))
    spi(0x0004, 0, ctypes.byref(values))


def live_mouse_sensitivity() -> None:
    spi(0x0071, 0, ctypes.c_void_p(min(20, max(1, _int(HKCU, MOUSE, "MouseSensitivity", 10)))))


# (bit de UserPreferencesMask, acción SPI_SET correspondiente)
EFFECT_BITS = ((1, 0x1003), (2, 0x1005), (3, 0x1007), (10, 0x1015), (11, 0x1017), (33, 0x1043))
EFFECT_MASK = sum(1 << bit for bit, _ in EFFECT_BITS)
DEFAULT_PREFS = bytes.fromhex("9e1e078012000000")


def prefs_with(enabled: bool) -> Callable[[Any], bytes]:
    """Cambia solo los bits de animaciones; ClearType, sombras, etc. quedan como estaban."""
    def convert(current: Any) -> bytes:
        raw = current if isinstance(current, bytes) and len(current) >= 8 else DEFAULT_PREFS
        number = int.from_bytes(raw, "little")
        number = number | EFFECT_MASK if enabled else number & ~EFFECT_MASK
        return number.to_bytes(len(raw), "little")
    return convert


class _AnimationInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_uint), ("iMinAnimate", ctypes.c_int)]


def live_visual_effects() -> None:
    raw = reg_read(HKCU, DESKTOP, "UserPreferencesMask")[0]
    number = int.from_bytes(raw if isinstance(raw, bytes) else DEFAULT_PREFS, "little")
    for bit, action in EFFECT_BITS:
        spi(action, 0, ctypes.c_void_p(number >> bit & 1))
    info = _AnimationInfo(ctypes.sizeof(_AnimationInfo), _int(HKCU, METRICS, "MinAnimate", 1))
    spi(0x0049, info.cbSize, ctypes.byref(info))
    broadcast_setting("ImmersiveColorSet")
    broadcast_setting("TraySettings")


# =============================================================================
#  Ajustes (tweaks)
# =============================================================================

ON, OFF, PARTIAL, UNKNOWN = "on", "off", "partial", "unknown"
CAT_FPS, CAT_INPUT, CAT_NET = "fps", "input", "net"


class Tweak:
    has_switch = True

    def __init__(self, tid: str, category: str, icon: str, title: str, desc: str,
                 note: str = "", reboot: bool = False) -> None:
        self.id, self.category, self.icon = tid, category, icon
        self.title, self.desc, self.note, self.reboot = title, desc, note, reboot

    def state(self, ctx: Context) -> str:
        raise NotImplementedError

    def apply(self, ctx: Context) -> None:
        raise NotImplementedError

    def revert(self, ctx: Context, to_defaults: bool = False) -> None:
        """Restaura los valores guardados; sin copia (o con to_defaults), los de Windows."""
        raise NotImplementedError


class RegistryTweak(Tweak):
    def __init__(self, *args: Any, values: Tuple[RegValue, ...] = (),
                 live: Optional[Callable[[], None]] = None, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._values, self._live = values, live

    def values(self, ctx: Context) -> List[RegValue]:
        return list(self._values)

    def revert_values(self, ctx: Context) -> List[RegValue]:
        return self.values(ctx)

    def state(self, ctx: Context) -> str:
        values = self.values(ctx)
        if not values:
            return UNKNOWN
        applied = [v for v in values if v.is_applied()]
        if len(applied) == len(values):
            return ON
        # Los valores que ya coinciden de fábrica no cuentan como «parcialmente aplicado».
        return PARTIAL if any(callable(v.target) or v.target != v.default for v in applied) else OFF

    def _write_all(self, ctx: Context, plan: List[Tuple[RegValue, Any, Optional[int]]]) -> None:
        """Escribe y verifica. Si algo falla, deja todo como estaba antes de empezar."""
        before = [(v, *v.read()) for v, _, _ in plan]
        try:
            for value, data, kind in plan:
                value.write(data, kind)
                if value.read()[0] != data:
                    raise TweakError(f"Windows no conservó el valor {value.name}")
        except (OSError, TweakError, TypeError, ValueError, OverflowError) as exc:
            for value, data, kind in before:
                try:
                    value.write(data, kind or None)
                except OSError as undo_exc:
                    ctx.log("error", f"No se pudo deshacer {value.name}: {undo_exc}")
            if isinstance(exc, PermissionError):
                raise TweakError("Windows denegó el acceso al registro (¿directiva de empresa o antivirus?)") from exc
            raise exc if isinstance(exc, TweakError) else TweakError(str(exc)) from exc

    def _refresh_session(self, ctx: Context) -> None:
        if self._live is None:
            return
        try:
            self._live()
        except (OSError, AttributeError, ctypes.ArgumentError) as exc:
            file_log.warning("%s: %s", self.id, exc)
            ctx.log("warn", f"{self.title}: guardado, pero se notará al volver a iniciar sesión.")

    def apply(self, ctx: Context) -> None:
        values = self.values(ctx)
        previous_entry = dict(ctx.backup.get(self.id))
        ctx.backup.add(self.id, {v.ident: encode_value(*v.read()) for v in values})
        try:
            self._write_all(ctx, [(v, v.resolve(v.target), None) for v in values])
        except TweakError:
            ctx.backup.restore_entry(self.id, previous_entry)
            raise
        self._refresh_session(ctx)

    def revert(self, ctx: Context, to_defaults: bool = False) -> None:
        saved = {} if to_defaults else ctx.backup.get(self.id)
        plan: List[Tuple[RegValue, Any, Optional[int]]] = []
        for value in self.revert_values(ctx):
            item = saved.get(value.ident)
            if item is not None:
                try:
                    data, kind = decode_value(item)
                    plan.append((value, data, kind or None))
                    continue
                except (KeyError, TypeError, ValueError):
                    ctx.log("warn", f"Copia ilegible de {value.name}: se usa el valor de Windows.")
            elif saved:
                continue  # No se modificó desde esta app: no se toca.
            plan.append((value, value.resolve(value.default), None))
        self._write_all(ctx, plan)
        self._refresh_session(ctx)
        ctx.backup.drop(self.id)


class NagleTweak(RegistryTweak):
    """TcpAckFrequency y TCPNoDelay en cada adaptador activo."""

    @staticmethod
    def _for_guid(guid: str) -> List[RegValue]:
        path = f"{TCPIP}\\{guid}"
        return [RegValue(HKLM, path, "TcpAckFrequency", REG_DWORD, 1),
                RegValue(HKLM, path, "TCPNoDelay", REG_DWORD, 1)]

    def values(self, ctx: Context) -> List[RegValue]:
        return [v for a in ctx.adapters() if reg_key_exists(HKLM, f"{TCPIP}\\{a.guid}")
                for v in self._for_guid(a.guid)]

    def revert_values(self, ctx: Context) -> List[RegValue]:
        # Incluye adaptadores modificados en su día aunque ahora estén desconectados.
        guids = {a.guid.lower(): a.guid for a in ctx.adapters()}
        for ident in ctx.backup.get(self.id):
            match = GUID_RE.search(ident)
            if match:
                guid = "{" + match.group(0) + "}"
                guids[guid.lower()] = guid
        return [v for g in guids.values() if reg_key_exists(HKLM, f"{TCPIP}\\{g}")
                for v in self._for_guid(g)]

    def apply(self, ctx: Context) -> None:
        if not self.values(ctx):
            raise TweakError("No hay ningún adaptador de red conectado a internet")
        super().apply(ctx)
        ctx.log("info", "Adaptadores: " + ", ".join(a.alias for a in ctx.adapters()))


PLAN_OWN = "7c1f0a52-3d0e-4b7a-9a4e-0f5b6d2c91e7"  # GUID propio: así se reconoce y se borra sin dudas
PLAN_ULTIMATE = "e9a42b02-d5df-448d-aa00-03f14749eb61"
PLAN_HIGH = "8c5e7fda-e8bf-4a96-9a85-a6e23a8c635c"
PLAN_BALANCED = "381b4222-f694-41f0-9685-ff5bb260df2e"
ULTIMATE_NAME = re.compile(r"ultimate performance|m.ximo rendimiento", re.I)


def list_plans() -> Dict[str, str]:
    plans = {}
    for line in powercfg("/list").splitlines():
        match = GUID_RE.search(line)
        if match:
            name = re.search(r"\((.*)\)", line[match.end():])
            plans[match.group(0).lower()] = name.group(1) if name else ""
    return plans


def active_plan() -> str:
    match = GUID_RE.search(powercfg("/getactivescheme"))
    if not match:
        raise NotSupported("No se pudo leer el plan de energía activo")
    return match.group(0).lower()


class PowerPlanTweak(Tweak):
    def state(self, ctx: Context) -> str:
        active = active_plan()
        if active in (PLAN_OWN, PLAN_ULTIMATE) or ULTIMATE_NAME.search(list_plans().get(active, "")):
            return ON
        return OFF

    def apply(self, ctx: Context) -> None:
        previous, plans = active_plan(), list_plans()
        usb_on = USB_TWEAK.is_on(ctx)
        target = next((g for g, name in plans.items()
                       if g in (PLAN_OWN, PLAN_ULTIMATE) or ULTIMATE_NAME.search(name)), None)
        created = False
        if target is None:
            for source, label in ((PLAN_ULTIMATE, "Máximo rendimiento"), (PLAN_HIGH, "Alto rendimiento")):
                try:
                    powercfg("/duplicatescheme", source, PLAN_OWN)
                except TweakError as exc:
                    ctx.log("warn", f"Plan «{label}» no disponible en este equipo ({exc})")
                    continue
                target, created = PLAN_OWN, True
                try:
                    powercfg("/changename", PLAN_OWN, f"{label} ({APP_NAME})", "Creado por " + APP_NAME)
                except TweakError:
                    pass  # Solo afecta al nombre visible.
                break
        if target is None:
            raise NotSupported("Este equipo no permite planes de energía de alto rendimiento")
        try:
            ctx.backup.add(self.id, {"previous": previous, "target": target})
            powercfg("/setactive", target)
            if active_plan() != target:
                raise TweakError("Windows no activó el plan (¿lo gestiona el fabricante o tu empresa?)")
        except TweakError:
            powercfg("/setactive", previous)
            if created:
                powercfg("/delete", PLAN_OWN)
            ctx.backup.drop(self.id)
            raise
        if usb_on:  # El ajuste USB vive dentro de cada plan: hay que llevarlo al nuevo.
            USB_TWEAK.apply(ctx)

    def revert(self, ctx: Context, to_defaults: bool = False) -> None:
        saved, plans, active = ctx.backup.get(self.id), list_plans(), active_plan()
        usb_on = USB_TWEAK.is_on(ctx)
        ours = active == PLAN_OWN or active == saved.get("target")
        if to_defaults or ours or (not saved and self.state(ctx) == ON):
            wanted = PLAN_BALANCED if to_defaults else str(saved.get("previous", PLAN_BALANCED))
            if wanted not in plans or wanted == PLAN_OWN:
                wanted = PLAN_BALANCED
            powercfg("/setactive", wanted)
            if active_plan() != wanted:
                raise TweakError("Windows no aceptó el cambio de plan de energía")
            if usb_on:
                USB_TWEAK.apply(ctx)
        else:
            ctx.log("info", "El plan activo lo has elegido tú después: se respeta.")
        if PLAN_OWN in plans:
            powercfg("/delete", PLAN_OWN)
        ctx.backup.drop(self.id)


SUB_USB = "2a737441-1930-4402-8d77-b2bebba308a3"
USB_SUSPEND = "48e6b7a6-50f5-4782-a5d4-53bb8f07e226"


class UsbSuspendTweak(Tweak):
    @staticmethod
    def _read(plan: str) -> Tuple[int, int]:
        """Valores (con corriente, con batería). Se leen por posición: el texto depende del idioma."""
        for query in ("/qh", "/q"):  # /qh incluye los ajustes ocultos
            try:
                found = re.findall(r"0x([0-9a-fA-F]{8})\b", powercfg(query, plan, SUB_USB, USB_SUSPEND))
            except TweakError:
                continue
            if len(found) >= 2:
                return int(found[-2], 16), int(found[-1], 16)
        raise NotSupported("Este equipo no ofrece la suspensión selectiva de USB")

    @staticmethod
    def _write(plan: str, ac: int, dc: int) -> None:
        powercfg("/setacvalueindex", plan, SUB_USB, USB_SUSPEND, str(ac))
        powercfg("/setdcvalueindex", plan, SUB_USB, USB_SUSPEND, str(dc))

    def state(self, ctx: Context) -> str:
        ac, dc = self._read(active_plan())
        return ON if ac == dc == 0 else PARTIAL if 0 in (ac, dc) else OFF

    def is_on(self, ctx: Context) -> bool:
        try:
            return self.state(ctx) == ON
        except TweakError:
            return False

    def apply(self, ctx: Context) -> None:
        plan = active_plan()
        before = self._read(plan)
        previous_entry = dict(ctx.backup.get(self.id))
        ctx.backup.add(self.id, {plan: list(before)})
        try:
            self._write(plan, 0, 0)
            powercfg("/setactive", plan)  # Reactivar el plan hace efectivo el cambio.
            if self._read(plan) != (0, 0):
                raise TweakError("Windows no conservó el ajuste de USB")
        except TweakError:
            try:
                self._write(plan, *before)
            finally:
                ctx.backup.restore_entry(self.id, previous_entry)
            raise

    def revert(self, ctx: Context, to_defaults: bool = False) -> None:
        plans, active = list_plans(), active_plan()
        saved = {p: v for p, v in ctx.backup.get(self.id).items() if p in plans}
        targets = {p: (1, 1) for p in {active, *saved}} if to_defaults or not saved else saved
        for plan, pair in targets.items():
            ac, dc = (1 if int(x) else 0 for x in pair)
            self._write(plan, ac, dc)
        powercfg("/setactive", active)
        ctx.backup.drop(self.id)


# --- DNS ---------------------------------------------------------------------

DNS_PROVIDERS = {
    "cloudflare": ("Cloudflare", ("1.1.1.1", "1.0.0.1"), ("2606:4700:4700::1111", "2606:4700:4700::1001")),
    "google": ("Google", ("8.8.8.8", "8.8.4.4"), ("2001:4860:4860::8888", "2001:4860:4860::8844")),
}


def dns_latency(server: str, tries: int = 4) -> Optional[float]:
    """Mediana en ms de una consulta DNS real, o None si el servidor no responde."""
    samples = []
    for attempt in range(tries):
        ident = (os.getpid() + attempt) & 0xFFFF
        packet = struct.pack(">HHHHHH", ident, 0x0100, 1, 0, 0, 0)
        packet += b"\x07example\x03com\x00" + struct.pack(">HH", 1, 1)
        try:
            with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
                sock.settimeout(1.5)
                sock.connect((server, 53))
                start = time.perf_counter()
                sock.send(packet)
                reply = sock.recv(512)
                if len(reply) >= 12 and reply[:2] == packet[:2] and reply[3] & 0x0F == 0:
                    samples.append((time.perf_counter() - start) * 1000)
        except OSError:
            continue
    return statistics.median(samples) if samples else None


def split_servers(raw: Any) -> List[str]:
    """Direcciones IP válidas de un valor NameServer; descarta cualquier otra cosa."""
    result = []
    for part in re.split(r"[,\s]+", raw if isinstance(raw, str) else ""):
        try:
            result.append(str(ipaddress.ip_address(part)))
        except ValueError:
            continue
    return result


class DnsTweak(Tweak):
    has_switch = False

    @staticmethod
    def static_servers(guid: str) -> Tuple[List[str], List[str]]:
        return tuple(split_servers(reg_read(HKLM, f"{base}\\{guid}", "NameServer")[0])  # type: ignore
                     for base in (TCPIP, TCPIP6))

    def state(self, ctx: Context) -> str:
        return ON if ctx.backup.get(self.id) else OFF

    def describe(self, ctx: Context) -> str:
        parts = []
        for adapter in ctx.adapters():
            v4, v6 = self.static_servers(adapter.guid)
            label = next((name for name, a, _ in DNS_PROVIDERS.values() if v4 and v4[0] in a), None)
            parts.append(f"{adapter.alias}: " + (label or ", ".join(v4 + v6) or "automático (DHCP)"))
        return "  ·  ".join(parts) or "sin conexión a internet"

    @staticmethod
    def _set(guid: str, v4: List[str], v6: List[str]) -> None:
        select = (f"$a = Get-NetAdapter -IncludeHidden | Where-Object {{ $_.InterfaceGuid -eq '{guid}' }}; "
                  "if (-not $a) { throw 'El adaptador ya no existe' }; "
                  "Set-DnsClientServerAddress -InterfaceIndex $a.ifIndex ")
        powershell(select + "-ResetServerAddresses")
        for servers, required in ((v4, True), (v6, not v4)):
            if not servers:
                continue
            try:
                powershell(select + "-ServerAddresses @(" + ",".join(f"'{s}'" for s in servers) + ")")
            except TweakError:
                if required:
                    raise
                # Adaptador sin IPv6: con los servidores IPv4 es suficiente.

    def set_provider(self, ctx: Context, key: str) -> None:
        name, v4, v6 = DNS_PROVIDERS[key]
        if not ctx.adapters():
            raise TweakError("No hay ningún adaptador de red conectado a internet")
        latency = dns_latency(v4[0])
        if latency is None:
            raise TweakError(f"{v4[0]} no responde desde tu red: no se cambia nada para no dejarte sin internet")
        ctx.log("info", f"{name} responde en {latency:.0f} ms")
        self._change(ctx, list(v4), list(v6))

    def set_dhcp(self, ctx: Context) -> None:
        if not ctx.adapters():
            raise TweakError("No hay ningún adaptador de red conectado a internet")
        self._change(ctx, [], [])

    def _change(self, ctx: Context, v4: List[str], v6: List[str]) -> None:
        for adapter in ctx.adapters():
            old = self.static_servers(adapter.guid)
            ctx.backup.add(self.id, {adapter.guid: {"v4": old[0], "v6": old[1]}})
            try:
                self._set(adapter.guid, v4, v6)
                if self.static_servers(adapter.guid)[0] != v4:
                    raise TweakError("Windows no conservó los servidores DNS")
            except TweakError:
                ctx.log("warn", f"{adapter.alias}: se restaura el DNS anterior")
                self._set(adapter.guid, *old)
                raise
            ctx.log("ok", f"{adapter.alias}: DNS " + (", ".join(v4) if v4 else "automático (DHCP)"))
        flush_dns()

    def revert(self, ctx: Context, to_defaults: bool = False) -> None:
        saved = ctx.backup.get(self.id)
        if not saved and not to_defaults:
            return
        targets = {a.guid: {} for a in ctx.adapters()} if to_defaults else {}
        targets.update({g: ({} if to_defaults else v) for g, v in saved.items() if GUID_RE.search(g)})
        for guid, servers in targets.items():
            if not reg_key_exists(HKLM, f"{TCPIP}\\{guid}"):
                continue  # Adaptador desinstalado desde entonces.
            clean_guid = "{" + GUID_RE.search(guid).group(0) + "}"  # type: ignore[union-attr]
            self._set(clean_guid, split_servers(",".join(servers.get("v4", []))),
                      split_servers(",".join(servers.get("v6", []))))
        flush_dns()
        ctx.backup.drop(self.id)


def flush_dns() -> None:
    run_command([str(system_dir() / "ipconfig.exe"), "/flushdns"], timeout=30)


# --- Catálogo ----------------------------------------------------------------

PROFILE = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Multimedia\SystemProfile"
GAMES = PROFILE + r"\Tasks\Games"
GAMEDVR = r"Software\Microsoft\Windows\CurrentVersion\GameDVR"
GAMEBAR = r"Software\Microsoft\GameBar"
EXPLORER = r"Software\Microsoft\Windows\CurrentVersion\Explorer"


def without_hotkey(fallback: int) -> Callable[[Any], str]:
    """Quita los bits «activado» (1) y «atajo de teclado» (4); respeta el resto."""
    def convert(current: Any) -> str:
        try:
            flags = int(current)
        except (TypeError, ValueError):
            flags = fallback
        return str(flags & ~0b101)
    return convert


USB_TWEAK = UsbSuspendTweak(
    "usb_suspend", CAT_INPUT, "🔌", "Desactivar la suspensión selectiva de USB",
    "Impide que Windows duerma los puertos USB. Evita microcortes y el retraso al despertar "
    "de ratón, teclado y mando.",
    note="En portátiles gasta algo más de batería.")

DNS_TWEAK = DnsTweak("dns", CAT_NET, "🌍", "Servidor DNS", "")

TWEAKS: List[Tweak] = [
    PowerPlanTweak(
        "power_plan", CAT_FPS, "⚡", "Plan de energía «Máximo rendimiento»",
        "Evita que la CPU baje de frecuencia entre fotogramas. Si tu equipo no admite este plan, "
        "se usa «Alto rendimiento».",
        note="Más consumo y temperatura. En portátiles, úsalo enchufado."),
    RegistryTweak(
        "game_dvr", CAT_FPS, "🎮", "Desactivar Xbox Game Bar y capturas en segundo plano",
        "Apaga Game Bar, Game DVR y la grabación continua. El Modo Juego de Windows no se toca.",
        note="Ryzen 7900X3D, 7950X3D, 9900X3D y 9950X3D: no lo actives. Usan Game Bar para "
             "llevar el juego a los núcleos con más caché.",
        reboot=True,
        values=(
            RegValue(HKCU, GAMEDVR, "AppCaptureEnabled", REG_DWORD, 0),
            RegValue(HKCU, GAMEDVR, "HistoricalCaptureEnabled", REG_DWORD, 0),
            RegValue(HKCU, r"System\GameConfigStore", "GameDVR_Enabled", REG_DWORD, 0, 1),
            RegValue(HKCU, GAMEBAR, "UseNexusForGameBarEnabled", REG_DWORD, 0),
            RegValue(HKCU, GAMEBAR, "ShowStartupPanel", REG_DWORD, 0),
            RegValue(HKLM, r"SOFTWARE\Policies\Microsoft\Windows\GameDVR", "AllowGameDVR", REG_DWORD, 0),
        )),
    RegistryTweak(
        "visual_effects", CAT_FPS, "✨", "Desactivar transparencias y animaciones",
        "Quita la transparencia y las animaciones de ventanas, menús y barra de tareas. "
        "El suavizado de fuentes se mantiene.",
        live=live_visual_effects,
        values=(
            RegValue(HKCU, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize",
                     "EnableTransparency", REG_DWORD, 0, 1),
            RegValue(HKCU, EXPLORER + r"\VisualEffects", "VisualFXSetting", REG_DWORD, 3),
            RegValue(HKCU, EXPLORER + r"\Advanced", "TaskbarAnimations", REG_DWORD, 0, 1),
            RegValue(HKCU, METRICS, "MinAnimate", REG_SZ, "0", "1"),
            RegValue(HKCU, DESKTOP, "UserPreferencesMask", REG_BINARY, prefs_with(False), prefs_with(True)),
        )),
    RegistryTweak(
        "game_priority", CAT_FPS, "🚀", "Prioridad de CPU y GPU para juegos",
        "Reserva menos CPU para tareas de fondo (SystemResponsiveness = 10) y sube la prioridad "
        "del perfil «Games».",
        note="Se usa 10 y no 0: Windows trata cualquier valor menor que 10 como si fuera 20.",
        reboot=True,
        values=(
            RegValue(HKLM, PROFILE, "SystemResponsiveness", REG_DWORD, 10, 20),
            RegValue(HKLM, GAMES, "GPU Priority", REG_DWORD, 8, 8),
            RegValue(HKLM, GAMES, "Priority", REG_DWORD, 6, 2),
            RegValue(HKLM, GAMES, "Scheduling Category", REG_SZ, "High", "Medium"),
            RegValue(HKLM, GAMES, "SFIO Priority", REG_SZ, "High", "Normal"),
        )),
    USB_TWEAK,
    RegistryTweak(
        "keyboard_speed", CAT_INPUT, "⌨", "Respuesta máxima del teclado",
        "KeyboardDelay a 0 y KeyboardSpeed a 31: al mantener una tecla, la repetición empieza antes "
        "y va más rápida.",
        live=live_keyboard,
        values=(
            RegValue(HKCU, KEYBOARD, "KeyboardDelay", REG_SZ, "0", "1"),
            RegValue(HKCU, KEYBOARD, "KeyboardSpeed", REG_SZ, "31", "31"),
        )),
    RegistryTweak(
        "sticky_keys", CAT_INPUT, "🔕", "Desactivar Teclas Filtro y Teclas Especiales",
        "Apaga Teclas Filtro, Especiales y de Alternancia, y sus atajos. Pulsar Mayús cinco veces "
        "ya no te sacará de la partida.",
        note="No lo actives si usas estas funciones de accesibilidad.",
        live=live_accessibility,
        values=(
            RegValue(HKCU, ACCESS + r"\StickyKeys", "Flags", REG_SZ, without_hotkey(510), "510"),
            RegValue(HKCU, ACCESS + r"\Keyboard Response", "Flags", REG_SZ, without_hotkey(126), "126"),
            RegValue(HKCU, ACCESS + r"\ToggleKeys", "Flags", REG_SZ, without_hotkey(62), "62"),
        )),
    RegistryTweak(
        "mouse_accel", CAT_INPUT, "🖱", "Desactivar la aceleración del ratón",
        "Desmarca «Mejorar la precisión del puntero»: la misma distancia con la mano mueve siempre "
        "lo mismo el cursor.",
        live=live_mouse_acceleration,
        values=(
            RegValue(HKCU, MOUSE, "MouseSpeed", REG_SZ, "0", "1"),
            RegValue(HKCU, MOUSE, "MouseThreshold1", REG_SZ, "0", "6"),
            RegValue(HKCU, MOUSE, "MouseThreshold2", REG_SZ, "0", "10"),
        )),
    RegistryTweak(
        "mouse_curve", CAT_INPUT, "🎯", "Sensibilidad 1:1 y curva lineal",
        "Pone la velocidad del puntero en 6/11 (sin escalado) y una curva lineal, por si algún "
        "juego vuelve a activar la aceleración.",
        note="Si tenías otra velocidad, notarás el cambio en el escritorio y en juegos sin Raw Input.",
        live=live_mouse_sensitivity,
        reboot=True,
        values=(
            RegValue(HKCU, MOUSE, "MouseSensitivity", REG_SZ, "10", "10"),
            RegValue(HKCU, MOUSE, "SmoothMouseXCurve", REG_BINARY,
                     bytes.fromhex("0000000000000000" "C0CC0C0000000000" "8099190000000000"
                                   "4066260000000000" "0033330000000000"),
                     bytes.fromhex("0000000000000000" "156E000000000000" "0040010000000000"
                                   "29DC030000000000" "0000280000000000")),
            RegValue(HKCU, MOUSE, "SmoothMouseYCurve", REG_BINARY,
                     bytes.fromhex("0000000000000000" "0000380000000000" "0000700000000000"
                                   "0000A80000000000" "0000E00000000000"),
                     bytes.fromhex("0000000000000000" "FD11010000000000" "0024040000000000"
                                   "00FC120000000000" "00C0BB0100000000")),
        )),
    NagleTweak(
        "nagle", CAT_NET, "📡", "Desactivar el algoritmo de Nagle",
        "TCPNoDelay y TcpAckFrequency = 1 en los adaptadores activos: los paquetes pequeños se "
        "envían y confirman sin esperar.",
        note="Solo afecta a juegos que usan TCP. La mayoría de shooters usan UDP y no lo notan.",
        reboot=True),
    RegistryTweak(
        "net_throttling", CAT_NET, "🚦", "Desactivar la limitación de red de Windows",
        "NetworkThrottlingIndex = FFFFFFFF: Windows deja de limitar los paquetes de red mientras "
        "hay audio o vídeo en marcha.",
        reboot=True,
        values=(RegValue(HKLM, PROFILE, "NetworkThrottlingIndex", REG_DWORD, 0xFFFFFFFF, 10),)),
    DNS_TWEAK,
]
TWEAKS_BY_ID = {t.id: t for t in TWEAKS}
X3D_DUAL_CCD = re.compile(r"\b(79[05]0|99[05]0)X3D", re.I)


# =============================================================================
#  Limpieza
# =============================================================================

@dataclass
class CleanStats:
    files: int = 0
    size: int = 0
    skipped: int = 0


def is_safe_temp_dir(path: Path) -> bool:
    """TEMP puede estar mal configurado (p. ej. D:\\). Solo se limpia si es claramente una carpeta temporal."""
    parts = [p.lower() for p in path.parts[1:]]
    return path.is_absolute() and bool(parts) and any(p in ("temp", "tmp") for p in parts[-2:])


def clean_folder(folder: Path, stats: CleanStats, min_age_hours: float = 0, suffix: str = "") -> None:
    """Borra el contenido (no la carpeta). No sigue enlaces y se salta lo que esté en uso."""
    limit = time.time() - min_age_hours * 3600
    try:
        entries = list(os.scandir(folder))
    except OSError:
        return
    for entry in entries:
        try:
            info = entry.stat(follow_symlinks=False)
            reparse = getattr(info, "st_file_attributes", 0) & 0x400
            if entry.is_symlink() or reparse:
                stats.skipped += 1
                continue
            recent = min_age_hours > 0 and max(info.st_mtime, info.st_ctime) > limit
            if entry.is_dir(follow_symlinks=False):
                if suffix:
                    continue
                clean_folder(Path(entry.path), stats, min_age_hours)
                if not recent:
                    try:
                        os.rmdir(entry.path)
                    except OSError:
                        pass  # No quedó vacía: contiene archivos en uso o recientes.
            elif recent:
                stats.skipped += 1
            elif not suffix or entry.name.lower().endswith(suffix):
                os.remove(entry.path)
                stats.files += 1
                stats.size += info.st_size
        except OSError:
            stats.skipped += 1


def report_clean(ctx: Context, stats: CleanStats) -> None:
    text = f"{stats.files} archivos borrados, {stats.size / 1_048_576:.1f} MB liberados"
    if stats.skipped:
        text += f" ({stats.skipped} omitidos: en uso, recientes o enlaces)"
    ctx.log("ok", text)


def clean_temp_files(ctx: Context) -> None:
    windows = Path(os.environ.get("SystemRoot") or r"C:\Windows")
    folders = {Path(os.environ[v]) for v in ("TEMP", "TMP") if os.environ.get(v)}
    folders |= {Path(os.environ.get("LOCALAPPDATA", "")) / "Temp", windows / "Temp"}
    stats = CleanStats()
    for folder in sorted(folders):
        if is_safe_temp_dir(folder):
            ctx.log("info", f"Limpiando {folder}")
            clean_folder(folder, stats, min_age_hours=24)
        else:
            ctx.log("warn", f"Se omite {folder}: no parece una carpeta temporal")
    ctx.log("info", f"Limpiando {windows / 'Prefetch'}")
    clean_folder(windows / "Prefetch", stats, suffix=".pf")
    report_clean(ctx, stats)


def clean_shader_cache(ctx: Context) -> None:
    local = os.environ.get("LOCALAPPDATA")
    if not local:
        raise TweakError("No se encontró la carpeta LOCALAPPDATA")
    base, low = Path(local), Path(local).with_name("LocalLow")
    folders = [base / "D3DSCache", base / "NVIDIA" / "DXCache", base / "NVIDIA" / "GLCache",
               low / "NVIDIA" / "PerDriverVersion" / "DXCache", low / "NVIDIA" / "PerDriverVersion" / "GLCache",
               base / "AMD" / "DxCache", base / "AMD" / "DxcCache", base / "AMD" / "GLCache",
               base / "AMD" / "VkCache", low / "Intel" / "ShaderCache"]
    stats = CleanStats()
    for folder in folders:
        if folder.is_dir():
            ctx.log("info", f"Limpiando {folder}")
            clean_folder(folder, stats)
    report_clean(ctx, stats)


def clean_network(ctx: Context) -> None:
    flush_dns()
    ctx.log("ok", "Caché DNS vaciada")
    run_command([str(system_dir() / "netsh.exe"), "interface", "ip", "delete", "arpcache"], timeout=30)
    ctx.log("ok", "Caché ARP vaciada")


# =============================================================================
#  Punto de restauración
# =============================================================================

RESTORE_KEY = r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\SystemRestore"


def create_restore_point(ctx: Context) -> None:
    """
    Crea un punto y comprueba que existe. Windows omite en silencio un segundo punto en 24 h,
    así que ese límite se levanta solo durante la operación.
    """
    freq = RegValue(HKLM, RESTORE_KEY, "SystemRestorePointCreationFrequency", REG_DWORD, 0)
    old_value, old_kind = freq.read()
    drive = os.environ.get("SystemDrive", "C:")
    if not re.fullmatch(r"[A-Za-z]:", drive):
        drive = "C:"
    script = (
        "function LastPoint { $m = Get-ComputerRestorePoint -ErrorAction SilentlyContinue "
        "| Measure-Object -Property SequenceNumber -Maximum; if ($m) { [int]$m.Maximum } else { 0 } }; "
        "$before = LastPoint; "
        f"Enable-ComputerRestore -Drive '{drive}\\'; "
        f"Checkpoint-Computer -Description '{APP_NAME}' -RestorePointType MODIFY_SETTINGS "
        "-WarningAction SilentlyContinue; "
        "$after = LastPoint; "
        "for ($i = 0; $i -lt 5 -and $after -le $before; $i++) { Start-Sleep -Seconds 1; $after = LastPoint }; "
        "if ($after -le $before) { throw 'Windows no registró el punto de restauración' }; "
        "Write-Output $after")
    try:
        freq.write(0)
        number = powershell(script, timeout=300)
    except OSError as exc:
        raise TweakError(f"No se pudo preparar Restaurar sistema: {exc}") from exc
    finally:
        try:
            freq.write(old_value, old_kind or None)
        except OSError as exc:
            file_log.warning("No se restauró la frecuencia de puntos: %s", exc)
    ctx.log("ok", f"Punto de restauración n.º {number} creado y comprobado")


# =============================================================================
#  Interfaz
# =============================================================================

C = {
    "bg": "#0F111A", "side": "#141724", "panel": "#1A1D2B", "hover": "#232739", "line": "#2A2F45",
    "text": "#E8EBF5", "muted": "#9AA3BD", "accent": "#00D2FF", "accent_hover": "#33DCFF",
    "ink": "#06222B", "green": "#2EE59D", "amber": "#FFC857", "red": "#FF6B7A", "console": "#0B0D14",
}
PAGES = [
    (CAT_FPS, "⚡", "Rendimiento y FPS", "Más CPU y GPU para el juego, menos para el resto."),
    (CAT_INPUT, "🖱", "Teclado y Ratón", "Respuesta directa, sin aceleración ni cortes."),
    (CAT_NET, "🌐", "Red y Latencia", "Menos esperas en tu equipo. La distancia al servidor no cambia."),
    ("backup", "🛡", "Backup y Restauración", "Tu red de seguridad: crea un punto o deshaz todos los cambios."),
]
LOG_STYLE = {"info": ("›", C["muted"]), "ok": ("✔", C["green"]), "warn": ("!", C["amber"]),
             "error": ("✖", C["red"]), "head": ("■", C["accent"])}


@functools.lru_cache(maxsize=None)
def font(size: int = 13, bold: bool = False) -> Any:
    return ctk.CTkFont(family="Segoe UI", size=size, weight="bold" if bold else "normal")


def make_button(parent: Any, text: str, command: Callable[[], None], style: str = "ghost", **kw: Any) -> Any:
    styles = {
        "primary": dict(fg_color=C["accent"], hover_color=C["accent_hover"], text_color=C["ink"]),
        "ghost": dict(fg_color=C["hover"], hover_color=C["line"], text_color=C["text"]),
        "danger": dict(fg_color="#3A1F2B", hover_color="#54283A", text_color=C["red"]),
    }
    options = dict(height=36, corner_radius=8, font=font(13, True), text_color_disabled="#6B7390")
    options.update(styles[style])
    options.update(kw)
    return ctk.CTkButton(parent, text=text, command=command, **options)


def build_ui_classes() -> Any:
    """Las clases heredan de customtkinter: se definen cuando ya se sabe que está instalado."""

    class Card(ctk.CTkFrame):
        """Tarjeta: icono, título, estado, descripción, nota y (a la derecha) sus controles."""

        def __init__(self, parent: Any, icon: str, title: str, desc: str, note: str = "") -> None:
            super().__init__(parent, fg_color=C["panel"], corner_radius=12, border_width=1,
                             border_color=C["line"])
            self.grid_columnconfigure(1, weight=1)
            ctk.CTkLabel(self, text=icon, font=font(22), width=44, text_color=C["accent"]).grid(
                row=0, column=0, rowspan=3, padx=(14, 6), pady=14, sticky="n")
            top = ctk.CTkFrame(self, fg_color="transparent")
            top.grid(row=0, column=1, sticky="w", pady=(14, 0))
            ctk.CTkLabel(top, text=title, font=font(15, True), text_color=C["text"]).pack(side="left")
            self.badge = ctk.CTkLabel(top, text="", font=font(11, True), corner_radius=6, height=20)
            self.texts = [ctk.CTkLabel(self, text=desc, font=font(13), text_color=C["muted"],
                                       justify="left", anchor="w")]
            if note:
                self.texts.append(ctk.CTkLabel(self, text=note, font=font(12), text_color=C["amber"],
                                               justify="left", anchor="w"))
            for row, label in enumerate(self.texts, start=1):
                label.grid(row=row, column=1, sticky="ew",
                           pady=(4 if row == 1 else 2, 14 if row == len(self.texts) else 0))
            self.controls = ctk.CTkFrame(self, fg_color="transparent")
            self.controls.grid(row=0, column=2, rowspan=3, padx=16, pady=14)
            self._wrap = 0
            self.bind("<Configure>", self._rewrap, add="+")

        def _rewrap(self, _event: Any = None) -> None:
            scale = self._get_widget_scaling()
            room = int((self.winfo_width() - self.controls.winfo_reqwidth()) / scale) - 110
            if room > 120 and abs(room - self._wrap) > 4:
                self._wrap = room
                for label in self.texts:
                    label.configure(wraplength=room)

        def set_badge(self, text: str, color: str) -> None:
            if text:
                self.badge.configure(text=f" {text} ", text_color=color, fg_color=C["hover"])
                self.badge.pack(side="left", padx=(10, 0))
            else:
                self.badge.pack_forget()

    class TweakCard(Card):
        def __init__(self, parent: Any, tweak: Tweak, on_change: Callable[[], None]) -> None:
            super().__init__(parent, tweak.icon, tweak.title, tweak.desc, tweak.note)
            self.tweak, self.current, self._on_change = tweak, UNKNOWN, on_change
            self.switch = ctk.CTkSwitch(
                self.controls, text="", width=52, switch_width=48, switch_height=24,
                progress_color=C["green"], fg_color=C["line"], button_color="#FFFFFF",
                button_hover_color="#DDE3F5", command=self._changed)
            self.switch.pack()
            self.set_badge("LEYENDO", C["muted"])

        @property
        def wanted(self) -> bool:
            return bool(self.switch.get())

        @property
        def pending(self) -> bool:
            return self.wanted != (self.current == ON)

        def choose(self, value: bool) -> None:
            (self.switch.select if value else self.switch.deselect)()
            self._changed()

        def set_state(self, state: str) -> None:
            self.current = state
            (self.switch.select if state == ON else self.switch.deselect)()
            self._paint()

        def _changed(self) -> None:
            self._paint()
            self._on_change()

        def _paint(self) -> None:
            if self.pending:
                self.set_badge("SE ACTIVARÁ" if self.wanted else "SE REVERTIRÁ", C["accent"])
            else:
                self.set_badge(*{ON: ("ACTIVO", C["green"]), OFF: ("INACTIVO", C["muted"]),
                                 PARTIAL: ("PARCIAL", C["amber"]),
                                 UNKNOWN: ("NO DISPONIBLE", C["muted"])}[self.current])
            self.configure(border_color=C["accent"] if self.pending else C["line"])

    class Dialog(ctk.CTkToplevel):
        """Diálogo modal. `answer` queda a None si se cierra sin elegir."""

        def __init__(self, parent: Any, title: str, text: str, buttons: List[Tuple[str, Any, str]]) -> None:
            super().__init__(parent, fg_color=C["panel"])
            self.answer: Any = None
            self.title(title)
            self.resizable(False, False)
            self.transient(parent)
            ctk.CTkLabel(self, text=title, font=font(18, True), text_color=C["text"], anchor="w").pack(
                fill="x", padx=26, pady=(24, 8))
            ctk.CTkLabel(self, text=text, font=font(13), text_color=C["muted"], justify="left",
                         anchor="w", wraplength=470).pack(fill="x", padx=26)
            row = ctk.CTkFrame(self, fg_color="transparent")
            row.pack(fill="x", padx=26, pady=24)
            for label, value, style in buttons:
                make_button(row, label, lambda v=value: self._close(v), style).pack(
                    fill="x", pady=(0, 8))
            self.bind("<Escape>", lambda _e: self._close(None))
            self.protocol("WM_DELETE_WINDOW", lambda: self._close(None))
            self.update_idletasks()
            x = parent.winfo_rootx() + (parent.winfo_width() - self.winfo_reqwidth()) // 2
            y = parent.winfo_rooty() + (parent.winfo_height() - self.winfo_reqheight()) // 3
            tk_geometry = f"+{max(0, x)}+{max(0, y)}"
            self.wm_geometry(tk_geometry)
            self.after(150, self._take_focus)

        def _take_focus(self) -> None:
            try:
                self.lift()
                self.focus_force()
                self.grab_set()
            except Exception:  # La ventana aún no es visible: se reintenta.
                if self.winfo_exists():
                    self.after(100, self._take_focus)

        def _close(self, value: Any) -> None:
            self.answer = value
            self.grab_release()
            self.destroy()

    class App(ctk.CTk):
        def __init__(self) -> None:
            super().__init__(fg_color=C["bg"])
            self.title(f"{APP_NAME} {APP_VERSION}")
            self._fit_to_screen()
            self.events: "queue.Queue[Tuple[Any, ...]]" = queue.Queue()
            self.backup = BackupStore(BACKUP_FILE)
            self.busy = False
            self.restore_point_done = False
            self.x3d_cpu = False
            self.cards: Dict[str, TweakCard] = {}
            self.pages: Dict[str, Any] = {}
            self.nav: Dict[str, Any] = {}
            self.action_buttons: List[Any] = []
            self._progress = self._goal = 0.0

            self.grid_columnconfigure(1, weight=1)
            self.grid_rowconfigure(0, weight=1)
            self._build_sidebar()
            self._build_main()
            self.show_page(CAT_FPS)
            self.protocol("WM_DELETE_WINDOW", self._on_close)
            # El recolector de Python puede saltar en cualquier hilo y destruir ahí objetos de Tk,
            # que solo admite el suyo. Se desactiva y se llama a mano desde este hilo.
            gc.disable()
            self.after(50, self._poll)
            self.after(30_000, self._collect_garbage)
            self.after(200, self._startup)

        def _fit_to_screen(self) -> None:
            """Cabe entera (con la barra de tareas) también en 1366x768 o con escalado."""
            scale = self._get_window_scaling()
            screen_w, screen_h = self.winfo_screenwidth(), self.winfo_screenheight()
            width = min(1140, int(screen_w / scale) - 20)
            height = min(800, int((screen_h - 90 * scale) / scale))
            self.compact = height < 720
            x = max(0, int((screen_w - width * scale) / 2))
            y = max(0, int((screen_h - 90 * scale - height * scale) / 2))
            self.geometry(f"{width}x{height}+{x}+{y}")
            self.minsize(min(900, width), min(560, height))

        # ---- Construcción ----------------------------------------------------

        def _build_sidebar(self) -> None:
            side = ctk.CTkFrame(self, fg_color=C["side"], corner_radius=0, width=236)
            side.grid(row=0, column=0, sticky="ns")
            side.pack_propagate(False)
            ctk.CTkLabel(side, text="OPTIMIZER", font=font(22, True), text_color=C["text"]).pack(
                anchor="w", padx=22, pady=(26, 0))
            ctk.CTkLabel(side, text="PRO  ·  Windows 10/11", font=font(12, True),
                         text_color=C["accent"]).pack(anchor="w", padx=22, pady=(0, 24))
            for key, icon, title, _ in PAGES:
                button = ctk.CTkButton(
                    side, text=f"{icon}   {title}", anchor="w", height=44, corner_radius=8,
                    font=font(14), fg_color="transparent", hover_color=C["hover"],
                    text_color=C["muted"], command=lambda k=key: self.show_page(k))
                button.pack(fill="x", padx=12, pady=3)
                self.nav[key] = button
            quick = make_button(side, "🛡  Crear punto de\nrestauración", self.on_restore_point,
                                "ghost", height=58, border_width=1, border_color=C["accent"])
            quick.pack(side="bottom", fill="x", padx=12, pady=16)
            self.action_buttons.append(quick)

        def _build_main(self) -> None:
            main = ctk.CTkFrame(self, fg_color="transparent")
            main.grid(row=0, column=1, sticky="nsew", padx=22, pady=(20, 18))
            main.grid_columnconfigure(0, weight=1)
            main.grid_rowconfigure(0, weight=1)
            self.main = main
            for key, _, title, subtitle in PAGES:
                self.pages[key] = self._build_page(key, title, subtitle)

            bar = ctk.CTkFrame(main, fg_color="transparent")
            bar.grid(row=1, column=0, sticky="ew", pady=(14, 10))
            bar.grid_columnconfigure(0, weight=1)
            self.status = ctk.CTkLabel(bar, text="Leyendo el estado del sistema…", font=font(13),
                                       text_color=C["muted"], anchor="w")
            self.status.grid(row=0, column=0, sticky="ew", padx=(2, 16))
            self.progress = ctk.CTkProgressBar(bar, height=8, corner_radius=4, fg_color=C["panel"],
                                               progress_color=C["accent"])
            self.progress.grid(row=1, column=0, sticky="ew", padx=(0, 16), pady=(6, 0))
            self.progress.set(0)
            self.apply_button = make_button(bar, "Aplicar Optimización Seleccionada", self.on_apply,
                                            "primary", height=46, width=310, font=font(14, True))
            self.apply_button.grid(row=0, column=1, rowspan=2)

            self.console = ctk.CTkTextbox(
                main, height=84 if self.compact else 136, fg_color=C["console"], corner_radius=10, border_width=1,
                border_color=C["line"], text_color=C["muted"], wrap="word",
                font=ctk.CTkFont(family="Consolas", size=12))
            self.console.grid(row=2, column=0, sticky="ew")
            for level, (_, color) in LOG_STYLE.items():
                self.console.tag_config(level, foreground=color)
            self.console.configure(state="disabled")

        def _build_page(self, key: str, title: str, subtitle: str) -> Any:
            page = ctk.CTkFrame(self.main, fg_color="transparent")
            page.grid_columnconfigure(0, weight=1)
            page.grid_rowconfigure(1, weight=1)
            head = ctk.CTkFrame(page, fg_color="transparent")
            head.grid(row=0, column=0, sticky="ew", pady=(0, 12))
            head.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(head, text=title, font=font(24, True), text_color=C["text"], anchor="w").grid(
                row=0, column=0, sticky="ew")
            ctk.CTkLabel(head, text=subtitle, font=font(13), text_color=C["muted"], anchor="w").grid(
                row=1, column=0, sticky="ew")
            body = ctk.CTkScrollableFrame(page, fg_color="transparent", corner_radius=0,
                                          scrollbar_button_color=C["line"],
                                          scrollbar_button_hover_color=C["muted"])
            body.grid(row=1, column=0, sticky="nsew")
            body.grid_columnconfigure(0, weight=1)
            if key == "backup":
                self._fill_backup_page(body)
                return page

            select = make_button(head, "Seleccionar todo", lambda: self.select_all(key))
            select.grid(row=0, column=1, rowspan=2, padx=(8, 8))
            revert = make_button(head, "↺  Revertir cambios", lambda: self.on_revert(key), "danger")
            revert.grid(row=0, column=2, rowspan=2)
            self.action_buttons += [select, revert]
            for tweak in TWEAKS:
                if tweak.category == key and tweak.has_switch:
                    card = TweakCard(body, tweak, self._update_apply)
                    self._place(card)
                    self.cards[tweak.id] = card
            if key == CAT_FPS:
                self._action_card(
                    body, "🧹", "Limpiar archivos temporales",
                    "Vacía %temp%, Windows\\Temp y Prefetch. Se saltan los archivos en uso y los de las "
                    "últimas 24 horas.",
                    "Lo borrado no se recupera. Libera espacio, no sube FPS.",
                    [("Limpiar", self.on_clean_temp)])
                self._action_card(
                    body, "🎨", "Limpiar caché de shaders",
                    "Borra las cachés de DirectX, NVIDIA, AMD e Intel. Útil si hay tirones o fallos "
                    "gráficos tras actualizar los drivers.",
                    "No la limpies por rutina: el juego tendrá tirones hasta que la reconstruya.",
                    [("Limpiar", self.on_clean_shaders)])
            elif key == CAT_NET:
                self.dns_card = self._action_card(
                    body, DNS_TWEAK.icon, "DNS de baja latencia",
                    "Actual: leyendo…",
                    "Acelera la búsqueda de servidores y webs, no el ping dentro de la partida. "
                    "En redes de empresa, deja DHCP.",
                    [("Cloudflare 1.1.1.1", lambda: self.on_dns("cloudflare")),
                     ("Google 8.8.8.8", lambda: self.on_dns("google")),
                     ("Automático (DHCP)", lambda: self.on_dns("dhcp"))])
                self._action_card(
                    body, "🧽", "Limpieza de red",
                    "Vacía la caché DNS (ipconfig /flushdns) y la caché ARP. Windows las vuelve a "
                    "llenar solo.", "", [("Limpiar red", self.on_clean_network)])
            return page

        def _fill_backup_page(self, body: Any) -> None:
            self._action_card(
                body, "🛡", "Crear punto de restauración",
                "Guarda el estado de Windows para poder volver atrás aunque el equipo no arranque bien. "
                "Si la protección del sistema está desactivada, se activa. Puede tardar un minuto.", "",
                [("Crear punto", self.on_restore_point)], "primary")
            self._action_card(
                body, "↺", "Revertir todas las optimizaciones",
                "Devuelve cada ajuste a como estaba antes de usar esta app, o a los valores por "
                "defecto de Windows. Tú eliges.", "",
                [("Revertir todo", lambda: self.on_revert(None))], "danger")
            self._action_card(
                body, "🕘", "Restaurar sistema de Windows",
                "Abre el asistente de Windows para volver a un punto de restauración anterior.", "",
                [("Abrir asistente", self.on_open_rstrui)])
            self._action_card(
                body, "📁", "Copia de valores y registro",
                f"Los valores originales y el registro de actividad están en {DATA_DIR}", "",
                [("Abrir carpeta", self.on_open_folder)])

        def _action_card(self, body: Any, icon: str, title: str, desc: str, note: str,
                         buttons: List[Tuple[str, Callable[[], None]]], style: str = "ghost") -> Any:
            card = Card(body, icon, title, desc, note)
            for text, command in buttons:
                button = make_button(card.controls, text, command, style, width=168)
                button.pack(pady=3)
                self.action_buttons.append(button)
            self._place(card)
            return card

        @staticmethod
        def _place(card: Any) -> None:
            card.grid(row=len(card.master.grid_slaves()), column=0, sticky="ew", pady=(0, 10), padx=(0, 8))

        # ---- Navegación y estado visual --------------------------------------

        def show_page(self, key: str) -> None:
            for name, page in self.pages.items():
                if name == key:
                    page.grid(row=0, column=0, sticky="nsew")
                else:
                    page.grid_remove()
            for name, button in self.nav.items():
                chosen = name == key
                button.configure(fg_color=C["hover"] if chosen else "transparent",
                                 text_color=C["accent"] if chosen else C["muted"],
                                 font=font(14, chosen))

        def _update_apply(self) -> None:
            count = sum(card.pending for card in self.cards.values())
            self.apply_button.configure(
                text="Aplicar Optimización Seleccionada" + (f"  ({count})" if count else ""),
                state="normal" if count and not self.busy else "disabled",
                fg_color=C["accent"] if count and not self.busy else C["hover"])

        def _set_busy(self, busy: bool) -> None:
            self.busy = busy
            for button in self.action_buttons:
                button.configure(state="disabled" if busy else "normal")
            for card in self.cards.values():
                usable = not busy and card.current != UNKNOWN
                card.switch.configure(state="normal" if usable else "disabled")
            self._update_apply()

        def write_log(self, level: str, text: str) -> None:
            mark, _ = LOG_STYLE[level]
            self.console.configure(state="normal")
            self.console.insert("end", f"{time.strftime('%H:%M:%S')}  {mark}  {text}\n", level)
            if int(self.console.index("end-1c").split(".")[0]) > 800:
                self.console.delete("1.0", "200.0")
            self.console.see("end")
            self.console.configure(state="disabled")
            file_log.log({"warn": logging.WARNING, "error": logging.ERROR}.get(level, logging.INFO), text)

        def report_callback_exception(self, exc: Any, val: Any, tb: Any) -> None:
            """Un fallo en un botón se registra; la ventana sigue abierta."""
            file_log.error("".join(traceback.format_exception(exc, val, tb)))
            try:
                self.write_log("error", f"Error interno: {val}. Detalles en {LOG_FILE}")
            except Exception:
                pass

        # ---- Comunicación con los hilos de trabajo ---------------------------
        # Los hilos nunca tocan Tk: envían eventos a una cola que se vacía aquí.

        def _poll(self) -> None:
            try:
                for _ in range(200):
                    event, *data = self.events.get_nowait()
                    getattr(self, "_ev_" + event)(*data)
            except queue.Empty:
                pass
            finally:
                if self._progress != self._goal:
                    self._progress += (self._goal - self._progress) * 0.18
                    if abs(self._goal - self._progress) < 0.003:
                        self._progress = self._goal
                    self.progress.set(self._progress)
                self.after(25, self._poll)

        def _collect_garbage(self) -> None:
            gc.collect()
            self.after(30_000, self._collect_garbage)

        def _ev_log(self, level: str, text: str) -> None:
            self.write_log(level, text)

        def _ev_progress(self, fraction: float, text: str) -> None:
            self._goal = fraction
            self.status.configure(text=text)

        def _ev_states(self, states: Dict[str, str], dns: str) -> None:
            for tid, state in states.items():
                self.cards[tid].set_state(state)
            self.dns_card.texts[0].configure(text="Actual: " + dns)

        def _ev_x3d(self, name: str) -> None:
            self.x3d_cpu = True
            self.write_log("warn", f"{name}: deja Xbox Game Bar activada. «Seleccionar todo» no la incluirá.")

        def _ev_restore_ok(self) -> None:
            self.restore_point_done = True

        def _ev_done(self, text: str) -> None:
            self._goal = 1.0
            self.status.configure(text=text)
            self._set_busy(False)

        def run_job(self, title: str, work: Callable[[Context], str]) -> None:
            """Ejecuta `work` en un hilo. Pase lo que pase, la interfaz se desbloquea al final."""
            if self.busy:
                return
            self._progress = self._goal = 0.0
            self.progress.set(0)
            self.status.configure(text=title)
            self._set_busy(True)

            def target() -> None:
                ctx = Context(self.backup, lambda level, text: self.events.put(("log", level, text)))
                summary = "Se produjo un error. Revisa el registro."
                try:
                    self.events.put(("log", "head", title))
                    self.events.put(("progress", 0.05, title))
                    summary = work(ctx)
                except TweakError as exc:
                    ctx.log("error", str(exc))
                except Exception as exc:
                    file_log.error(traceback.format_exc())
                    ctx.log("error", f"Error inesperado: {exc}")
                finally:
                    try:
                        self._scan(ctx)
                    except Exception as exc:
                        file_log.error(traceback.format_exc())
                        ctx.log("error", f"No se pudo leer el estado: {exc}")
                    self.events.put(("done", summary))

            threading.Thread(target=target, daemon=True).start()

        def _scan(self, ctx: Context) -> None:
            """Lee el estado real del sistema, no lo que la app cree haber hecho."""
            states = {}
            for tid in self.cards:
                try:
                    states[tid] = TWEAKS_BY_ID[tid].state(ctx)
                except (TweakError, OSError, ValueError) as exc:
                    states[tid] = UNKNOWN
                    file_log.warning("Estado de %s: %s", tid, exc)
            self.events.put(("states", states, DNS_TWEAK.describe(ctx)))

        # ---- Acciones --------------------------------------------------------

        def ask(self, title: str, text: str, buttons: List[Tuple[str, Any, str]]) -> Any:
            dialog = Dialog(self, title, text, buttons)
            self.wait_window(dialog)
            return dialog.answer

        def _startup(self) -> None:
            if self.backup.warning:
                self.write_log("warn", self.backup.warning)
            mismatch = session_user_mismatch()
            if mismatch:
                self.write_log("warn", f"Has iniciado sesión como {mismatch[0]}, pero la app se ejecuta como "
                                       f"{mismatch[1]}: los ajustes de teclado, ratón y efectos se aplicarán "
                                       f"a {mismatch[1]}.")

            def work(ctx: Context) -> str:
                name = reg_read(HKLM, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0",
                                "ProcessorNameString")[0]
                if isinstance(name, str) and X3D_DUAL_CCD.search(name):
                    self.events.put(("x3d", name.strip()))
                ctx.log("info", "Los interruptores muestran el estado real de tu Windows.")
                return "Listo. Elige los ajustes que quieras aplicar."

            self.run_job("Leyendo el estado del sistema", work)

        def select_all(self, category: str) -> None:
            for card in self.cards.values():
                skip = card.current == UNKNOWN or (card.tweak.id == "game_dvr" and self.x3d_cpu)
                if card.tweak.category == category and not skip:
                    card.choose(True)

        def on_apply(self) -> None:
            to_enable = [t for t in TWEAKS if t.id in self.cards
                         and self.cards[t.id].pending and self.cards[t.id].wanted]
            to_revert = [t for t in reversed(TWEAKS) if t.id in self.cards
                         and self.cards[t.id].pending and not self.cards[t.id].wanted]
            if not to_enable and not to_revert:
                return
            make_point = False
            if not self.restore_point_done:
                lines = ["Se va a aplicar:"] * bool(to_enable) + [f"  •  {t.title}" for t in to_enable]
                lines += ["Se va a revertir:"] * bool(to_revert) + [f"  •  {t.title}" for t in to_revert]
                if len(lines) > 7:
                    lines = lines[:6] + [f"  …y {len(to_enable) + len(to_revert) - 5} más"]
                answer = self.ask(
                    "¿Crear antes un punto de restauración?",
                    "\n".join(lines) + "\n\nLa app ya guarda los valores originales. El punto de "
                    "restauración es una segunda red de seguridad y tarda alrededor de un minuto.",
                    [("Crear punto y aplicar", "point", "primary"),
                     ("Aplicar sin punto", "skip", "ghost"), ("Cancelar", None, "ghost")])
                if answer is None:
                    return
                make_point = answer == "point"

            def work(ctx: Context) -> str:
                if make_point:
                    self.events.put(("progress", 0.15, "Creando el punto de restauración…"))
                    try:
                        create_restore_point(ctx)
                        self.events.put(("restore_ok",))
                    except TweakError as exc:
                        ctx.log("error", f"Punto de restauración: {exc}")
                        ctx.log("warn", "No se ha aplicado ningún ajuste. Si quieres seguir, elige «Aplicar sin punto».")
                        return "Sin cambios: no se pudo crear el punto de restauración."
                steps = [(t, t.revert, "Revertido") for t in to_revert]
                steps += [(t, t.apply, "Aplicado") for t in to_enable]
                return self._run_steps(ctx, steps, 0.3 if make_point else 0.05)

            self.run_job("Aplicando la optimización", work)

        def _run_steps(self, ctx: Context, steps: List[Tuple[Tweak, Callable[..., None], str]],
                       start: float = 0.05) -> str:
            """Cada ajuste es independiente: si uno falla, los demás continúan."""
            ok = failed = 0
            reboot = False
            for index, (tweak, action, verb) in enumerate(steps):
                self.events.put(("progress", start + (0.95 - start) * index / len(steps), tweak.title + "…"))
                try:
                    action(ctx)
                    ok += 1
                    reboot = reboot or tweak.reboot
                    ctx.log("ok", f"{verb}: {tweak.title}")
                except NotSupported as exc:
                    failed += 1
                    ctx.log("warn", f"No compatible: {tweak.title}. {exc}")
                except (TweakError, OSError) as exc:
                    failed += 1
                    ctx.log("error", f"{tweak.title}: {exc}")
                except Exception as exc:
                    failed += 1
                    file_log.error(traceback.format_exc())
                    ctx.log("error", f"{tweak.title}: error inesperado ({exc})")
            summary = ("1 ajuste correcto" if ok == 1 else f"{ok} ajustes correctos") + (f", {failed} con problemas" if failed else "")
            if reboot:
                ctx.log("warn", "Reinicia el equipo para que todos los cambios tengan efecto.")
                summary += ". Reinicia el equipo para completar."
            return summary

        def on_revert(self, category: Optional[str]) -> None:
            name = next((t for k, _, t, _ in PAGES if k == category), "todas las categorías")
            answer = self.ask(
                f"Revertir: {name}",
                "Mis valores anteriores: cada ajuste vuelve a como estaba antes de usar esta app. Lo que "
                "no se cambió desde aquí no se toca.\n\nValores por defecto de Windows: ignora lo que "
                "tenías y pone los valores de fábrica. El DNS pasa a automático.",
                [("Restaurar mis valores anteriores", "saved", "primary"),
                 ("Valores por defecto de Windows", "defaults", "ghost"), ("Cancelar", None, "ghost")])
            if answer is None:
                return
            targets = [t for t in reversed(TWEAKS) if category in (None, t.category)]

            def work(ctx: Context) -> str:
                chosen = targets if answer == "defaults" else [t for t in targets if ctx.backup.get(t.id)]
                if not chosen:
                    ctx.log("info", "No hay cambios hechos con esta app que revertir aquí.")
                    return "Nada que revertir."
                steps = [(t, lambda c, t=t: t.revert(c, answer == "defaults"), "Revertido") for t in chosen]
                return self._run_steps(ctx, steps)

            self.run_job(f"Revirtiendo {name}", work)

        def on_restore_point(self) -> None:
            def work(ctx: Context) -> str:
                self.events.put(("progress", 0.6, "Creando el punto de restauración…"))
                create_restore_point(ctx)
                self.events.put(("restore_ok",))
                return "Punto de restauración creado."
            self.run_job("Creando un punto de restauración", work)

        def _simple_job(self, title: str, action: Callable[[Context], None], summary: str) -> None:
            def work(ctx: Context) -> str:
                self.events.put(("progress", 0.5, title + "…"))
                action(ctx)
                return summary
            self.run_job(title, work)

        def on_clean_temp(self) -> None:
            if self.ask("Limpiar archivos temporales",
                        "Se borrarán los temporales con más de 24 horas y el contenido de Prefetch. "
                        "No se pueden recuperar.",
                        [("Limpiar", True, "primary"), ("Cancelar", None, "ghost")]):
                self._simple_job("Limpiando archivos temporales", clean_temp_files, "Limpieza terminada.")

        def on_clean_shaders(self) -> None:
            if self.ask("Limpiar caché de shaders",
                        "Cierra antes los juegos. La primera partida puede dar tirones mientras se "
                        "reconstruye la caché.",
                        [("Limpiar", True, "primary"), ("Cancelar", None, "ghost")]):
                self._simple_job("Limpiando la caché de shaders", clean_shader_cache, "Limpieza terminada.")

        def on_clean_network(self) -> None:
            self._simple_job("Limpiando la red", clean_network, "Red limpia.")

        def on_dns(self, key: str) -> None:
            if key == "dhcp":
                self._simple_job("Volviendo al DNS automático", DNS_TWEAK.set_dhcp, "DNS automático activado.")
            else:
                name = DNS_PROVIDERS[key][0]
                self._simple_job(f"Configurando el DNS de {name}",
                                 lambda ctx: DNS_TWEAK.set_provider(ctx, key), f"DNS de {name} activado.")

        def on_open_rstrui(self) -> None:
            try:
                os.startfile(str(system_dir() / "rstrui.exe"))  # type: ignore[attr-defined]
            except OSError as exc:
                self.write_log("error", f"No se pudo abrir Restaurar sistema: {exc}")

        def on_open_folder(self) -> None:
            try:
                DATA_DIR.mkdir(parents=True, exist_ok=True)
                os.startfile(str(DATA_DIR))  # type: ignore[attr-defined]
            except OSError as exc:
                self.write_log("error", f"No se pudo abrir la carpeta: {exc}")

        def _on_close(self) -> None:
            if self.busy:
                self.write_log("warn", "Hay una tarea en marcha. Espera a que termine para cerrar.")
                return
            self.destroy()

    return App


# =============================================================================
#  Arranque
# =============================================================================

def main() -> int:
    if not IS_WINDOWS:
        message_box(f"{APP_NAME} solo funciona en Windows 10 y 11.")
        return 1
    if sys.getwindowsversion().major < 10:
        message_box(f"{APP_NAME} necesita Windows 10 u 11.")
        return 1
    if ctk is None:
        message_box("Falta la librería customtkinter. Instálala con:\n\n" + INSTALL_HINT)
        return 1
    if not is_admin():
        if "--elevated" in sys.argv:
            message_box("No se han obtenido permisos de administrador.")
            return 1
        if relaunch_as_admin():
            return 0
        message_box(f"{APP_NAME} necesita permisos de administrador para cambiar la configuración.\n\n"
                    "Vuelve a abrirlo y acepta el aviso de Windows.", 0x30)
        return 1
    if already_running():
        message_box(f"{APP_NAME} ya está abierto.", 0x40)
        return 0
    setup_file_log()
    try:
        ctk.set_appearance_mode("dark")
        build_ui_classes()().mainloop()
        return 0
    except Exception as exc:
        file_log.error(traceback.format_exc())
        message_box(f"{APP_NAME} no se pudo iniciar:\n{exc}\n\nDetalles en {LOG_FILE}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
