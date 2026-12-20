"""Collect PCM and wake-word scores from the Caca Colombe USB firmware."""

import argparse
from collections import deque
import csv
from dataclasses import dataclass
from datetime import datetime
import json
from pathlib import Path
import struct
import sys
import time
import wave
import zlib

import serial


MAGIC = b"DOVECOL1"
HEADER = struct.Struct("<8sIhHBBBBI")
CRC = struct.Struct("<I")
RATE = 16000
SAMPLES = 160
BLOCKS_PER_SECOND = RATE // SAMPLES
PCM_BYTES = SAMPLES * 2
FRAME_BYTES = HEADER.size + PCM_BYTES + CRC.size
MASK = 0xFFFFFFFF
PRE_TRIGGER = 200
POST_TRIGGER = 60
GUIDE_COUNTDOWN = 300
GUIDE_PRE = 30
GUIDE_SPEAK = 220
GUIDE_CYCLE = 600
DEFAULT_FOLDER = Path(__file__).resolve().parents[1] / "captures"


@dataclass(frozen=True)
class Frame:
    sequence: int
    score: int
    score_sum: int
    activity: int
    flags: int
    cutoff: int
    model_tag: int
    pcm: bytes

    @property
    def detected(self):
        return bool(self.flags & 1)

    @property
    def noisy_background(self):
        return bool(self.flags & 4)


class Decoder:
    def __init__(self):
        self.buffer = bytearray()
        self.corrupt = 0

    def feed(self, data):
        self.buffer.extend(data)
        offset = 0
        while True:
            start = self.buffer.find(MAGIC, offset)
            if start == -1:
                del self.buffer[:max(offset, len(self.buffer) - len(MAGIC) + 1)]
                return
            end = start + FRAME_BYTES
            if end > len(self.buffer):
                del self.buffer[:start]
                return
            payload = self.buffer[start:end - CRC.size]
            check, = CRC.unpack_from(self.buffer, end - CRC.size)
            if zlib.crc32(payload) != check:
                self.corrupt += 1
                offset = start + 1
                continue
            _, seq, score, total, activity, flags, cutoff, _, model_tag = HEADER.unpack_from(payload)
            yield Frame(seq, score, total, activity, flags, cutoff, model_tag, bytes(payload[HEADER.size:]))
            offset = end


class UsbCapture:
    def __init__(self, port):
        self.decoder = Decoder()
        self.serial = serial.Serial(baudrate=115200, timeout=0, write_timeout=0.25)
        self.serial.port = port
        self.serial.dtr = False
        self.serial.rts = False
        self.serial.open()
        self.started = time.monotonic()
        self.last_frame = None
        self.next_keepalive = self.started

    def poll(self):
        now = time.monotonic()
        if now >= self.next_keepalive:
            command = b"DOVE START\n" if self.last_frame is None else b"DOVE KEEP\n"
            self.serial.write(command)
            self.next_keepalive = now + 1
        frames = list(self.decoder.feed(self.serial.read(min(self.serial.in_waiting, 32768))))
        if frames:
            self.last_frame = now
        elif self.last_frame is None and now - self.started > 7:
            raise RuntimeError("Aucune trame audio reçue. Vérifie le port et le firmware de collecte.")
        elif self.last_frame is not None and now - self.last_frame > 4:
            raise RuntimeError("Le flux MIC+ s’est interrompu.")
        return frames

    def close(self):
        try:
            self.serial.write(b"DOVE STOP\n")
        except serial.SerialException:
            pass
        finally:
            self.serial.close()


def open_wav(path):
    output = wave.open(str(path), "wb")
    output.setparams((1, 2, RATE, 0, "NONE", "not compressed"))
    return output


