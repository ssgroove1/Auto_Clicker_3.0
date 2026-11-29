# LOGIC: Импортируем нужные нам библиотеки
import pyautogui, keyboard, queue, time, json, pystray, winsound, sys
import customtkinter as ctk
from datetime import datetime
from PIL import Image
from pystray import MenuItem as Item
from winotify import Notification, audio
from pathlib import Path

# LOGIC: Получаем папку приложения
if getattr(sys, "frozen", False):
    APP_DIR = Path(sys.executable).resolve().parent
    RESOURCE_DIR = Path(sys._MEIPASS)
else:
    APP_DIR = Path(__file__).resolve().parent
    RESOURCE_DIR = APP_DIR

# LOGIC: Папка сохранения данных
DATA_DIR = APP_DIR / "data"
DATA_DIR.mkdir(parents=True, exist_ok=True)

# LOGIC: Получение ресурса по пути
def resource_path(relative_path):
    return RESOURCE_DIR / relative_path

# LOGIC: Устанавливаем тему приложению
ctk.set_appearance_mode("dark")
ctk.set_default_color_theme("dark-blue")

# LOGIC: Создаём очередь горячих клавиш
hotkey_queue = queue.Queue()

# LOGIC: Выключаем задержку
pyautogui.PAUSE = 0

# CLASS: Сохранения настроек
class SavedSettings:
    def __init__(self):
        # LOGIC: Путь к файлу
        self.settings_file = DATA_DIR / "settings.json"

        # LOGIC: Дефолт настройки
        self.default_settings = {
            "interval": 100,
            "mouse_button": "left",
            "action": "single"
        }

    # METHOD: Загрузка настроек
    def load_settings(self):
        # LOGIC: Если есть такой файл, то...
        try:
            # LOGIC: Открываем файл
            with open(self.settings_file, "r", encoding="utf-8") as file:
                settings = json.load(file)

            # LOGIC: Если он пуст, то берем дефолт настройки
            if not isinstance(settings, dict):
                return self.default_settings.copy()

            # LOGIC: Копируем настройки дефолтные и обновляем их
            result = self.default_settings.copy()
            result.update(settings)

            # LOGIC: Проверяем данные и получаем result
            if not isinstance(result["interval"], int) or result["interval"] < 10:
                result["interval"] = 100

            if result["mouse_button"] not in ("left", "right"):
                result["mouse_button"] = "left"

            if result["action"] not in ("single", "double"):
                result["action"] = "single"

            return result

        except (FileNotFoundError, json.JSONDecodeError, OSError):
            # LOGIC: Берем дефолт настройки
            return self.default_settings.copy()

    # METHOD: Сохранение настроек
    def save_settings(self, settings):
        # LOGIC: Перезаписываем сохранение настроек в json файл
        with open(self.settings_file, "w", encoding="utf-8") as file:
            json.dump(settings, file, indent=4)

# CLASS: Сохранение сессий
class SavedSessions:
    def __init__(self):
        # LOGIC: Путь к файлу
        self.sessions_file = DATA_DIR / "sessions.json"

    # METHOD: Загрузка сессии
    def load_sessions(self):
        # LOGIC: Если есть такой файл, то...
        try:
            # LOGIC: Загружаем json файл будто бы в переменную sessions = []
            with open(self.sessions_file, "r", encoding="utf-8") as file:
                sessions = json.load(file)

            # LOGIC: Возвращаем объекты начиная с 5 по индексу
            if isinstance(sessions, list):
                return sessions[-5:]

            # LOGIC: Ничего не возвращаем
            return []

        except (FileNotFoundError, json.JSONDecodeError, OSError):
            # LOGIC: Ничего не возвращаем
            return []

    # METHOD: Сохрание сессии
    def save_session(self, session):
        # LOGIC: Получаем сессии
        sessions = self.load_sessions()

        # LOGIC: Добавляем сессию
        sessions.append(session)

        # LOGIC: Оставляем только последние 5
        sessions = sessions[-5:]

        # LOGIC: Записываем в json
        with open(self.sessions_file, "w", encoding="utf-8") as file:
            json.dump(sessions, file, indent=4, ensure_ascii=False)

