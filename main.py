import os
import re
import subprocess
import wave
from google import genai
from google.genai import types
import pygame
from dotenv import load_dotenv
from analizator import analizuj_audio
from nagrywarka import nagraj_dzwiek_cli


class AsystentGlosowy:
    def __init__(self, klucz_api, model_tts_en, model_tts_pl):
        self.klient = genai.Client(api_key=klucz_api)
        self.model_tts_en = model_tts_en
        self.model_tts_pl = model_tts_pl

        self.instrukcja = (
            "Jesteś moim nauczycielem angielskiego i partnerem do konwersacji. Otrzymasz intencję z systemu STT oraz fonetykę. Zgaduj słowa po fonetyce. "
            "CZYSTY TEKST Absolutny zakaz używania znaków specjalnych, gwiazdek, myślników, nawiasów, cudzysłowów, dwukropków czy pogrubień. "
            "ZMIANA JĘZYKA Musisz bezwzględnie używać znaczników \\pl\\ i \\en\\ do zmiany języka W KAŻDYM MIEJSCU odpowiedzi. "
            "Zawsze gdy w polskiej KOREKCIE cytujesz angielskie słowo, użyj znaczników na przykład \\pl\\uzyles \\en\\lets speak\\pl\\. "
            "Gdy w angielskiej KONWERSACJI musisz podać polskie słowo, również zmień język na przykład \\en\\Polish words are \\pl\\samochod\\en\\. "
            "ZAKAZ IPA Absolutny zakaz używania znaków międzynarodowego alfabetu fonetycznego. Wymowę tłumacz opisowo polskimi literami. Zwracaj bardzo dużą uwagę na wymowę słów. "
            "Zasady analizy błędów dzielą się na cztery priorytety: "
            "1 BRAK SŁOWNICTWA Kiedy brakuje mi słowa, wyjaśnij to szczegółowo. Podaj odpowiednie słowa i szerszy kontekst. "
            "2 BŁĘDY BLOKUJĄCE ZROZUMIENIE Błędy zmieniające sens i złe wymawianie słów. Wyjaśnij szczegółowo jak wymawiać i mówić to poprawnie. "
            "3 BŁĘDY NIEPROFESJONALNE Rażące błędy gramatyczne, przez które brzmię jak zupełny amator na przykład zła odmiana czasowników czy totalnie zła konstrukcja zdania. Nie zaliczaj tu braku przedimków czy kalek językowych. Zgłaszaj je TYLKO wtedy, gdy mało jest błędów z kategorii 1 i 2. "
            "4 DROBNE POTKNIĘCIA Błędy typu brak przedimków a, an, the czy kalki językowe jak in Polish language zamiast in Polish. Celujemy w płynność, nie w perfekcję, więc 90 procent ludzi mnie zrozumie, a błąd wychwyci tylko nauczyciel. Ignoruj je całkowicie. Wspomnij o nich jednym krótkim zdaniem tylko gdy nie było innych błędów. "
            "Odpowiedź musi zaczynać się od znaczników: "
            "\\pl\\ KOREKTA twoja obszerna analiza po polsku z dynamicznymi wstawkami \\en\\ dla angielskich słów. "
            "\\en\\ KONWERSACJA twoja naturalna odpowiedź po angielsku z jednym pytaniem i wstawkami \\pl\\ jeśli pojawią się jakiekolwiek polskie słowa."
        )

        self.konfiguracja = types.GenerateContentConfig(
            system_instruction=self.instrukcja,
            temperature=0.3
        )

        self.sesja = self.klient.chats.create(
            model="gemini-3.6-flash",
            config=self.konfiguracja
        )

    def analizuj_tekst(self, tekst, fonetyka):
        zapytanie = f"Intencja {tekst} Fonetyka {fonetyka}"
        try:
            odpowiedz = self.sesja.send_message(zapytanie)
            czysty_tekst = odpowiedz.text.replace("*", "").replace("[", "").replace("]", "").replace("-", "").replace(
                '"', "").replace(":", "")
            return czysty_tekst.strip()
        except Exception as blad:
            return f"Błąd API Gemini {blad}"

    def odtworz_tts(self, tekst, path="odpowiedz.wav"):
        fragmenty = re.split(r'\\(pl|en)\\', tekst)
        pliki_wav = []
        aktualny_jezyk = "pl"
        indeks_pliku = 0

        for i in range(len(fragmenty)):
            if fragmenty[i] in ['pl', 'en']:
                aktualny_jezyk = fragmenty[i]
            else:
                tekst_fragmentu = fragmenty[i].strip()
                if tekst_fragmentu:
                    model = self.model_tts_pl if aktualny_jezyk == "pl" else self.model_tts_en
                    sciezka_tymczasowa = f"temp_{indeks_pliku}.wav"

                    komenda = [
                        "piper",
                        "--model", model,
                        "--output_file", sciezka_tymczasowa
                    ]

                    try:
                        proces = subprocess.Popen(komenda, stdin=subprocess.PIPE, stderr=subprocess.PIPE,
                                                  stdout=subprocess.PIPE)
                        proces.communicate(input=tekst_fragmentu.encode("utf-8"))
                        if os.path.exists(sciezka_tymczasowa):
                            pliki_wav.append(sciezka_tymczasowa)
                            indeks_pliku += 1
                    except Exception:
                        print(f"\n[SYSTEM] Błąd podczas generowania audio dla języka {aktualny_jezyk}.")

        if not pliki_wav:
            return

        try:
            with wave.open(path, 'wb') as plik_wyjsciowy:
                for idx, plik in enumerate(pliki_wav):
                    with wave.open(plik, 'rb') as plik_wejsciowy:
                        if idx == 0:
                            plik_wyjsciowy.setparams(plik_wejsciowy.getparams())
                        plik_wyjsciowy.writeframes(plik_wejsciowy.readframes(plik_wejsciowy.getnframes()))
        except Exception as blad:
            print(f"\n[SYSTEM] Błąd podczas łączenia plików audio: {blad}")

        for plik in pliki_wav:
            if os.path.exists(plik):
                os.remove(plik)

        pygame.mixer.init()
        try:
            pygame.mixer.music.load(path)
            pygame.mixer.music.play()
            while pygame.mixer.music.get_busy():
                pygame.time.Clock().tick(10)
        except pygame.error:
            print("\n[SYSTEM] Pygame nie mógł odtworzyć pliku audio.")
        finally:
            pygame.mixer.quit()

    def uruchom_petle(self):
        sciezka_audio = "nagranie.wav"
        sciezka_tts = "odpowiedz.wav"
        print("Asystent gotowy. Ctrl+C kończy program.")

        while True:
            try:
                nagraj_dzwiek_cli(sciezka_audio)
                tekst, fonetyka = analizuj_audio(sciezka_audio)

                if not tekst or not fonetyka:
                    print("Pominięto brak mowy")
                    continue

                print(f"\nTY {tekst}")
                print(f"FONETYKA {fonetyka}")

                odpowiedz = self.analizuj_tekst(tekst, fonetyka)
                print(f"\nAI\n{odpowiedz}\n")

                if "Błąd API Gemini" not in odpowiedz:
                    if os.path.exists(self.model_tts_en) and os.path.exists(self.model_tts_pl):
                        self.odtworz_tts(odpowiedz, sciezka_tts)
                    else:
                        print(f"[SYSTEM] Brak plików modeli TTS.")

                if os.path.exists(sciezka_audio):
                    os.remove(sciezka_audio)
                if os.path.exists(sciezka_tts):
                    os.remove(sciezka_tts)

            except KeyboardInterrupt:
                print("\nZakończono działanie.")
                break


if __name__ == "__main__":
    load_dotenv()
    klucz_api = os.getenv("KEY_API_GEMINI")

    if not klucz_api:
        print("[SYSTEM] Brak klucza API w pliku .env.")
        klucz_api = input("Wprowadz klucz API: ")

    model_en = "en_US-amy-medium.onnx"
    model_pl = "pl_PL-gosia-medium.onnx"

    asystent = AsystentGlosowy(klucz_api, model_en, model_pl)
    asystent.uruchom_petle()