class Session:
    def __init__(self, output, mode, first, seconds, trials, note):
        self.mode = mode
        self.seconds = seconds
        self.trials = trials
        self.note = note.strip()
        self.origin = first.sequence
        self.last = None
        self.cutoff = first.cutoff
        self.model = first.model_tag
        self.started = datetime.now().astimezone()
        self.clock_start = time.monotonic()
        self.folder = output / f"{self.started:%Y%m%d-%H%M%S-%f}-{mode}"
        self.folder.mkdir(parents=True)
        self.audio = open_wav(self.folder / "audio.wav")
        self.scores_file = (self.folder / "scores.csv").open("w", newline="", encoding="utf-8")
        self.scores = csv.writer(self.scores_file)
        self.scores.writerow(("sample", "sequence", "t_ms", "score", "mean_score", "active_frames",
                              "listening", "detected", "noisy_background", "missing_before"))
        self.history = deque(maxlen=PRE_TRIGGER if mode == "ambient" else GUIDE_PRE + GUIDE_SPEAK)
        self.pending = None
        self.clips = []
        self.frames = 0
        self.missing = 0
        self.hits = 0
        self.trial = 0
        self.position = 0

    def save_clip(self, name, frames, **metadata):
        if not frames:
            return
        filename = f"{name}.wav"
        with open_wav(self.folder / filename) as audio:
            audio.writeframes(b"".join(frame.pcm for frame in frames))
        self.clips.append({"file": filename, "frames": len(frames),
                           "start_sequence": frames[0].sequence, **metadata})

    def save_trigger(self):
        if self.pending is None:
            return
        trigger, before, frames = self.pending
        after = len(frames) - before - 1
        self.save_clip(f"declenchement-{len(self.clips) + 1:04}", frames,
                       label="negative_candidate", trigger_sequence=trigger.sequence,
                       score=trigger.score, mean_score=trigger.score_sum / 5,
                       active_frames=trigger.activity, before_ms=before * 10, after_ms=after * 10,
                       complete=before == PRE_TRIGGER and after == POST_TRIGGER)
        self.pending = None

    def append(self, frame):
        if (frame.cutoff, frame.model_tag) != (self.cutoff, self.model):
            raise RuntimeError("Le profil du firmware a changé en cours de séance.")
        missing = 0
        if self.last is not None:
            step = (frame.sequence - self.last) & MASK
            if step == 0 or step >= 0x80000000:
                raise RuntimeError("La carte a redémarré pendant la séance.")
            missing = step - 1
            if missing:
                self.save_trigger()
                self.history.clear()
                self.missing += missing
        self.last = frame.sequence
        self.position = (frame.sequence - self.origin) & MASK
        self.audio.writeframesraw(frame.pcm)
        self.scores.writerow((self.frames * SAMPLES, frame.sequence, self.position * 10,
                              frame.score, frame.score_sum / 5, frame.activity,
                              int(bool(frame.flags & 2)), int(frame.detected), int(frame.noisy_background), missing))
        self.frames += 1
        self.hits += int(frame.detected)

        if self.mode == "ambient":
            if self.pending is not None:
                _, before, frames = self.pending
                frames.append(frame)
                if len(frames) - before - 1 == POST_TRIGGER:
                    self.save_trigger()
            if frame.detected:
                self.save_trigger()
                self.pending = (frame, len(self.history), [*self.history, frame])
            self.history.append(frame)
            return

        self.history.append(frame)
        while self.trial < self.trials:
            cue = self.trial * GUIDE_CYCLE + GUIDE_COUNTDOWN
            if self.position < cue + GUIDE_SPEAK - 1:
                break
            clip = [item for item in self.history
                    if cue - GUIDE_PRE <= ((item.sequence - self.origin) & MASK) < cue + GUIDE_SPEAK]
            self.trial += 1
            self.save_clip(f"phrase-{self.trial:03}", clip, label="prompted_positive", trial=self.trial,
                           complete=len(clip) == GUIDE_PRE + GUIDE_SPEAK)

    def done(self):
        if self.mode == "ambient":
            return time.monotonic() - self.clock_start >= self.seconds
        return self.trial >= self.trials

    def title(self):
        if self.mode == "ambient":
            left = max(0, self.seconds - int(time.monotonic() - self.clock_start))
            return f"Bruit ambiant · {left} s restantes"
        position = self.position % GUIDE_CYCLE
        if position < GUIDE_COUNTDOWN:
            remaining = (GUIDE_COUNTDOWN - position + BLOCKS_PER_SECOND - 1) // BLOCKS_PER_SECOND
            return f"Prépare-toi · {remaining}"
        if position < GUIDE_COUNTDOWN + GUIDE_SPEAK:
            return "Dis « Caca Colombe »"
        return "Pause"

    def finish(self, status, corrupt):
        try:
            self.save_trigger()
        finally:
            self.audio.close()
            self.scores_file.close()
        manifest = {
            "mode": self.mode, "note": self.note, "started_at": self.started.isoformat(),
            "status": status, "sample_rate": RATE, "cutoff": self.cutoff,
            "model_sha256_prefix": f"{self.model:08x}", "frames": self.frames,
            "lost_frames": self.missing, "crc_errors": corrupt, "detections": self.hits,
            "audio_seconds": self.frames / BLOCKS_PER_SECOND, "clips": self.clips,
        }
        (self.folder / "session.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
                                                  encoding="utf-8")