# CLASS: Главный класс автокликера
class AutoClicker:
    def __init__(self, app, fonts):
        # LOGIC: Библиотека звуков
        self.winsound = winsound

        # LOGIC: Создаём класс сохранения
        self.saved_sessions = SavedSessions()

        # LOGIC: Передаём главный экземпляр app с внутренним main_frame
        self.app = app
        self.main_frame = app.main_frame

        # LOGIC: Шрифты текста
        self.fonts = fonts

        # LOGIC: Переменные окна задержки
        self.countdown_window = None
        self.countdown_after_id = None
        self.countdown_value = 5

        # LOGIC: Переменные класса
        self.info_window = None
        self.info_window_after_id = None
        self.counter_after_id = None
        self.running = False
        self.counter = 0
        self.interval = 0
        self.start_time = 0

        # LOGIC: Создаём остальные классы для работы автокликера
        self.pyautogui_wrapper = PyAutoGUIWrapper(self)
        self.mouse_options = MouseOptions(
            self,
            self.pyautogui_wrapper
        )

        # LOGIC: Создаём горячие клавиши с их командами
        keyboard.add_hotkey("f6", lambda: hotkey_queue.put("start"))
        keyboard.add_hotkey("f7", lambda: hotkey_queue.put("stop"))

    # METHOD: Получаем интервал
    def get_interval(self):
        try:
            self.interval = int(self.main_frame.entry.get())
        except ValueError:
            self.interval = 100
        return self.interval

    # METHOD: Включаем/выключаем работу всех кнопок/вводов
    def status_button(self):
        state = "disabled" if self.running else "normal"

        # LOGIC: Для entry
        self.main_frame.entry.configure(state=state)

        # LOGIC: Для right/left клавиши мыши
        self.main_frame.Button_frame.left_mouse_radio.configure(state=state)
        self.main_frame.Button_frame.right_mouse_radio.configure(state=state)

        # LOGIC: Для single/double нажатия
        self.main_frame.Action_frame.single_click_radio.configure(state=state)
        self.main_frame.Action_frame.double_click_radio.configure(state=state)

        # LOGIC: Для кнопок: запуска/отмены
        self.main_frame.Status_frame.start_button.configure(
            state=state
        )
        self.main_frame.Status_frame.end_button.configure(
            state="normal" if self.running else "disabled"
        )

    # METHOD: Обновления текста с кол-во кликами
    def refresh_counter(self):
        if self.running:
            self.app.counter_msg.set(f"Clicks: {self.counter}")
            self.counter_after_id = self.app.after(200, self.refresh_counter)
        else:
            self.app.counter_msg.set("")

    # METHOD: Начальный запуск автокликера
    def start(self, event=None):
        # LOGIC: Проверяем, есть ли окно задержки
        if self.countdown_window is not None:
            self.cancel_start_countdown()
            return

        # LOGIC: Проверяем, запущен ли
        if self.running:
            self.stop()
            return

        # LOGIC: Проигрываем звук
        self.play_sound()

        # LOGIC: Получаем интервал
        nothing = self.get_interval()

        # LOGIC: Проверка, что интервал больше 10 мс
        if self.interval < 10:
            self.main_frame.errmsg.set(
                "Minimum interval is 10 ms."
            )
            return

        # LOGIC: Создаём окно задержки
        self.start_delay_window()

    # METHOD: Главный запуск автокликера
    def start_now(self):
        # LOGIC: Если уже запущено, скипаем
        if self.running:
            return

        # LOGIC: Обновляем текст
        self.running = True
        self.app.is_running_msg.set("Running: " + str(self.running))

        # LOGIC: Выключаем/включаем кнопки
        self.status_button()

        # LOGIC: Запуск
        if self.running:
            # LOGIC: Сохраняем время начала
            self.start_time = time.perf_counter()
            self.counter = 0

            # LOGIC: Отправляем уведомление о запуске
            self.app.show_notification(
                "Auto Clicker (Starting...)",
                "The work has been started!"
            )

            # LOGIC: Запускаем проверку счетчика
            self.refresh_counter()
            self.mouse_options.start()
        return self.interval

    # METHOD: Остановка автокликера
    def stop(self, event=None):
        # LOGIC: Не включен, то скипаем
        if not self.running:
            return

        # LOGIC: Отправляем уведомление о остановки
        self.app.show_notification(
            "Auto Clicker (Stopping...)",
            "The work had been finished!"
        )

        # LOGIC: Проигрываем звук
        self.play_sound()

        # LOGIC: Обновляем текст
        self.running = False
        self.app.is_running_msg.set("Running: " + str(self.running))

        # LOGIC: Включаем кнопки
        self.status_button()

        # LOGIC: Останавливаем настройки мыши
        # LOGIC: (Точнее удаляем очередь кликов самой мыши)
        self.mouse_options.stop()

        # LOGIC: Удаляем кулдаун кол-во кликов
        self.counter_after_id = self.delete_after_id(self.counter_after_id)

        # LOGIC: Получаем сведения
        self.get_info_window()

        # LOGIC: Сетаем счетчик
        self.counter = 0
        self.app.counter_msg.set("")

    # METHOD: Удаляем кулдаун
    def delete_after_id(self, after_id):
        if after_id is not None:
            try:
                self.app.after_cancel(after_id)
            except Exception:
                pass
        return None

    # METHOD: Закрытие всплывающего окна
    def close_new_window(self, window):
        if window is not None:
            try:
                if window.winfo_exists():
                    window.destroy()
            except Exception:
                pass
        return None

    # METHOD: Получаем сведения о автокликере через создание окна
    def get_info_window(self):
        # LOGIC: Проверяем, существует ли окно
        if self.info_window is not None:
            if self.info_window.winfo_exists():
                # LOGIC: Удаляем это окно
                self.close_info_window()

        # LOGIC: Сколько прошло времени
        elapsed = time.perf_counter() - self.start_time

        if elapsed > 0:
            # LOGIC: Получаем кол-во кликов в секунду
            cps = self.counter / elapsed
            # LOGIC: Средний интервал между кликами
            average_interval = (
                (elapsed / self.counter) * 1000
                if self.counter > 0 else 0
            )

            # LOGIC: Сохраняем сессию
            session = {
                "date": datetime.now().strftime("%d.%m.%Y %H:%M:%S"),
                "clicks": self.counter,
                "duration": round(elapsed, 2),
                "cps": round(cps, 2),
                "average_interval": round(average_interval, 2),
                "interval": self.interval,
                "mouse_button": self.mouse_options.set_button(),
                "action": self.mouse_options.set_action()
            }

            self.saved_sessions.save_session(session)

            # LOGIC: Создаём всплывающее окно
            self.info_window = ctk.CTkToplevel(self.app)
            self.info_window.title("Session report")
            self.info_window.attributes("-alpha", 0.95)
            self.info_window.attributes("-topmost", True)
            self.info_window.iconbitmap(str(resource_path("assets/images/report.ico")))
            self.info_window.geometry("300x230")
            self.info_window.resizable(False, False)

            # LOGIC: Создаём заголовок
            title = ctk.CTkLabel(
                self.info_window,
                text="Session Report",
                font=self.fonts.subtitle
            )
            title.pack(pady=(15, 10))

            # LOGIC: Создаём информационную рамку
            info_frame = ctk.CTkFrame(
                self.info_window,
                fg_color="#191D25",
                corner_radius=16,
                border_width=1,
                border_color="#292F3B"
            )
    
            info_frame.pack(
                fill="both",
                expand=True,
                padx=20,
                pady=10
            )

            # LOGIC: Сообщение со статистикой
            info_text = (
                f"Total clicks: {self.counter}\n\n"
                f"Clicks per second: {cps:.2f}\n\n"
                f"Session duration: {elapsed:.2f} seconds\n\n"
                f"Average interval: {average_interval:.2f} ms"
            )

            info_label = ctk.CTkLabel(
                info_frame,
                text=info_text,
                font=self.fonts.small,
                justify="left"
            )
            info_label.pack(pady=25)

            # LOGIC: Удаляем всплывающее окно через 12.5 секунд
            self.info_window_after_id = self.info_window.after(12500, self.close_info_window)

    # METHOD: Особый метод для закрытия информационного окна
    def close_info_window(self):
        self.info_window = self.close_new_window(
            self.info_window
        )
        self.info_window_after_id = None

    # METHOD: Окно задержки при запуске автокликера
    def start_delay_window(self):
        # LOGIC: Сетаем таймер
        self.countdown_value = 5

        # LOGIC: Создаём окно с таймером
        self.countdown_window = ctk.CTkToplevel(self.app)
        self.countdown_window.title("Starting...")
        self.countdown_window.iconbitmap(str(resource_path("assets/images/starting.ico")))
        self.countdown_window.geometry("220x180")
        self.countdown_window.resizable(False, False)
        self.countdown_window.attributes("-topmost", True)

        # LOGIC: Протокол закрытия
        self.countdown_window.protocol(
            "WM_DELETE_WINDOW",
            self.cancel_start_countdown
        )

        # LOGIC: Создаём рамку
        self.countdown_frame = ctk.CTkFrame(
            self.countdown_window,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )

        self.countdown_frame.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=15
        )

        # LOGIC: Заголовок
        title = ctk.CTkLabel(
            self.countdown_frame,
            text="Starting in...",
            font=self.fonts.subtitle
        )
        title.pack(pady=(15, 5))

        # LOGIC: Цифра отсчета
        self.countdown_label = ctk.CTkLabel(
            self.countdown_frame,
            text="5",
            font=self.fonts.title,
            text_color="#3B8ED0"
        )
        self.countdown_label.pack(pady=5)

        # LOGIC: Кнопка отмены
        cancel_button = ctk.CTkButton(
            self.countdown_frame,
            text="Cancel",
            command=self.cancel_start_countdown,
            width=120
        )
        cancel_button.pack(pady=10)

        # LOGIC: Обновляем цифру отсчета (Таймер)
        self.update_start_countdown()

    # METHOD: Обновление счетчика
    def update_start_countdown(self):
        # LOGIC: Проверяем, что окно существует
        if self.countdown_window is None:
            return

        # LOGIC: Если его закрыли, то отменяем
        if not self.countdown_window.winfo_exists():
            self.cancel_start_countdown()
            return

        # LOGIC: Текущее значение
        self.countdown_label.configure(
            text=str(self.countdown_value)
        )

        # LOGIC: Обновляем таймер
        if self.countdown_value > 1:
            self.countdown_value -= 1

            # LOGIC: Перезапускаем этот метод
            self.countdown_after_id = self.app.after(
                1000,
                self.update_start_countdown
            )
        else:
            # LOGIC: Запускаем финальную часть
            self.countdown_after_id = self.app.after(
                1000,
                self.finish_start_countdown
            )

    # METHOD: Таймер заканчивается
    def finish_start_countdown(self):
        # LOGIC: Проигрываем звук, удаляем countdown_after_id и само окно
        self.cancel_start_countdown()

        # LOGIC: Запускаем сам автокликер
        self.start_now()

    # METHOD: Отмена запуска
    def cancel_start_countdown(self):
        # LOGIC: Проигрываем звук
        self.play_sound()

        # LOGIC: Удаляем countdown_after_id
        self.countdown_after_id = self.delete_after_id(self.countdown_after_id)

        # LOGIC: Удаляем само окно
        self.countdown_window = self.close_new_window(self.countdown_window)

    # METHOD: Звуковой сигнал
    def play_sound(self):
        # LOGIC: Путь ко звуку
        path = str(resource_path("assets/sounds/click.wav"))

        # LOGIC: Проигрывание звука
        self.winsound.PlaySound(
            path,
            self.winsound.SND_FILENAME | self.winsound.SND_ASYNC)

