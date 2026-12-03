# -*- coding: utf-8 -*-
"""VideoCroper - терминальная конвертация/обрезка видео через ffmpeg."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
CONFIG_FILE = SCRIPT_DIR / "presets.json"

RESIZE_MODES = {
    1: "кроп по длинной стороне + ресайз",
    2: "кроп по большей стороне + ресайз",
    3: "просто ресайз",
}


def load_config():
    if not CONFIG_FILE.exists():
        cfg = {"ffmpeg_path": "", "presets": {}}
        save_config(cfg)
        print("Создан файл конфигурации: %s" % CONFIG_FILE)
        return cfg
    try:
        cfg = json.loads(CONFIG_FILE.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        print("Файл presets.json повреждён - создан новый.")
        cfg = {}
    cfg.setdefault("ffmpeg_path", "")
    cfg.setdefault("presets", {})
    return cfg


def save_config(cfg):
    CONFIG_FILE.write_text(json.dumps(cfg, ensure_ascii=False, indent=4), encoding="utf-8")


def find_ffmpeg(cfg):
    p = (cfg.get("ffmpeg_path") or "").strip()
    if p and Path(p).is_file():
        return p
    return shutil.which("ffmpeg")


def ask(prompt):
    try:
        return input(prompt).strip()
    except EOFError:
        raise SystemExit


def ask_yes_no(prompt, default=False):
    d = "Y/n" if default else "y/N"
    while True:
        r = ask("%s [%s]: " % (prompt, d)).lower()
        if r == "":
            return default
        if r in ("y", "да", "+", "1"):
            return True
        if r in ("n", "нет", "-", "0"):
            return False
        print("Введите y или n.")


def ask_number(prompt, typ=float, default=None, lo=None, hi=None):
    tag = " [%s]" % default if default is not None else ""
    while True:
        r = ask("%s%s: " % (prompt, tag))
        if r == "" and default is not None:
            return default
        try:
            v = typ(r.replace(",", "."))
        except ValueError:
            print("Нужно число.")
            continue
        if (lo is not None and v < lo) or (hi is not None and v > hi):
            print("Допустимый диапазон: %s..%s" % (lo, hi))
            continue
        return v


def ask_time(prompt, default=None):
    tag = " [%s]" % fmt_time(default) if default is not None else ""
    while True:
        r = ask("%s%s: " % (prompt, tag))
        if r == "" and default is not None:
            return default
        try:
            return parse_time(r)
        except ValueError:
            print("Формат: секунды (12.5), MM:SS или HH:MM:SS")


def parse_time(s):
    if not s:
        raise ValueError
    if ":" in s:
        parts = [float(p.replace(",", ".")) for p in s.split(":")]
        t = 0.0
        for p in parts:
            if p < 0:
                raise ValueError
            t = t * 60 + p
        return t
    v = float(s.replace(",", "."))
    if v < 0:
        raise ValueError
    return v


def fmt_time(sec):
    sec = float(sec)
    if sec == int(sec):
        sec = int(sec)
    h, rem = divmod(float(sec), 3600)
    m, s = divmod(rem, 60)
    if h:
        return "%d:%02d:%06.3f" % (int(h), int(m), s)
    return "%d:%06.3f" % (int(m), s)


def g(x):
    return ("%g" % float(x))


def empty_preset():
    return {
        "resize": {"enabled": False, "mode": 2, "width": 0, "height": 0},
        "fps": {"enabled": False, "value": 0},
        "trim": {"enabled": False, "start": 0.0, "end": 0.0},
        "quality": {"enabled": False, "crf": 23},
    }


def normalize_preset(p):
    base = empty_preset()
    for key in base:
        if isinstance(p.get(key), dict):
            base[key].update(p[key])
    return base


def describe(p):
    parts = []
    rz = p["resize"]
    if rz["enabled"]:
        parts.append("разрешение %sx%s (%s)" % (rz["width"], rz["height"], RESIZE_MODES.get(int(rz["mode"]), "?")))
    else:
        parts.append("разрешение без изменений")
    if p["fps"]["enabled"]:
        parts.append("FPS %s" % g(p["fps"]["value"]))
    else:
        parts.append("FPS оригинальный")
    if p["trim"]["enabled"]:
        parts.append("обрезка %s-%s" % (fmt_time(p["trim"]["start"]), fmt_time(p["trim"]["end"])))
    if p["quality"]["enabled"]:
        parts.append("качество CRF %s" % p["quality"]["crf"])
    else:
        parts.append("оригинальное качество")
    return ", ".join(parts)


def preset_wizard(name=None, preset=None):
    p = normalize_preset(preset) if preset else empty_preset()
    editing = preset is not None
    while True:
        n = ask("Название пресета%s: " % (" [%s]" % name if name else ""))
        if n == "" and name:
            n = name
        if n:
            break
        print("Название не может быть пустым.")
    print("--- Разрешение ---")
    if ask_yes_no("Менять разрешение?", p["resize"]["enabled"]):
        print("Режим:")
        for k, v in RESIZE_MODES.items():
            print("  %d) %s" % (k, v))
        p["resize"]["mode"] = int(ask_number("Режим", int, p["resize"]["mode"] or 2, 1, 3))
        w = int(ask_number("Ширина", int, p["resize"]["width"] or None, 2))
        h = int(ask_number("Высота", int, p["resize"]["height"] or None, 2))
        if w % 2:
            w += 1
            print("Ширина скорректирована до чётной: %d" % w)
        if h % 2:
            h += 1
            print("Высота скорректирована до чётной: %d" % h)
        p["resize"] = {"enabled": True, "mode": p["resize"]["mode"], "width": w, "height": h}
    else:
        p["resize"]["enabled"] = False
    print("--- FPS ---")
    if ask_yes_no("Менять FPS?", p["fps"]["enabled"]):
        p["fps"] = {"enabled": True, "value": ask_number("Значение FPS", float, p["fps"]["value"] or None, 1, 1000)}
    else:
        p["fps"]["enabled"] = False
    print("--- Обрезка по времени (пустое поле = пропуск) ---")
    if ask_yes_no("Обрезка по времени?", p["trim"]["enabled"]):
        while True:
            s = ask_time("Начало", p["trim"]["start"] if p["trim"]["enabled"] else None)
            e = ask_time("Конец", p["trim"]["end"] if p["trim"]["enabled"] else None)
            if e > s:
                break
            print("Конец должен быть больше начала.")
        p["trim"] = {"enabled": True, "start": s, "end": e}
    else:
        p["trim"]["enabled"] = False
    print("--- Качество ---")
    if ask_yes_no("Задать качество (CRF)?", p["quality"]["enabled"]):
        p["quality"] = {"enabled": True, "crf": int(ask_number("CRF (0-51, меньше = лучше)", int, p["quality"]["crf"], 0, 51))}
    else:
        p["quality"]["enabled"] = False
        print("Оригинальное качество (используется CRF 18 при перекодировании).")
    return n, p


def list_presets(cfg):
    names = sorted(cfg["presets"])
    if not names:
        print("Пресетов пока нет.")
        return names
    print("Существующие пресеты:")
    for i, n in enumerate(names, 1):
        print("  %d. %s -> %s" % (i, n, describe(normalize_preset(cfg["presets"][n]))))
    return names


def choose_preset(cfg):
    names = list_presets(cfg)
    if not names:
        print("Нет ни одного пресета - создаём новый.")
        n, p = preset_wizard()
        cfg["presets"][n] = p
        save_config(cfg)
        return n, normalize_preset(p)
    while True:
        c = ask_number("Выберите пресет (0 = новый)", int, 1, 0, len(names))
        if c == 0:
            n, p = preset_wizard()
            if n in cfg["presets"]:
                if not ask_yes_no("Пресет '%s' уже есть - перезаписать?" % n, False):
                    continue
                n, p = preset_wizard(n, cfg["presets"][n])
            cfg["presets"][n] = p
            save_config(cfg)
            return n, normalize_preset(p)
        n = names[c - 1]
        return n, normalize_preset(cfg["presets"][n])


def build_vf(p):
    rz = p["resize"]
    filters = []
    if rz["enabled"]:
        w, h = int(rz["width"]), int(rz["height"])
        mode = int(rz["mode"])
        if mode in (1, 2):
            ar = w / h
            if mode == 1:
                ow = "if(gte(iw,ih),min(iw,trunc(ih*%.6f/2)*2),iw)" % ar
                oh = "if(gte(iw,ih),ih,min(ih,trunc(iw/%.6f/2)*2))" % ar
            else:
                ow = "if(gt(iw*%d,ih*%d),trunc(ih*%d/%d/2)*2,iw)" % (h, w, w, h)
                oh = "if(gt(iw*%d,ih*%d),ih,trunc(iw*%d/%d/2)*2)" % (h, w, h, w)
            filters.append("crop='%s':'%s':'(iw-ow)/2':'(ih-oh)/2'" % (ow, oh))
        filters.append("scale=%d:%d" % (w, h))
    return ",".join(filters)


def run_ffmpeg(args, label):
    print("\n>> %s" % label)
    print("$ %s" % " ".join('"%s"' % a if " " in a else a for a in args))
    try:
        rc = subprocess.call(args)
    except OSError as e:
        print("Ошибка запуска ffmpeg: %s" % e)
        return False
    return rc == 0


def convert_files(files, cfg, ffmpeg, preset, trim_override=None):
    ok = 0
    for f in files:
        out = f.with_name(f.stem + "_converted.mp4")
        args = [ffmpeg, "-hide_banner", "-stats", "-y"]
        if trim_override:
            args += ["-ss", g(trim_override[0]), "-to", g(trim_override[1])]
        elif preset["trim"]["enabled"]:
            args += ["-ss", g(preset["trim"]["start"]), "-to", g(preset["trim"]["end"])]
        args += ["-i", str(f)]
        vf = build_vf(preset)
        if vf:
            args += ["-vf", vf]
        if preset["fps"]["enabled"]:
            args += ["-r", g(preset["fps"]["value"])]
        crf = preset["quality"]["crf"] if preset["quality"]["enabled"] else 18
        args += ["-c:v", "libx264", "-preset", "medium", "-crf", str(crf),
                 "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", str(out)]
        if run_ffmpeg(args, "%s -> %s" % (f.name, out.name)):
            ok += 1
            print("Готово: %s" % out)
        else:
            print("ОШИБКА при обработке %s" % f.name)
    print("\nУспешно: %d из %d" % (ok, len(files)))


def trim_files(files, cfg, ffmpeg, start, end):
    ok = 0
    for f in files:
        out = f.with_name(f.stem + "_trimmed.mp4")
        args = [ffmpeg, "-hide_banner", "-stats", "-y",
                "-ss", g(start), "-to", g(end), "-i", str(f), "-c", "copy", str(out)]
        if run_ffmpeg(args, "Обрезка %s -> %s" % (f.name, out.name)):
            ok += 1
            print("Готово: %s" % out)
        else:
            print("ОШИБКА при обработке %s" % f.name)
    print("\nУспешно: %d из %d" % (ok, len(files)))


def extract_mp3(files, ffmpeg, trim=None):
    ok = 0
    for f in files:
        out = f.with_name(f.stem + "_audio.mp3")
        args = [ffmpeg, "-hide_banner", "-stats", "-y", "-i", str(f)]
        if trim is not None:
            start, end = trim
            args += ["-ss", g(start), "-t", g(end - start)]
        args += ["-map", "0:a:0", "-vn", "-c:a", "libmp3lame", "-q:a", "2", str(out)]
        if run_ffmpeg(args, "MP3 %s -> %s" % (f.name, out.name)):
            ok += 1
            print("Готово: %s" % out)
        else:
            print("ОШИБКА при извлечении звука из %s (проверьте наличие аудиодорожки)" % f.name)
    print("\nУспешно: %d из %d" % (ok, len(files)))


def manage_presets(cfg):
    while True:
        print("\n--- Пресеты: 1) новый  2) редактировать  3) удалить  0) назад ---")
        c = ask("Действие: ")
        if c == "0":
            return
        if c == "1":
            n, p = preset_wizard()
            cfg["presets"][n] = p
            save_config(cfg)
            print("Сохранён пресет '%s' -> %s" % (n, describe(p)))
        elif c == "2":
            names = list_presets(cfg)
            if not names:
                continue
            i = int(ask_number("Какой редактировать", int, 1, 1, len(names)))
            n = names[i - 1]
            old_name, old = n, cfg["presets"][n]
            n2, p2 = preset_wizard(old_name, old)
            if n2 != old_name:
                del cfg["presets"][old_name]
            cfg["presets"][n2] = p2
            save_config(cfg)
            print("Обновлён пресет '%s' -> %s" % (n2, describe(p2)))
        elif c == "3":
            names = list_presets(cfg)
            if not names:
                continue
            i = int(ask_number("Какой удалить", int, 1, 1, len(names)))
            n = names[i - 1]
            if ask_yes_no("Удалить пресет '%s'?" % n, False):
                del cfg["presets"][n]
                save_config(cfg)
                print("Удалён: %s" % n)
        else:
            print("Не понял - введите 1, 2, 3 или 0.")


def ask_trim_override(preset):
    if preset["trim"]["enabled"]:
        s, e = preset["trim"]["start"], preset["trim"]["end"]
        print("В пресете уже задана обрезка %s-%s" % (fmt_time(s), fmt_time(e)))
        if ask_yes_no("Оставить обрезку из пресета?", True):
            return None
    else:
        s, e = 0.0, 0.0
    while True:
        s = ask_time("Начало", s or None)
        e = ask_time("Конец", e or None)
        if e > s:
            return s, e
        print("Конец должен быть больше начала.")


def main():
    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8")
            sys.stderr.reconfigure(encoding="utf-8")
        except Exception:
            pass
    files = [Path(a) for a in sys.argv[1:] if Path(a).is_file()]
    bad = [a for a in sys.argv[1:] if not Path(a).is_file()]
    for b in bad:
        print("Файл не найден: %s" % b)
    cfg = load_config()
    ffmpeg = find_ffmpeg(cfg)
    if not ffmpeg:
        print("ffmpeg не найден в PATH.")
        p = ask("Укажите полный путь к ffmpeg.exe (пусто = выход): ")
        if p and Path(p).is_file():
            cfg["ffmpeg_path"] = str(Path(p))
            save_config(cfg)
            ffmpeg = cfg["ffmpeg_path"]
        if not ffmpeg:
            return 1
    if not files:
        print("Не передано ни одного видеофайла.")
        manual = ask("Введите путь к файлу (пусто = выход): ")
        if manual and Path(manual).is_file():
            files = [Path(manual)]
        else:
            print("Перетащите видеофайл(ы) на .bat - файл.")
            return 1
    print("\nФайлы (%d):" % len(files))
    for f in files:
        print("  - %s" % f)
    while True:
        print("\n==============================")
        print(" 1. Конвертировать")
        print(" 2. Пресеты (новый / редактировать / удалить)")
        print(" 3. Обрезать по времени")
        print(" 4. Обрезать по времени и конвертировать")
        print(" 5. Извлечь звук в MP3")
        print(" 0. Выход")
        c = ask("Выбор: ")
        if c in ("0", ""):
            return 0
        elif c == "1":
            n, p = choose_preset(cfg)
            print("Параметры '%s': %s" % (n, describe(p)))
            convert_files(files, cfg, ffmpeg, p)
        elif c == "2":
            manage_presets(cfg)
        elif c == "3":
            print("Обрезка без перекодирования (границы могут выровняться по ключевым кадрам).")
            s = ask_time("Начало")
            e = ask_time("Конец")
            while e <= s:
                print("Конец должен быть больше начала.")
                e = ask_time("Конец")
            trim_files(files, cfg, ffmpeg, s, e)
        elif c == "4":
            n, p = choose_preset(cfg)
            print("Параметры '%s': %s" % (n, describe(p)))
            ov = ask_trim_override(p)
            convert_files(files, cfg, ffmpeg, p, trim_override=ov)
        elif c == "5":
            trim = None
            if ask_yes_no("Обрезать звук по времени?", False):
                s = ask_time("Начало")
                e = ask_time("Конец")
                while e <= s:
                    print("Конец должен быть больше начала.")
                    e = ask_time("Конец")
                trim = s, e
            extract_mp3(files, ffmpeg, trim)
        else:
            print("Неизвестный пункт меню.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nПрервано.")
        sys.exit(130)
