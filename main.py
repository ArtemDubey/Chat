# AQ.Ab8RN6IpCbmbaC2ypDWzHOQo36RpC1OzGEwVWlWr1tabCTvCvg

import asyncio
import csv
import os
import threading
from datetime import datetime
from tkinter import filedialog

import customtkinter as ctk
import cv2
import edge_tts
import pygame
import speech_recognition as sr
from google import genai
from PIL import Image
from pypdf import PdfReader

API_KEY = "AQ.Ab8RN6IpCbmbaC2ypDWzHOQo36RpC1OzGEwVWlWr1tabCTvCvg"
client = genai.Client(api_key=API_KEY)
pygame.mixer.init()

doc_text = ""
img_path = ""
video_path = ""
chat_log = []
stop_speaking = False


def set_status(text, color="#ff8c24"):
    app.after(0, lambda: lbl_info.configure(text=f"● {text}", text_color=color))


def add_text(sender, text):
    clean_text = text or ""
    chat_log.append(f"{sender}: {clean_text}")

    def _update():
        box.configure(state="normal")
        box.insert("end", f"{sender}\n", "sender")
        box.insert("end", f"{clean_text}\n\n")
        box.see("end")
        box.configure(state="disabled")

    app.after(0, _update)


async def _speak(text_to_speak, voice, out_file="sound1.mp3"):
    if os.path.exists(out_file):
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
    comm = edge_tts.Communicate(text_to_speak, voice)
    await comm.save(out_file)


def stop_speak():
    global stop_speaking
    stop_speaking = True
    try:
        pygame.mixer.music.stop()
        pygame.mixer.music.unload()
    except Exception:
        pass
    set_status("Озвучку зупинено", "#ff8c24")


def speak(text_to_speak):
    global stop_speaking
    if not text_to_speak:
        return
    if text_to_speak.startswith("Gemini: "):
        text_to_speak = text_to_speak.replace("Gemini: ", "", 1)

    stop_speaking = False
    voice = combo_voice.get()
    out_file = "sound1.mp3"
    try:
        set_status("Генерую голос...", "#ffa94d")
        asyncio.run(_speak(text_to_speak, voice, out_file))
        if stop_speaking:
            set_status("Озвучку зупинено", "#ff8c24")
            return
        if not os.path.exists(out_file) or os.path.getsize(out_file) == 0:
            set_status("Не вдалося створити sound1.mp3", "#ff5252")
            return
        set_status("Озвучую...", "#4dabf7")
        pygame.mixer.music.load(out_file)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            if stop_speaking:
                pygame.mixer.music.stop()
                break
            pygame.time.Clock().tick(15)
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
        set_status("Озвучку зупинено" if stop_speaking else "Готово", "#ff8c24")
    except Exception as e:
        set_status(f"Помилка голосу: {e}", "#ff5252")


def _listen_from_device(recognizer, mic_idx):
    if mic_idx is None:
        source_ctx = sr.Microphone()
    else:
        source_ctx = sr.Microphone(device_index=mic_idx)

    with source_ctx as source:
        recognizer.adjust_for_ambient_noise(source, duration=0.5)
        recognizer.energy_threshold = max(150, recognizer.energy_threshold * 0.7)
        set_status("Говоріть...", "#51cf66")
        print("Говоріть...")
        return recognizer.listen(source, timeout=12, phrase_time_limit=12)


