import queue
import threading
import tkinter as tk
import numpy as np
import pyperclip
import sounddevice as sd
import soundfile as sf
from analizator import analizuj_audio


def nagraj_dzwiek_cli(path):
    kolejka_audio = queue.Queue()

    def odbierz_dane(indata, frames, time, status):
        kolejka_audio.put(indata.copy())

    input("\n[Wciśnij Enter, aby rozpocząć nagrywanie...]")
    print("Nagrywanie... [Wciśnij Enter, aby zakończyć]")

    with sd.InputStream(samplerate=16000, channels=1, callback=odbierz_dane):
        input()

    dane_z_kolejki = []
    while not kolejka_audio.empty():
        dane_z_kolejki.append(kolejka_audio.get())

    if dane_z_kolejki:
        audio_sklejone = np.concatenate(dane_z_kolejki, axis=0)
        sf.write(path, audio_sklejone, 16000)
    else:
        sf.write(path, np.zeros((16000, 1)), 16000)


class AplikacjaNagrywajaca:
    def __init__(self, okno_glowne):
        self.okno_glowne = okno_glowne
        self.okno_glowne.title("Analizator Wymowy")
        self.okno_glowne.geometry("520x300")
        self.kolejka_audio = queue.Queue()
        self.czy_nagrywa = False
        self.strumien = None
        self.status = tk.StringVar(value="Gotowy. Kliknij START.")

        tk.Label(okno_glowne, textvariable=self.status, font=("Segoe UI", 12), wraplength=470).pack(pady=20)
        self.przycisk = tk.Button(okno_glowne, text="START NAGRYWANIA", font=("Segoe UI", 12), width=25, height=2,
                                  command=self.przelacz_nagrywanie)
        self.przycisk.pack(pady=10)
        tk.Label(okno_glowne, text="Wynik skopiuje się do schowka:\nTEKST\nFONETYKA", justify="left").pack(pady=10)
        okno_glowne.protocol("WM_DELETE_WINDOW", self.zamknij)

    def odbierz_dane(self, indata, frames, time, status):
        if self.czy_nagrywa:
            self.kolejka_audio.put(indata.copy())

    def start_nagrywania(self):
        while not self.kolejka_audio.empty():
            self.kolejka_audio.get_nowait()

        self.czy_nagrywa = True
        self.strumien = sd.InputStream(samplerate=16000, channels=1, callback=self.odbierz_dane)
        self.strumien.start()
        self.przycisk.config(text="STOP + ANALIZUJ")
        self.status.set("Nagrywanie... kliknij ponownie, żeby zakończyć.")

    def stop_nagrywania(self):
        self.czy_nagrywa = False
        if self.strumien is not None:
            self.strumien.stop()
            self.strumien.close()
            self.strumien = None

        dane = []
        while not self.kolejka_audio.empty():
            dane.append(self.kolejka_audio.get())

        if not dane:
            self.status.set("Nie zarejestrowano audio.")
            return

        audio_sklejone = np.concatenate(dane, axis=0)
        sf.write("nagranie.wav", audio_sklejone, 16000)
        self.przycisk.config(state=tk.DISABLED, text="ANALIZA W TOKU...")
        self.status.set("Analizowanie przez Whisper + Wav2Vec2...")
        threading.Thread(target=self.analizuj_w_tle, daemon=True).start()

    def analizuj_w_tle(self):
        try:
            tekst, fonetyka = analizuj_audio("nagranie.wav")
            if not tekst:
                raise ValueError("Nie rozpoznano zrozumiałej mowy.")

            tekst_schowek = f"{tekst}\n{fonetyka}"
            pyperclip.copy(tekst_schowek)
            self.okno_glowne.after(0, lambda: self.zakoncz_sukcesem(tekst, fonetyka))
        except Exception as blad:
            self.okno_glowne.after(0, lambda: self.zakoncz_bledem(str(blad)))

    def zakoncz_sukcesem(self, tekst, fonetyka):
        self.status.set(f"Skopiowano do schowka.\n\nTEKST: {tekst}\nFONETYKA: {fonetyka}")
        self.przycisk.config(state=tk.NORMAL, text="START NAGRYWANIA")

    def zakoncz_bledem(self, blad):
        self.status.set(f"Błąd:\n{blad}")
        self.przycisk.config(state=tk.NORMAL, text="START NAGRYWANIA")

    def przelacz_nagrywanie(self):
        if self.czy_nagrywa:
            self.stop_nagrywania()
        else:
            self.start_nagrywania()

    def zamknij(self):
        self.czy_nagrywa = False
        if self.strumien is not None:
            self.strumien.stop()
            self.strumien.close()
        self.okno_glowne.destroy()


if __name__ == "__main__":
    okno = tk.Tk()
    AplikacjaNagrywajaca(okno)
    okno.mainloop()