# CLASS: Главный настройщик параметров
class MouseOptions:
    def __init__(self, auto_clicker, pyautogui_wrapper):
        # LOGIC: Получаем все нужные классы
        self.auto_clicker = auto_clicker
        self.main_frame = self.auto_clicker.main_frame
        self.pyautogui_wrapper = pyautogui_wrapper

        # LOGIC: Параметры мыши
        self.key_mouse = None
        self.click = None
        self.interval = 0

    # METHOD: Выбор клавиши мыши
    def set_button(self):
        self.key_mouse = self.main_frame.Button_frame.mouse_button.get()
        return self.key_mouse

    # METHOD: Одиночный/Двойной клик
    def set_action(self):
        self.click_status = self.main_frame.Action_frame.action.get()
        return self.click_status

    # METHOD: Получаем заданный интервал
    def get_interval(self):
        return self.auto_clicker.get_interval()

    # METHOD: Соединяем все полученные данные
    def get_settings(self):
        return (
            self.set_button(),
            self.set_action(),
            self.get_interval()
        )

    # METHOD: Запускаем класс pyautogui_wrapper
    def start(self):
        button, action, interval = self.get_settings()
        self.pyautogui_wrapper.get_fresh(button, action, interval)

        self.pyautogui_wrapper.click()

    # METHOD: Останавливаем очередь кликов мыши
    def stop(self):
        self.pyautogui_wrapper.delete_after_id()