def voice_input():
    recognizer = sr.Recognizer()
    recognizer.dynamic_energy_threshold = True
    recognizer.pause_threshold = 0.8

    raw_mic = entry_mic.get().strip().lower()
    if raw_mic in ("", "default", "none", "auto"):
        mic_index = None
    else:
        try:
            mic_index = int(raw_mic)
        except ValueError:
            mic_index = None

    try:
        label_mic = "default" if mic_index is None else str(mic_index)
        set_status(f"Мікрофон [{label_mic}] — слухаю...", "#ffa94d")
        print("Калібрування шуму...")
        try:
            audio = _listen_from_device(recognizer, mic_index)
        except sr.WaitTimeoutError:
            if mic_index is not None:
                print(f"Тиша на індексі {mic_index}, пробую мікрофон за замовчуванням...")
                set_status("Тиша — пробую мікрофон за замовчуванням...", "#ffa94d")
                audio = _listen_from_device(recognizer, None)
            else:
                raise

        set_status("Розпізнаю...", "#4dabf7")
        print("Розпізнаю...")
        text = recognizer.recognize_google(audio, language=combo_lang.get())
        print("Ви сказали:", text)
        app.after(0, lambda: (entry_msg.delete(0, "end"), entry_msg.insert(0, text)))
        set_status("Голос розпізнано", "#51cf66")
    except sr.WaitTimeoutError:
        print("Не вдалося розпізнати мову: тиша")
        set_status("Тиша — спробуй ще раз", "#ff5252")
    except sr.UnknownValueError:
        print("Не вдалося розпізнати мову")
        set_status("Не вдалося розпізнати мову", "#ff5252")
    except sr.RequestError as e:
        print(f"Помилка сервісу: {e}")
        set_status(f"Помилка сервісу: {e}", "#ff5252")
    except Exception as e:
        print(f"Помилка мікрофона: {e}")
        set_status(f"Помилка мікрофона: {e}", "#ff5252")