class Run:
    def __init__(self, port, output, mode, seconds, trials, note):
        self.usb = UsbCapture(port)
        self.options = (output, mode, seconds, trials, note)
        self.session = None

    def poll(self):
        output, mode, seconds, trials, note = self.options
        for frame in self.usb.poll():
            if self.session is None:
                self.session = Session(output, mode, frame, seconds, trials, note)
            self.session.append(frame)
            if self.session.done():
                return True
        return False

    def close(self, status):
        try:
            self.usb.close()
        finally:
            if self.session is not None:
                self.session.finish(status, self.usb.decoder.corrupt)


def run_terminal(args):
    run = Run(args.port, args.output, args.mode, args.seconds, args.trials, args.note)
    status = "interrupted"
    previous = None
    try:
        print(f"Connexion à {args.port}…", flush=True)
        while True:
            done = run.poll()
            if run.session is not None:
                title = run.session.title()
                if title != previous:
                    print(title, flush=True)
                    previous = title
            if done:
                status = "complete"
                break
            time.sleep(0.02)
    except KeyboardInterrupt:
        pass
    finally:
        run.close(status)
        if run.session is not None:
            print(f"{run.session.frames / BLOCKS_PER_SECOND:.2f} s, {run.session.hits} détection(s), "
                  f"{run.session.missing} trame(s) manquante(s) · {run.session.folder}", flush=True)