# CLASS: Главный контроллёр мышки
class PyAutoGUIWrapper:
    def __init__(self, autoclicker, button="left", interval=100):
        # LOGIC: Получаем все нужные классы
        self.autoclicker = autoclicker
        self.app = autoclicker.app

        # LOGIC: Создаём метод для клика
        self.click_method = None
        self.counter_step = 0

        # LOGIC: Получаем сами настройки
        self.button = button
        self.interval = interval
        self.after_id = None

    # METHOD: Сам клик автокликера
    def click(self):
        # LOGIC: Проверка на запуск автокликера
        if not self.autoclicker.running:
            return

        # LOGIC: Клик автокликера, обновляя счетчик, повторяясь по заданному интервалу
        self.click_method(button=self.button)
        self.autoclicker.counter += self.counter_step

        self.after_id = self.app.after(self.interval, self.click)

    # METHOD: Получаем свежие данные и выбор действия
    def get_fresh(self, button, action, interval):
        self.button = button
        self.interval = max(10, interval)
        if action == "single":
            self.click_method = pyautogui.click
            self.counter_step = 1
        else:
            self.click_method = pyautogui.doubleClick
            self.counter_step = 2

    # METHOD: Удаляем кулдаун между вызовом кликов
    def delete_after_id(self):
        if self.after_id is not None:
            try:
                self.app.after_cancel(self.after_id)
            except ValueError:
                pass
            finally:
                self.after_id = None