def get_video_frames(v_path, max_frames=4):
    frames = []
    cap = cv2.VideoCapture(v_path)
    total = int(cap.get(cv2.CAP_PROP_FRAME_COUNT)) or 1
    step = max(1, total // max_frames)
    idx = 0
    while cap.isOpened() and len(frames) < max_frames:
        ok, frame = cap.read()
        if not ok:
            break
        if idx % step == 0:
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            frames.append(Image.fromarray(rgb))
        idx += 1
    cap.release()
    return frames


def open_doc():
    global doc_text
    path = filedialog.askopenfilename(filetypes=[("Docs", "*.txt *.pdf *.csv")])
    if not path:
        return
    if path.endswith(".txt"):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            doc_text = f.read()
    elif path.endswith(".pdf"):
        reader = PdfReader(path)
        doc_text = "\n".join(p.extract_text() or "" for p in reader.pages)
    elif path.endswith(".csv"):
        with open(path, "r", encoding="utf-8", errors="ignore") as f:
            doc_text = "\n".join(", ".join(row) for row in csv.reader(f))
    set_status(f"Документ: {os.path.basename(path)}", "#51cf66")


def open_img():
    global img_path
    path = filedialog.askopenfilename(filetypes=[("Images", "*.png *.jpg *.jpeg *.webp *.jfif")])
    if not path:
        return
    img_path = path
    set_status(f"Фото: {os.path.basename(path)}", "#51cf66")


def open_video():
    global video_path
    path = filedialog.askopenfilename(filetypes=[("Videos", "*.mp4 *.avi *.mov *.mkv")])
    if not path:
        return
    video_path = path
    set_status(f"Відео: {os.path.basename(path)}", "#51cf66")


def track_video():
    if not video_path:
        set_status("Спочатку обери відео", "#ff5252")
        return
    from ultralytics import YOLO

    set_status("Запуск трекінгу відео...", "#4dabf7")
    model = YOLO("yolo11n.pt")
    video = cv2.VideoCapture(video_path)
    win_name = "Object tracking"
    cv2.namedWindow(win_name, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win_name, 960, 540)

    while video.isOpened():
        if cv2.getWindowProperty(win_name, cv2.WND_PROP_VISIBLE) < 1:
            break

        frameSuccess, frame = video.read()
        if not frameSuccess:
            break

        result = model.track(
            frame,
            persist=True,
            conf=0.3,
            tracker="bytetrack.yaml",
            verbose=False,
        )[0]

        image = result.plot()
        if cv2.getWindowProperty(win_name, cv2.WND_PROP_VISIBLE) < 1:
            break
        cv2.imshow(win_name, image)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break

    video.release()
    cv2.destroyAllWindows()
    set_status("Трекінг зупинено", "#ff8c24")


def _send_worker(msg, name, style, lang, cur_doc, cur_img, cur_vid):
    set_status("Gemini думає...", "#4dabf7")
    prompt = f"Користувача звати {name}. Мова: {lang}. Стиль: {style}. Запит: {msg}"
    if cur_doc:
        prompt = f"Документ:\n{cur_doc[:10000]}\n\n{prompt}"

    contents = [prompt]
    if cur_img and os.path.exists(cur_img):
        contents.append(Image.open(cur_img))
    if cur_vid and os.path.exists(cur_vid):
        contents.extend(get_video_frames(cur_vid))

    try:
        response = client.models.generate_content(
            model="gemini-3.5-flash-lite",
            contents=contents,
        )
        answer = response.text or "Порожня відповідь"
        set_status("Готово", "#ff8c24")
    except Exception as e:
        answer = f"Помилка Gemini: {e}"
        set_status("Помилка запиту", "#ff5252")

    add_text("Gemini", answer)
    if chk_speak.get() == 1:
        speak(answer)


def send():
    msg = entry_msg.get().strip()
    if not msg and not doc_text and not img_path and not video_path:
        return
    if not msg:
        msg = "Проаналізуй прикріплене"

    name = entry_name.get().strip() or "Артем"
    style = combo_style.get()
    lang = combo_lang.get()

    entry_msg.delete(0, "end")
    add_text(name, msg)

    threading.Thread(
        target=_send_worker,
        args=(msg, name, style, lang, doc_text, img_path, video_path),
        daemon=True,
    ).start()


def save_chat():
    os.makedirs("chats", exist_ok=True)
    fname = f"chats/chat_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt"
    with open(fname, "w", encoding="utf-8") as f:
        f.write("\n\n".join(chat_log))
    set_status(f"Збережено: {fname}", "#51cf66")


def speak_last():
    for line in reversed(chat_log):
        if line.startswith("Gemini: "):
            threading.Thread(target=speak, args=(line,), daemon=True).start()
            return


ctk.set_appearance_mode("dark")

BG_MAIN = "#0b0b0e"
PANEL_BG = "#14141a"
CARD_BG = "#1e1e27"
CARD_HOVER = "#282834"
BORDER_CLR = "#2d2d3a"
ACCENT = "#ff6a00"
ACCENT_HOVER = "#e65c00"
TEXT_MAIN = "#f3f4f6"
TEXT_MUTED = "#9ca3af"

app = ctk.CTk()
app.title("Chat AI — Studio")
app.geometry("1040x620")
app.minsize(920, 560)
app.configure(fg_color=BG_MAIN)

app.grid_columnconfigure(0, weight=3)
app.grid_columnconfigure(1, weight=0)
app.grid_rowconfigure(0, weight=1)

# Ліва колонка: шапка + чат + панель вводу
left_panel = ctk.CTkFrame(
    app,
    fg_color=PANEL_BG,
    border_color=BORDER_CLR,
    border_width=1,
    corner_radius=14,
)
left_panel.grid(row=0, column=0, padx=(14, 8), pady=14, sticky="nsew")
left_panel.grid_columnconfigure(0, weight=1)
left_panel.grid_rowconfigure(1, weight=1)

header = ctk.CTkFrame(left_panel, fg_color="transparent")
header.grid(row=0, column=0, padx=14, pady=(12, 6), sticky="ew")
ctk.CTkLabel(
    header,
    text="CHAT AI",
    font=("Segoe UI", 18, "bold"),
    text_color=ACCENT,
).pack(side="left")
ctk.CTkLabel(
    header,
    text="  •  Voice / Vision / Docs / YOLO",
    font=("Segoe UI", 12),
    text_color=TEXT_MUTED,
).pack(side="left", pady=(3, 0))

box = ctk.CTkTextbox(
    left_panel,
    fg_color=CARD_BG,
    border_color=BORDER_CLR,
    border_width=1,
    corner_radius=12,
    font=("Segoe UI", 13),
    text_color=TEXT_MAIN,
    wrap="word",
)
box.grid(row=1, column=0, padx=14, pady=6, sticky="nsew")
box.configure(state="disabled")

# Рядок повідомлення та швидких дій
input_row = ctk.CTkFrame(left_panel, fg_color="transparent")
input_row.grid(row=2, column=0, padx=14, pady=(6, 4), sticky="ew")
input_row.grid_columnconfigure(0, weight=1)

entry_msg = ctk.CTkEntry(
    input_row,
    height=38,
    placeholder_text="Напиши повідомлення або натисни Голос...",
    fg_color=CARD_BG,
    border_color=BORDER_CLR,
    text_color=TEXT_MAIN,
    corner_radius=10,
    font=("Segoe UI", 13),
)
entry_msg.grid(row=0, column=0, padx=(0, 8), sticky="ew")
entry_msg.bind("<Return>", lambda e: send())

ctk.CTkButton(
    input_row,
    text="Надіслати",
    width=105,
    height=38,
    fg_color=ACCENT,
    hover_color=ACCENT_HOVER,
    text_color="#ffffff",
    font=("Segoe UI", 13, "bold"),
    corner_radius=10,
    command=send,
).grid(row=0, column=1, padx=(0, 8))

ctk.CTkButton(
    input_row,
    text="Голос",
    width=90,
    height=38,
    fg_color=CARD_BG,
    hover_color=CARD_HOVER,
    border_color=ACCENT,
    border_width=1,
    text_color="#ff9d5c",
    font=("Segoe UI", 13, "bold"),
    corner_radius=10,
    command=lambda: threading.Thread(target=voice_input, daemon=True).start(),
).grid(row=0, column=2)

# Кнопки файлів, трекінгу, озвучки та збереження
tools_row = ctk.CTkFrame(left_panel, fg_color="transparent")
tools_row.grid(row=3, column=0, padx=14, pady=(4, 6), sticky="ew")

tool_btn_style = {
    "height": 34,
    "fg_color": CARD_BG,
    "hover_color": CARD_HOVER,
    "border_color": BORDER_CLR,
    "border_width": 1,
    "text_color": TEXT_MAIN,
    "font": ("Segoe UI", 12),
    "corner_radius": 9,
}

ctk.CTkButton(tools_row, text="Документ", width=85, command=open_doc, **tool_btn_style).pack(
    side="left", padx=(0, 5)
)
ctk.CTkButton(tools_row, text="Зображення", width=95, command=open_img, **tool_btn_style).pack(
    side="left", padx=(0, 5)
)
ctk.CTkButton(tools_row, text="Відео", width=65, command=open_video, **tool_btn_style).pack(
    side="left", padx=(0, 5)
)
ctk.CTkButton(
    tools_row,
    text="Трекінг",
    width=80,
    command=lambda: threading.Thread(target=track_video, daemon=True).start(),
    **tool_btn_style,
).pack(side="left", padx=(0, 5))
ctk.CTkButton(tools_row, text="Озвучити", width=82, command=speak_last, **tool_btn_style).pack(
    side="left", padx=(0, 5)
)
ctk.CTkButton(
    tools_row,
    text="Стоп озвучка",
    width=96,
    fg_color="#2a1612",
    hover_color="#3d1e17",
    border_color="#ff5252",
    border_width=1,
    text_color="#ff8787",
    font=("Segoe UI", 12),
    corner_radius=9,
    command=stop_speak,
).pack(side="left", padx=(0, 5))
ctk.CTkButton(tools_row, text="Зберегти", width=78, command=save_chat, **tool_btn_style).pack(
    side="left"
)

lbl_info = ctk.CTkLabel(
    left_panel,
    text="● Готово",
    text_color=ACCENT,
    font=("Segoe UI", 12, "bold"),
    anchor="w",
)
lbl_info.grid(row=4, column=0, padx=16, pady=(2, 10), sticky="ew")

# Права колонка: налаштування
cfg = ctk.CTkFrame(
    app,
    width=310,
    fg_color=PANEL_BG,
    border_color=BORDER_CLR,
    border_width=1,
    corner_radius=14,
)
cfg.grid(row=0, column=1, padx=(8, 14), pady=14, sticky="nsew")

ctk.CTkLabel(
    cfg,
    text="Налаштування",
    font=("Segoe UI", 17, "bold"),
    text_color=ACCENT,
).pack(anchor="w", padx=18, pady=(16, 12))

field_input = {
    "height": 34,
    "fg_color": CARD_BG,
    "border_color": BORDER_CLR,
    "text_color": TEXT_MAIN,
    "corner_radius": 9,
}
field_combo = {
    "height": 34,
    "fg_color": CARD_BG,
    "border_color": BORDER_CLR,
    "button_color": ACCENT,
    "button_hover_color": ACCENT_HOVER,
    "dropdown_fg_color": CARD_BG,
    "dropdown_hover_color": CARD_HOVER,
    "text_color": TEXT_MAIN,
    "corner_radius": 9,
}

ctk.CTkLabel(cfg, text="Ім'я", text_color=TEXT_MUTED, font=("Segoe UI", 12)).pack(
    anchor="w", padx=18
)
entry_name = ctk.CTkEntry(cfg, **field_input)
entry_name.insert(0, "Артем")
entry_name.pack(fill="x", padx=18, pady=(3, 10))

ctk.CTkLabel(cfg, text="Голос", text_color=TEXT_MUTED, font=("Segoe UI", 12)).pack(
    anchor="w", padx=18
)
combo_voice = ctk.CTkComboBox(
    cfg,
    values=["uk-UA-OstapNeural", "uk-UA-PolinaNeural", "en-US-GuyNeural"],
    **field_combo,
)
combo_voice.set("uk-UA-OstapNeural")
combo_voice.pack(fill="x", padx=18, pady=(3, 10))

ctk.CTkLabel(cfg, text="Мова", text_color=TEXT_MUTED, font=("Segoe UI", 12)).pack(
    anchor="w", padx=18
)
combo_lang = ctk.CTkComboBox(cfg, values=["uk-UA", "en-US"], **field_combo)
combo_lang.set("uk-UA")
combo_lang.pack(fill="x", padx=18, pady=(3, 10))

ctk.CTkLabel(cfg, text="Стиль відповідей", text_color=TEXT_MUTED, font=("Segoe UI", 12)).pack(
    anchor="w", padx=18
)
combo_style = ctk.CTkComboBox(
    cfg,
    values=["Звичайний", "Коротко", "Детально", "Дружній"],
    **field_combo,
)
combo_style.set("Звичайний")
combo_style.pack(fill="x", padx=18, pady=(3, 10))

ctk.CTkLabel(cfg, text="Мікрофон (index)", text_color=TEXT_MUTED, font=("Segoe UI", 12)).pack(
    anchor="w", padx=18
)
entry_mic = ctk.CTkEntry(cfg, **field_input)
entry_mic.insert(0, "default")
entry_mic.pack(fill="x", padx=18, pady=(3, 14))

chk_speak = ctk.CTkCheckBox(
    cfg,
    text="Автоозвучка відповідей",
    fg_color=ACCENT,
    hover_color=ACCENT_HOVER,
    border_color=BORDER_CLR,
    text_color=TEXT_MAIN,
    font=("Segoe UI", 12),
)
chk_speak.pack(anchor="w", padx=18, pady=(2, 10))

app.mainloop()