def run_gui(args):
    import tkinter as tk
    from tkinter import ttk

    window = tk.Tk()
    window.title("Caca Colombe · Collecte MIC+")
    window.geometry("680x385")
    window.minsize(630, 365)
    pane = ttk.Frame(window, padding=24)
    pane.pack(fill="both", expand=True)
    ttk.Label(pane, text="Collecte MIC+", font=("Segoe UI", 23, "bold")).pack(anchor="w")
    ttk.Label(pane, text="Séance guidée pour la phrase. Bruit ambiant sans prononcer la commande.",
              wraplength=625).pack(anchor="w", pady=(3, 17))
    fields = ttk.Frame(pane)
    fields.pack(fill="x")
    port = tk.StringVar(value=args.port)
    seconds = tk.StringVar(value=str(args.seconds))
    trials = tk.StringVar(value=str(args.trials))
    note = tk.StringVar(value=args.note)
    for column, (label, value, width) in enumerate((("Port", port, 9), ("Durée ambiante (s)", seconds, 9),
                                                  ("Nombre de phrases", trials, 9), ("Note", note, 24))):
        ttk.Label(fields, text=label).grid(row=0, column=column, sticky="w", padx=(0, 14))
        ttk.Entry(fields, textvariable=value, width=width).grid(row=1, column=column, sticky="ew", padx=(0, 14), pady=(3, 0))
    fields.columnconfigure(3, weight=1)
    buttons = ttk.Frame(pane)
    buttons.pack(fill="x", pady=(19, 16))
    title = tk.StringVar(value="Prêt pour une séance")
    detail = tk.StringVar(value=str(args.output))
    ttk.Label(pane, textvariable=title, font=("Segoe UI", 18, "bold")).pack(anchor="w")
    ttk.Label(pane, textvariable=detail, wraplength=625).pack(anchor="w", pady=(7, 0))
    run = None

    def stop(status="interrupted", error=None):
        nonlocal run
        current, run = run, None
        if current is None:
            return
        try:
            current.close(status)
        except (OSError, RuntimeError) as exc:
            error = error or str(exc)
        guided.state(["!disabled"])
        ambient.state(["!disabled"])
        stop_button.state(["disabled"])
        title.set("Erreur de collecte" if error else "Séance enregistrée" if current.session else "Séance arrêtée")
        if error:
            detail.set(error)
        elif current.session is not None:
            detail.set(str(current.session.folder))
        else:
            detail.set(str(args.output))

    def tick(current):
        if run is not current:
            return
        try:
            if run.poll():
                stop("complete")
                return
            if run.session is not None:
                session = run.session
                title.set(session.title())
                if session.mode == "guided":
                    detail.set(f"Phrase {min(session.trial + 1, session.trials)}/{session.trials}")
                else:
                    detail.set(f"{session.hits} détection(s) · {session.missing} trame(s) manquante(s)")
        except (OSError, RuntimeError) as exc:
            stop(error=str(exc))
            return
        window.after(25, tick, current)

    def start(mode):
        nonlocal run
        try:
            duration = int(seconds.get()) if mode == "ambient" else args.seconds
            repeats = int(trials.get()) if mode == "guided" else args.trials
            if duration < 1 or repeats < 1:
                raise ValueError("La durée et le nombre de phrases doivent être positifs.")
            run = Run(port.get().strip(), args.output, mode, duration, repeats, note.get())
        except (OSError, ValueError) as exc:
            title.set("Connexion impossible")
            detail.set(str(exc))
            return
        guided.state(["disabled"])
        ambient.state(["disabled"])
        stop_button.state(["!disabled"])
        title.set("Connexion à la CoreZero S3…")
        detail.set(port.get())
        tick(run)

    guided = ttk.Button(buttons, text="Séance guidée", command=lambda: start("guided"))
    ambient = ttk.Button(buttons, text="Bruit ambiant", command=lambda: start("ambient"))
    stop_button = ttk.Button(buttons, text="Arrêter", command=stop)
    for button in (guided, ambient, stop_button):
        button.pack(side="left", padx=(0, 10))
    stop_button.state(["disabled"])

    def close():
        stop()
        window.destroy()

    window.protocol("WM_DELETE_WINDOW", close)
    window.mainloop()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", default="COM15")
    parser.add_argument("--output", type=Path, default=DEFAULT_FOLDER)
    parser.add_argument("--mode", choices=("ambient", "guided"), help="lancer une séance dans le terminal")
    parser.add_argument("--seconds", type=int, default=20, help="durée du mode bruit ambiant")
    parser.add_argument("--trials", type=int, default=10, help="nombre de phrases en séance guidée")
    parser.add_argument("--note", default="", help="contexte, par exemple robinet ouvert")
    args = parser.parse_args()
    if args.seconds < 1 or args.trials < 1:
        parser.error("la durée et le nombre de phrases doivent être positifs")
    try:
        if args.mode:
            run_terminal(args)
        else:
            run_gui(args)
    except (OSError, RuntimeError) as exc:
        print(exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