# CLASS: Шрифты текста
class Fonts:
    def __init__(self):
        self.title = ctk.CTkFont(
            family="Arial",
            size=29,
            weight="bold"
        )

        self.subtitle = ctk.CTkFont(
            family="Arial",
            size=21,
            weight="bold"
        )

        self.basic = ctk.CTkFont(
            family="Arial",
            size=21
        )

        self.big = ctk.CTkFont(
            family="system",
            size=25
        )

        self.medium = ctk.CTkFont(
            family="system",
            size=21
        )

        self.small = ctk.CTkFont(
            family="system",
            size=12
        )

# CLASS: Кнопки запуска/отмены
class StatusFrame(ctk.CTkFrame):
    def __init__(self, master, app, fonts, **kwargs):
        super().__init__(master, **kwargs)
        # LOGIC: Получаем экземпляр app
        self.app = app

        # LOGIC: Получаем шрифты текста
        self.fonts = fonts

        # LOGIC: Создаём кнопки и информационные Labels
        self.start_button = ctk.CTkButton(self, text="Start F6", font=self.fonts.big, width=175, height=40, text_color="green")
        self.start_button.pack(pady=15, padx=25)

        self.end_button = ctk.CTkButton(self, text="End F7", font=self.fonts.big, width=175, height=40, text_color="red")
        self.end_button.configure(state="disabled")
        self.end_button.pack(pady=5, padx=25)

        self.is_running_label = ctk.CTkLabel(self, textvariable=self.app.is_running_msg, font=self.fonts.medium)
        self.is_running_label.pack(padx=25)

        self.counter_label = ctk.CTkLabel(self, textvariable=self.app.counter_msg, font=self.fonts.medium)
        self.counter_label.pack(pady=5, padx=25)

    # METHOD: Подключаем кнопкам их ф-ционал
    def connect_autoclicker(self, autoclicker):
        self.start_button.configure(
            command=autoclicker.start
        )

        self.end_button.configure(
            command=autoclicker.stop
        )

