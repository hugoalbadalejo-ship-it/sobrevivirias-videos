"""Prueba en un Windows desechable (GitHub Actions). No la ejecutes en tu PC: cambia ajustes de verdad."""
import os
import subprocess
import sys
import time
import traceback

import optimizer as o

fails = 0


def check(name, ok, extra=""):
    global fails
    print(("ok    " if ok else "FALLO ") + name, "" if ok else extra, flush=True)
    fails += not ok


def snapshot(ctx):
    data = {}
    for tweak in o.TWEAKS:
        if isinstance(tweak, o.RegistryTweak):
            data.update({v.ident: repr(v.read()) if v.read()[0] is not o.MISSING else "-" for v in tweak.values(ctx)})
    data["plan"], data["planes"] = o.active_plan(), sorted(o.list_plans())
    data["dns"] = [o.DNS_TWEAK.static_servers(a.guid) for a in ctx.adapters()]
    return data


def test_tweaks():
    def ctx():
        return o.Context(o.BackupStore(o.BACKUP_FILE), lambda level, text: print(f"        [{level}] {text}", flush=True))
    print("admin:", o.is_admin(), "| usuario distinto:", o.session_user_mismatch(), "| adaptadores:", ctx().adapters())
    check("hay adaptador", bool(ctx().adapters()))
    before = snapshot(ctx())
    unsupported = set()
    for mode in (False, True):
        for tweak in (t for t in o.TWEAKS if t.has_switch):
            try:
                tweak.apply(ctx())
                check(f"aplicar {tweak.id}", tweak.state(ctx()) == o.ON, tweak.state(ctx()))
            except o.NotSupported as exc:
                unsupported.add(tweak.id)
                print("n/d   ", tweak.id, exc)
            except Exception:
                check(f"aplicar {tweak.id}", False, traceback.format_exc())
        for key in ("cloudflare", "google"):
            try:
                o.DNS_TWEAK.set_provider(ctx(), key)
                check(f"dns {key}", o.DNS_PROVIDERS[key][0] in o.DNS_TWEAK.describe(ctx()), o.DNS_TWEAK.describe(ctx()))
            except o.TweakError as exc:
                print("n/d    dns", key, exc)
        for tweak in reversed(o.TWEAKS):
            if tweak.id in unsupported:
                continue
            try:
                tweak.revert(ctx(), mode)
                print("ok     revertir", tweak.id, "(de fábrica)" if mode else "", flush=True)
            except Exception:
                check(f"revertir {tweak.id}", False, traceback.format_exc())
        if not mode:
            after = snapshot(ctx())
            check("todo queda igual que antes", before == after,
                  {k: (before[k], after[k]) for k in before if before[k] != after[k]})
            check("copia vacía", not ctx().backup.data, ctx().backup.data)
    for action in (o.clean_network, o.clean_temp_files, o.clean_shader_cache):
        try:
            action(ctx())
            check(action.__name__, True)
        except Exception:
            check(action.__name__, False, traceback.format_exc())
    try:
        o.create_restore_point(ctx())
    except o.TweakError as exc:
        print("n/d    punto de restauración (Windows Server no lo tiene):", exc)


def test_exe():
    from PIL import ImageGrab
    exe = os.path.join("dist", "OptimizerPro", "OptimizerPro.exe")
    proc = subprocess.Popen([exe])
    time.sleep(25)
    ImageGrab.grab().save("captura.png")
    check("el exe sigue abierto", proc.poll() is None, proc.poll())
    log = o.LOG_FILE.read_text(encoding="utf-8") if o.LOG_FILE.exists() else ""
    print(log)
    check("lee el estado", "Los interruptores muestran" in log)
    check("sin errores", "ERROR" not in log and "Traceback" not in log)
    proc.kill()


{"ajustes": test_tweaks, "exe": test_exe}[sys.argv[1]]()
print("FALLOS:", fails)
sys.exit(bool(fails))