# CLASS: Выбор действия
class ActionFrame(ctk.CTkFrame):
    def __init__(self, master, fonts, **kwargs):
        super().__init__(master, **kwargs)

        # LOGIC: Получаем шрифты текста
        self.fonts = fonts

        # LOGIC: Переменная хранящая действие
        self.action = ctk.StringVar(value="single")

        # LOGIC: Ставим в центре
        self.grid_columnconfigure(0, weight=1)

        # LOGIC: Сама опция выбора действия
        self.single_click_radio = ctk.CTkRadioButton(
            self,
            text="Single Click",
            font=self.fonts.basic,
            variable=self.action,
            value="single"
        )
        self.single_click_radio.grid(
            row=0, column=0, padx=50, pady=(15, 5)
        )

        self.double_click_radio = ctk.CTkRadioButton(
            self,
            text="Double Click",
            font=self.fonts.basic,
            variable=self.action,
            value="double"
        )
        self.double_click_radio.grid(
            row=1, column=0, padx=50, pady=(5, 15)
        )

# CLASS: Выбор используемой кнопки
class ButtonFrame(ctk.CTkFrame):
    def __init__(self, master, fonts, **kwargs):
        super().__init__(master, **kwargs)

        # LOGIC: Получаем шрифты текста
        self.fonts = fonts

        # LOGIC: Ставим в центре
        self.grid_columnconfigure(0, weight=1)

        # LOGIC: Переменная хранящая используемую клавишу мыши
        self.mouse_button = ctk.StringVar(value="left")

        # LOGIC: Сама опция выбора
        self.left_mouse_radio = ctk.CTkRadioButton(
            self,
            text="Left Button",
            font=self.fonts.basic,
            variable=self.mouse_button,
            value="left"
        )
        self.left_mouse_radio.grid(row=0, column=0, padx=65, pady=(15, 5))

        self.right_mouse_radio = ctk.CTkRadioButton(
            self,
            text="Right Button",
            font=self.fonts.basic,
            variable=self.mouse_button,
            value="right"
        )
        self.right_mouse_radio.grid(row=1, column=0, padx=65, pady=(5, 15))

# CLASS: Основная рамка приложения
class MainFrame(ctk.CTkFrame):
    def __init__(self, master, fonts, **kwargs):
        super().__init__(master, **kwargs)
        # LOGIC: Получаем сам экземпляр app
        self.master = master

        # LOGIC: Получаем шрифты текста
        self.fonts = fonts

        # LOGIC: Логика привязки проверки к Entry
        self.errmsg = ctk.StringVar(self)
        self.check = (self.register(self.is_valid_input), "%P")

        # LOGIC: Создаём Labels и Entry
        self.interval_label = ctk.CTkLabel(self, text="Interval (ms):", font=self.fonts.big)
        self.interval_label.pack(pady=25)

        self.entry = ctk.CTkEntry(self, font=self.fonts.basic, validate="key", validatecommand=self.check, width=225, justify="center")
        self.entry.pack()

        self.error_label = ctk.CTkLabel(self, textvariable=self.errmsg, font=self.fonts.small, text_color="red")
        self.error_label.pack(pady=5)

        # LOGIC: Создаём рамку с выбором используемой клавиши мыши
        self.Button_frame = ButtonFrame(
            self,
            self.fonts,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )

        self.Button_frame.pack(
            padx=20,
            pady=10
        )

        # LOGIC: Создаём рамку с выбором нужного действия
        self.Action_frame = ActionFrame(
            self,
            self.fonts,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )

        self.Action_frame.pack(
            padx=20,
            pady=10
        )

        # LOGIC: Создаём рамку с кнопками: запуска, отмены
        self.Status_frame = StatusFrame(
            self,
            self.master,
            self.fonts,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )

        self.Status_frame.pack(
            padx=20,
            pady=10
        )

    # METHOD: Проверяем, что это число (digit)
    def is_valid_input(self, value):
        if value == "":
            self.errmsg.set("")
            return True

        if not value.isdigit():
            self.errmsg.set("The interval must be a number.")
            return False

        self.errmsg.set("")
        return True

# CLASS: Небольшой заголовок
class TitleFrame(ctk.CTkFrame):
    def __init__(self, master, fonts, **kwargs):
        super().__init__(master, **kwargs)
        # LOGIC: Получаем сам экземпляр app
        self.master = master

        # LOGIC: Получаем шрифты текста
        self.fonts = fonts

        # LOGIC: Создаём заголовок в самом приложении
        self.title_label = ctk.CTkLabel(self, text="Auto Clicker.app", font=self.fonts.title)
        self.title_label.pack(pady=10)

# CLASS: Создаём класс самого приложения
class App(ctk.CTk):
    def __init__(self):
        super().__init__()
        # LOGIC: Восстановление настроек
        self.saved_settings = SavedSettings()
        self.settings = self.saved_settings.load_settings()

        # LOGIC: Создаём переменные, которые будут заполняться текстом
        self.is_running_msg = ctk.StringVar()
        self.counter_msg = ctk.StringVar()

        # LOGIC: Получаем шрифты
        self.fonts = Fonts()

        # LOGIC: Настраиваем само окно
        self.title("Auto Clicker 3.0")
        self.attributes("-alpha", 0.95)
        self.iconbitmap(str(resource_path("assets/images/app.ico")))
        self.geometry("400x725")
        self.configure(fg_color="#111318")
        self.resizable(False, False)

        # LOGIC: Создаём титулованную рамку
        self.title_frame = TitleFrame(
            self,
            self.fonts,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )

        self.title_frame.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=10
        )

        self.minimize_button = ctk.CTkButton(
            self,
            text="Minimize to Tray",
            command=self.minimize_to_tray,
            width=150
        )

        self.minimize_button.pack(pady=5)

        # LOGIC: Создаём основную рамку
        self.main_frame = MainFrame(
            self,
            self.fonts,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )

        self.main_frame.pack(
            fill="both",
            expand=True,
            padx=20,
            pady=15
        )

        # LOGIC: Восстанавливаем настройки
        self.main_frame.entry.insert(
            0,
            str(self.settings["interval"])
        )

        self.main_frame.Button_frame.mouse_button.set(
            self.settings["mouse_button"]
        )

        self.main_frame.Action_frame.action.set(
            self.settings["action"]
        )

        # LOGIC: Создаём автокликер
        self.autoclicker = AutoClicker(self, self.fonts)

        # LOGIC: Получаем класс Status_frame из self.main_frame
        # LOGIC: Уже через ф-цию подключаем кнопкам их ф-ционал
        self.main_frame.Status_frame.connect_autoclicker(
            self.autoclicker
        )

        self.after(200, self.ask_topmost)

    # METHOD: Менюшка, спрашивающая нужно ли делать автокликер поверх всех приложений
    def ask_topmost(self):
        # LOGIC: Задаём параметры окна
        self.topmost_window = ctk.CTkToplevel(self)

        self.topmost_window.title("Window settings")
        self.topmost_window.attributes("-alpha", 0.95)
        self.topmost_window.iconbitmap(str(resource_path("assets/images/window.ico")))
        self.topmost_window.geometry("280x160")
        self.topmost_window.resizable(False, False)

        self.topmost_window.attributes("-topmost", True)
        self.topmost_window.grab_set()

        # LOGIC: Создаём тексты
        label = ctk.CTkLabel(
            self.topmost_window,
            text="Keep window on top?",
            font=self.fonts.subtitle
        )
        label.pack(pady=20)

        # LOGIC: Рамка с кнопками
        button_frame = ctk.CTkFrame(
            self.topmost_window,
            fg_color="#191D25",
            corner_radius=16,
            border_width=1,
            border_color="#292F3B"
        )
        button_frame.pack(pady=10)

        yes_button = ctk.CTkButton(
            button_frame,
            text="Yes",
            width=90,
            command=lambda: self.set_topmost(True)
        )
        yes_button.pack(side="left", padx=15, pady=15)

        no_button = ctk.CTkButton(
            button_frame,
            text="No",
            width=90,
            command=lambda: self.set_topmost(False)
        )
        no_button.pack(side="left", padx=15, pady=15)

    # METHOD: Устанавливаем ли поверх других приложений
    def set_topmost(self, enabled):
        self.attributes("-topmost", enabled)
        self.topmost_window.grab_release()
        self.topmost_window.destroy()

    # METHOD: Сохранение настроек
    def save_current_settings(self):
        self.settings["interval"] = self.autoclicker.get_interval()

        self.settings["mouse_button"] = (
            self.main_frame.Button_frame.mouse_button.get()
        )

        self.settings["action"] = (
            self.main_frame.Action_frame.action.get()
        )

        self.saved_settings.save_settings(self.settings)

    # METHOD: Сворачивание приложения в трей
    def minimize_to_tray(self):
        # LOGIC: Скрывает окно
        self.withdraw()

        # LOGIC: Картинка
        image = Image.open(str(resource_path("assets/images/autoclicker.ico")))

        # LOGIC: Менюшка с быстрыми действиями
        menu = pystray.Menu(
            Item("Open", self.restore_window, default=True),
            Item("Exit", self.exit_from_tray)
        )

        # LOGIC: Устанавливаем название и картинку tray
        self.tray_icon = pystray.Icon(
            "Auto Clicker",
            image,
            "Auto Clicker",
            menu
        )

        # LOGIC: Запускаем иконку
        self.tray_icon.run_detached()

    # METHOD: Восстановление окна
    def restore_window(self, icon=None, item=None):
        # LOGIC: Останавливаем иконку
        if hasattr(self, "tray_icon"):
            self.tray_icon.stop()

        # LOGIC: Включаем окно
        self.after(0, self.deiconify)

    # METHOD: Выход из приложения через трей
    def exit_from_tray(self, icon=None, item=None):
        # LOGIC: Останавливаем иконку
        if hasattr(self, "tray_icon"):
            self.tray_icon.stop()

        # LOGIC: Закрываем приложение
        self.after(0, on_close)

    # METHOD: Уведомления windows
    def show_notification(self, title, message):
        try:
            # LOGIC: Создаём само уведомление
            toast = Notification(
                app_id="Auto Clicker",
                title=title,
                msg=message,
                icon=str(resource_path("assets/images/autoclicker.ico")),
                duration="short"
            )

            # LOGIC: Задаём ли звуковое оповещение
            toast.set_audio(audio.Silent, loop=False)
            # LOGIC: Показываем уведомление
            toast.show()

        except Exception as error:
            print("Notification error:", error)

# METHOD: Проверка, нажаты ли горячие клавиши
def check_hotkeys():
    try:
        while True:
            command = hotkey_queue.get_nowait()

            # LOGIC: Остановка автокликера
            if command == "stop":
                app.autoclicker.stop()

            # LOGIC: Запуск автокликера
            elif command == "start":
                app.autoclicker.start()

    except queue.Empty:
        pass

    # LOGIC: Проверяем очередь каждые 100 мс
    app.after(100, check_hotkeys)

# METHOD: Закрытие окна
def on_close():
    # LOGIC: Останавливаем работу автокликера
    app.autoclicker.stop()
    # LOGIC: Останавливаем работу окна задержки
    app.autoclicker.cancel_start_countdown()
    # LOGIC: Сохраняем текущие настройки
    app.save_current_settings()
    # LOGIC: Отсоединяем все очереди горячих клавиш
    keyboard.unhook_all()
    # LOGIC: Уничтожаем само приложение
    app.destroy()

# LOGIC: При запуске скрипта
if __name__ == "__main__":
    # LOGIC: Создаём само приложение
    app = App()

    # LOGIC: Обработчик закрытия окна
    app.protocol("WM_DELETE_WINDOW", on_close)

    # LOGIC: Проверка нажатия горячих клавиш
    check_hotkeys()

    # LOGIC: Запуск приложения
    app.mainloop()