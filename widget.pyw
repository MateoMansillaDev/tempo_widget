"""
Widget de escritorio: reloj + timer, cronómetro, pomodoro, tareas, notas y sistema (CPU/RAM).
Requiere: pip install customtkinter psutil pillow   (o ejecutar instalar.bat)
"""
import json
import math
import os
import queue
import threading
import time
import tkinter as tk

import customtkinter as ctk

try:
    import psutil
except ImportError:
    psutil = None
try:
    from PIL import Image, ImageDraw, ImageTk
except ImportError:
    Image = None
try:
    import pystray
except ImportError:
    pystray = None
try:
    import winsound
except ImportError:
    winsound = None

CARPETA = os.path.dirname(os.path.abspath(__file__))
DATOS = os.path.join(CARPETA, "widget_datos.json")

# Paleta
BG = "#12121b"        # color "llave": Windows lo vuelve transparente
CARD2 = "#242434"     # fondo de botones, campos y listas (lo único que se ve "sólido")
HOVER = "#30304a"
TXT = "#ececf4"
GRIS = "#9a9ab4"
ACENTO = "#8b7cf6"
ACENTO_H = "#7563f0"
VERDE = "#4ade80"
NARANJA = "#fb923c"
FUENTE = "Segoe UI"

DIAS = ["Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo"]
MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto",
         "septiembre", "octubre", "noviembre", "diciembre"]
OPCIONES = ["Timer", "Crono", "Pomodoro", "Tareas", "Notas", "Sistema"]


def formato(seg):
    seg = max(0, int(seg))
    h, r = divmod(seg, 3600)
    m, s = divmod(r, 60)
    return f"{h}:{m:02d}:{s:02d}" if h else f"{m:02d}:{s:02d}"


def sonar():
    def _b():
        if winsound:
            for fr in (880, 1100, 880):
                winsound.Beep(fr, 220)
    threading.Thread(target=_b, daemon=True).start()


def f(size, weight="normal"):
    return ctk.CTkFont(family=FUENTE, size=size, weight=weight)


def boton(padre, texto, cmd, primario=False, ancho=88):
    return ctk.CTkButton(
        padre, text=texto, command=cmd, width=ancho, height=34, corner_radius=17,
        font=f(13, "bold" if primario else "normal"),
        fg_color=ACENTO if primario else CARD2,
        hover_color=ACENTO_H if primario else HOVER, text_color=TXT)


def marco(padre):
    return ctk.CTkFrame(padre, fg_color=BG, corner_radius=0)


class Anillo(tk.Canvas):
    """Círculo de progreso suavizado (con Pillow) y el tiempo en el centro."""

    def __init__(self, padre, tam, color=ACENTO):
        super().__init__(padre, width=tam, height=tam, bg=BG, highlightthickness=0)
        self.tam, self.color = tam, color
        self.grosor = max(6, tam // 18)
        self._clave = None
        if Image:
            self.imagen = self.create_image(0, 0)
        else:
            self.fondo = self.create_oval(0, 0, 1, 1, outline=CARD2)
            self.arco = self.create_arc(0, 0, 1, 1, start=90, extent=0, style="arc",
                                        outline=color)
        self.texto = self.create_text(0, 0, text="00:00", fill=TXT)
        self.sub = self.create_text(0, 0, text="", fill=GRIS)
        self._ubicar()

    def _ubicar(self):
        tam = self.tam
        self.coords(self.texto, tam / 2, tam / 2 - tam * 0.03)
        self.itemconfig(self.texto, font=(FUENTE, int(tam / 6), "bold"))
        self.coords(self.sub, tam / 2, tam / 2 + tam * 0.15)
        self.itemconfig(self.sub, font=(FUENTE, max(9, int(tam / 20))))
        if Image:
            self.coords(self.imagen, tam / 2, tam / 2)
        else:
            p = self.grosor + 4
            for item in (self.fondo, self.arco):
                self.coords(item, p, p, tam - p, tam - p)
                self.itemconfig(item, width=self.grosor)

    def redimensionar(self, tam):
        tam = int(tam)
        if abs(tam - self.tam) < 4:
            return
        self.tam, self.grosor = tam, max(6, tam // 18)
        self.configure(width=tam, height=tam)
        self._ubicar()
        if self._clave:
            frac, color = self._clave[0] / 720, self._clave[1]
            self._clave = None
            self.mostrar(self.itemcget(self.texto, "text"), frac, None, color)

    def _dibujar(self, fraccion, color):
        S = 4                                   # dibuja 4x y achica = bordes suaves
        T, g, m = self.tam * S, self.grosor * S, 4 * S
        im = Image.new("RGBA", (T, T), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        caja = [m, m, T - m, T - m]
        d.ellipse(caja, outline=CARD2, width=g)
        if fraccion > 0.001:
            fin = -90 + 360 * fraccion
            d.arc(caja, start=-90, end=fin, fill=color, width=g)
            r, c = (T - 2 * m) / 2 - g / 2, T / 2
            for ang in (-90, fin):              # puntas redondeadas
                a = math.radians(ang)
                x, y = c + r * math.cos(a), c + r * math.sin(a)
                d.ellipse([x - g / 2, y - g / 2, x + g / 2, y + g / 2], fill=color)
        im = im.resize((self.tam, self.tam), Image.LANCZOS)
        self._foto = ImageTk.PhotoImage(im)
        self.itemconfig(self.imagen, image=self._foto)

    def mostrar(self, texto, fraccion, sub=None, color=None):
        fraccion = max(0.0, min(1.0, fraccion))
        color = color or self.color
        self.itemconfig(self.texto, text=texto)
        if sub is not None:
            self.itemconfig(self.sub, text=sub)
        clave = (round(fraccion * 720), color)
        if clave == self._clave:
            return
        self._clave = clave
        if Image:
            self._dibujar(fraccion, color)
        else:
            self.itemconfig(self.arco, extent=-359 * fraccion, outline=color)


class Widget:
    def __init__(self, root):
        self.root = root
        self.datos = self.cargar()
        self.escala = root.winfo_fpixels("1i") / 96
        self.ancho = self.datos.get("ancho", int(340 * self.escala))
        self.alto_panel = self.datos.get("alto_panel", int(300 * self.escala))
        self.abierta = None
        self.cola = queue.Queue()            # mensajes del ícono de la bandeja
        self.icono = None
        self.encima = True

        root.title("Tempo")
        root.configure(fg_color=BG)
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        if os.name == "nt":
            root.attributes("-transparentcolor", BG)
        root.wm_geometry(self.datos.get("posicion", "+80+80"))

        self.arriba = marco(root)
        self.arriba.pack(fill="x", padx=14)
        self.crear_barra()
        self.crear_inicio()
        self.panel = marco(root)
        self.panel.grid_rowconfigure(0, weight=1)
        self.panel.grid_columnconfigure(0, weight=1)
        self.crear_paginas()
        self.crear_agarre()

        self.crear_icono_bandeja()
        self.actualizar_reloj()
        root.after(50, self.aplicar_tamano)
        root.after(250, self.iniciar_ventanas)

    # ---------- persistencia ----------
    def cargar(self):
        try:
            with open(DATOS, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, ValueError):
            return {}

    def guardar(self):
        if hasattr(self, "tareas"):
            self.datos["tareas"] = self.tareas
        if hasattr(self, "notas"):
            self.datos["notas"] = self.notas.get("1.0", "end-1c")
        if self.root.winfo_viewable():
            self.datos["posicion"] = f"+{self.root.winfo_x()}+{self.root.winfo_y()}"
        for viejo in ("modo_mini", "modo_bandeja", "mini_x", "tamano", "mostrar_sistema"):
            self.datos.pop(viejo, None)
        self.datos.update(ancho=self.ancho, alto_panel=self.alto_panel)
        try:
            with open(DATOS, "w", encoding="utf-8") as fh:
                json.dump(self.datos, fh, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def boton_cerrar(self):
        """La ✕ esconde el widget en la flechita; si no hay ícono, lo cierra."""
        if self.icono:
            self.guardar()
            self.root.withdraw()
        else:
            self.cerrar()

    def cerrar(self):
        self.guardar()
        if self.icono:
            self.icono.stop()
        self.root.destroy()

    # ---------- ventana ----------
    def ocultar_de_barra(self, ventana):
        """Saca el ícono de la barra de tareas de Windows (ventana tipo herramienta)."""
        if os.name != "nt":
            return
        import ctypes
        GWL_EXSTYLE, WS_EX_APPWINDOW, WS_EX_TOOLWINDOW = -20, 0x40000, 0x80
        user32 = ctypes.windll.user32
        hwnd = user32.GetParent(ventana.winfo_id())
        estilo = user32.GetWindowLongW(hwnd, GWL_EXSTYLE)
        user32.SetWindowLongW(hwnd, GWL_EXSTYLE,
                              (estilo & ~WS_EX_APPWINDOW) | WS_EX_TOOLWINDOW)

    def iniciar_ventanas(self):
        self.ocultar_de_barra(self.root)
        self.root.withdraw()                 # Windows aplica el estilo al volver a mostrarla
        self.root.after(30, lambda: (self.root.deiconify(),
                                     self.root.attributes("-topmost", self.encima)))

    # ---------- ícono en la bandeja del sistema (la flechita ^) ----------
    def crear_icono_bandeja(self):
        if not (pystray and Image):
            return
        S = 64
        img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        d.ellipse([2, 2, S - 2, S - 2], fill=ACENTO)
        d.ellipse([10, 10, S - 10, S - 10], fill="#1d1d2b")
        c = S / 2
        d.line([c, c, c, 17], fill="white", width=5)          # aguja larga
        d.line([c, c, c + 12, c + 6], fill="white", width=5)  # aguja corta
        d.ellipse([c - 4, c - 4, c + 4, c + 4], fill="white")
        avisar = lambda msg: (lambda icon, item: self.cola.put(msg))
        menu = pystray.Menu(
            pystray.MenuItem("Mostrar / ocultar", avisar("alternar"), default=True),
            pystray.MenuItem("Salir", avisar("salir")))
        try:
            self.icono = pystray.Icon("tempo", img, "Tempo", menu)
            self.icono.run_detached()
        except Exception:
            self.icono = None
            return
        self.revisar_cola()

    def revisar_cola(self):
        # pystray corre en otro hilo: sus clics llegan por esta cola
        try:
            while True:
                msg = self.cola.get_nowait()
                if msg == "alternar":
                    self.alternar_visible()
                elif msg == "salir":
                    self.cerrar()
                    return
        except queue.Empty:
            pass
        self.root.after(150, self.revisar_cola)

    def alternar_visible(self):
        if self.root.winfo_viewable():
            self.guardar()
            self.root.withdraw()
        else:
            self.root.deiconify()
            self.root.attributes("-topmost", self.encima)
            self.root.lift()
            self.root.focus_force()

    def actualizar_icono(self):
        if self.icono:
            titulo = f"Tempo · {self._estado_corto}" if self._estado_corto else "Tempo"
            if self.icono.title != titulo:
                self.icono.title = titulo

    def aplicar_tamano(self):
        self.root.update_idletasks()
        alto = self.arriba.winfo_reqheight() + int(22 * self.escala)
        if self.abierta:
            alto += self.alto_panel
        self.root.wm_geometry(f"{self.ancho}x{alto}")

    def crear_agarre(self):
        agarre = ctk.CTkLabel(self.root, text="◢", text_color=GRIS, fg_color=CARD2,
                              corner_radius=6, font=f(11), width=18, height=18,
                              cursor="size_nw_se")
        agarre.place(relx=1.0, rely=1.0, x=-4, y=-4, anchor="se")
        agarre.bind("<Button-1>", self._inicio_resize)
        agarre.bind("<B1-Motion>", self._resize)
        agarre.bind("<ButtonRelease-1>", lambda e: self.guardar())

    def _inicio_resize(self, e):
        self._r0 = (e.x_root, e.y_root, self.ancho, self.alto_panel)

    def _resize(self, e):
        x0, y0, w0, h0 = self._r0
        self.ancho = max(int(300 * self.escala), w0 + e.x_root - x0)
        if self.abierta:   # con un panel abierto también cambia el alto
            self.alto_panel = max(int(200 * self.escala), h0 + e.y_root - y0)
        self.aplicar_tamano()

    # ---------- barra (arrastrar / encima / cerrar) ----------
    def crear_barra(self):
        barra = marco(self.arriba)
        barra.pack(fill="x", pady=(6, 0))
        asa = ctk.CTkLabel(barra, text="⠿ tempo", text_color=GRIS, font=f(11),
                           fg_color=CARD2, corner_radius=10, height=22, cursor="fleur")
        asa.pack(side="left")
        ctk.CTkButton(barra, text="✕", width=24, height=22, corner_radius=10,
                      fg_color=CARD2, hover_color="#e5484d", text_color=GRIS,
                      font=f(11), command=self.boton_cerrar).pack(side="right")
        self.pin = ctk.CTkButton(barra, text="⬆", width=24, height=22, corner_radius=10,
                                 fg_color=CARD2, hover_color=HOVER, font=f(11),
                                 text_color=ACENTO, command=self.alternar_encima)
        self.pin.pack(side="right", padx=4)
        asa.bind("<Button-1>", self._inicio_arrastre)
        asa.bind("<B1-Motion>", self._arrastre)
        asa.bind("<ButtonRelease-1>", lambda e: self.guardar())

    def alternar_encima(self):
        self.encima = not self.encima
        self.root.attributes("-topmost", self.encima)
        self.pin.configure(text_color=ACENTO if self.encima else GRIS)

    def _inicio_arrastre(self, e):
        self._dx = e.x_root - self.root.winfo_x()
        self._dy = e.y_root - self.root.winfo_y()

    def _arrastre(self, e):
        self.root.wm_geometry(f"+{e.x_root - self._dx}+{e.y_root - self._dy}")

    # ---------- página principal: hora, día y opciones ----------
    def crear_inicio(self):
        self.hora = ctk.CTkLabel(self.arriba, text="", font=f(52, "bold"),
                                 text_color=TXT, height=62)
        self.hora.pack(anchor="w", pady=(4, 0))
        self.fecha = ctk.CTkLabel(self.arriba, text="", font=f(15), text_color=GRIS)
        self.fecha.pack(anchor="w")
        self.estado = ctk.CTkLabel(self.arriba, text="", font=f(12, "bold"),
                                   text_color=ACENTO, height=18)
        self.estado.pack(anchor="w", pady=(0, 6))

        grilla = marco(self.arriba)
        grilla.pack(fill="x")
        self.botones = {}
        for i, nombre in enumerate(OPCIONES):
            b = ctk.CTkButton(grilla, text=nombre, height=32, corner_radius=16,
                              fg_color=CARD2, hover_color=HOVER, text_color=TXT,
                              font=f(12), command=lambda n=nombre: self.alternar_panel(n))
            b.grid(row=i // 3, column=i % 3, sticky="ew", padx=3, pady=3)
            self.botones[nombre] = b
        for c in range(3):
            grilla.grid_columnconfigure(c, weight=1, uniform="op")

    def alternar_panel(self, nombre):
        if self.abierta:
            self.botones[self.abierta].configure(fg_color=CARD2, hover_color=HOVER)
        if self.abierta == nombre:          # mismo botón: se cierra
            self.abierta = None
            self.panel.pack_forget()
        else:
            if not self.abierta:
                self.panel.pack(fill="both", expand=True, padx=14, pady=(8, 22))
            self.abierta = nombre
            self.paginas[nombre].tkraise()
            self.botones[nombre].configure(fg_color=ACENTO, hover_color=ACENTO_H)
            if nombre == "Sistema":
                self.actualizar_sistema()
        self.aplicar_tamano()
        self.root.after(60, self.ajustar_anillos)

    def actualizar_reloj(self):
        t = time.localtime()
        self.hora.configure(text=time.strftime("%H:%M", t))
        self.fecha.configure(text=f"{DIAS[t.tm_wday]}, {t.tm_mday} de {MESES[t.tm_mon - 1]}")
        partes = []
        if self.t_fin:
            partes.append(f"Timer {formato(self.t_fin - time.time() + 0.99)}")
        if self.p_fin:
            partes.append(f"{self.pomo_fase()[0]} {formato(self.p_fin - time.time() + 0.99)}")
        if self.c_ini:
            partes.append(f"Crono {formato(self.crono_t())}")
        self.estado.configure(text="   ·   ".join(partes))
        self._estado_corto = partes[0] if partes else ""
        self.actualizar_icono()
        self.root.after(500, self.actualizar_reloj)

    # ---------- paneles ----------
    def crear_paginas(self):
        self.paginas = {}
        for nombre, crear in (("Timer", self.pag_timer), ("Crono", self.pag_crono),
                              ("Pomodoro", self.pag_pomo), ("Tareas", self.pag_tareas),
                              ("Notas", self.pag_notas), ("Sistema", self.pag_sistema)):
            p = marco(self.panel)
            p.grid(row=0, column=0, sticky="nsew")
            crear(p)
            p.bind("<Configure>", self.ajustar_anillos)
            self.paginas[nombre] = p

    def ajustar_anillos(self, _evento=None):
        for anillo, pagina, sobra in ((self.t_anillo, "Timer", 140),
                                      (self.p_anillo, "Pomodoro", 95)):
            p = self.paginas[pagina]
            w, h = p.winfo_width(), p.winfo_height()
            if w > 1 and h > 1:
                anillo.redimensionar(max(90, min(w - 20, h - int(sobra * self.escala))))

    # ---- Timer ----
    def pag_timer(self, p):
        self.t_anillo = Anillo(p, int(150 * self.escala))
        self.t_anillo.pack(pady=(0, 4), expand=True)
        chips = marco(p)
        chips.pack(pady=2)
        for m in (1, 5, 10, 25):
            ctk.CTkButton(chips, text=f"{m}m", width=44, height=26, corner_radius=13,
                          fg_color=CARD2, hover_color=HOVER, font=f(11), text_color=TXT,
                          command=lambda m=m: self.timer_preset(m)).pack(side="left", padx=3)
        manual = marco(p)
        manual.pack(pady=(6, 0))
        self.t_entry = ctk.CTkEntry(manual, width=170, height=30, corner_radius=15,
                                    placeholder_text="Minutos (ej: 12 o 12:30)",
                                    fg_color=CARD2, border_width=1, border_color=CARD2,
                                    text_color=TXT, justify="center", font=f(12))
        self.t_entry.pack(side="left", padx=3)
        self.t_entry.bind("<Return>", lambda e: self.timer_desde_entry())
        ctk.CTkButton(manual, text="Poner", width=60, height=30, corner_radius=15,
                      fg_color=CARD2, hover_color=HOVER, text_color=TXT, font=f(12),
                      command=self.timer_desde_entry).pack(side="left", padx=3)
        bots = marco(p)
        bots.pack(pady=(8, 0))
        self.t_btn = boton(bots, "Iniciar", self.timer_toggle, primario=True)
        self.t_btn.pack(side="left", padx=4)
        boton(bots, "Reiniciar", self.timer_reiniciar).pack(side="left", padx=4)
        self.t_total, self.t_rest, self.t_fin = 5 * 60, 5 * 60, None
        self.timer_pintar()

    def timer_preset(self, minutos):
        self.t_fin = None
        self.t_total = self.t_rest = minutos * 60
        self.t_btn.configure(text="Iniciar")
        self.timer_pintar()

    def timer_desde_entry(self):
        """Acepta minutos ("12", "1,5"), "min:seg" ("12:30") u "h:min:seg" ("1:05:00")."""
        texto = self.t_entry.get().strip().replace(",", ".")
        try:
            partes = [float(x) for x in texto.split(":")]
            if not 1 <= len(partes) <= 3 or any(x < 0 for x in partes):
                raise ValueError
            if len(partes) == 1:
                segundos = partes[0] * 60
            else:
                segundos = 0
                for x in partes:
                    segundos = segundos * 60 + x
        except ValueError:
            segundos = 0
        if segundos <= 0:                       # inválido: borde rojo un momento
            self.t_entry.configure(border_color="#e5484d")
            self.root.after(900, lambda: self.t_entry.configure(border_color=CARD2))
            return
        self.timer_preset(segundos / 60)
        self.t_entry.delete(0, "end")
        self.root.focus()

    def timer_toggle(self):
        if self.t_entry.get().strip():
            self.timer_desde_entry()
        if self.t_fin:
            self.t_rest = self.t_fin - time.time()
            self.t_fin = None
            self.t_btn.configure(text="Seguir")
        elif self.t_rest > 0:
            self.t_fin = time.time() + self.t_rest
            self.t_btn.configure(text="Pausa")
            self.timer_tick()

    def timer_tick(self):
        if not self.t_fin:
            return
        self.t_rest = self.t_fin - time.time()
        if self.t_rest <= 0:
            self.t_fin = None
            self.t_rest = self.t_total
            self.t_btn.configure(text="Iniciar")
            self.t_anillo.mostrar("¡Listo!", 1, "terminó", VERDE)
            sonar()
            return
        self.timer_pintar()
        self.root.after(200, self.timer_tick)

    def timer_pintar(self):
        frac = self.t_rest / self.t_total if self.t_total else 0
        self.t_anillo.mostrar(formato(self.t_rest + 0.99), frac,
                              "en curso" if self.t_fin else f"de {formato(self.t_total)}")

    def timer_reiniciar(self):
        self.timer_preset(self.t_total / 60)

    # ---- Cronómetro ----
    def pag_crono(self, p):
        self.c_lbl = ctk.CTkLabel(p, text="00:00.0", font=f(42, "bold"), text_color=TXT)
        self.c_lbl.pack(pady=(6, 8))
        bots = marco(p)
        bots.pack()
        self.c_btn = boton(bots, "Iniciar", self.crono_toggle, primario=True, ancho=80)
        self.c_btn.pack(side="left", padx=3)
        boton(bots, "Vuelta", self.crono_vuelta, ancho=70).pack(side="left", padx=3)
        boton(bots, "Reset", self.crono_reset, ancho=70).pack(side="left", padx=3)
        self.c_lista = ctk.CTkScrollableFrame(p, fg_color=CARD2, corner_radius=12, height=80)
        self.c_lista.pack(fill="both", expand=True, pady=(10, 0))
        self.c_ini, self.c_acum, self.c_vueltas = None, 0.0, 0

    def crono_t(self):
        return self.c_acum + (time.time() - self.c_ini if self.c_ini else 0)

    def crono_txt(self):
        t = self.crono_t()
        return f"{formato(t)}.{int(t * 10) % 10}"

    def crono_toggle(self):
        if self.c_ini:
            self.c_acum, self.c_ini = self.crono_t(), None
            self.c_btn.configure(text="Seguir")
        else:
            self.c_ini = time.time()
            self.c_btn.configure(text="Pausa")
            self.crono_tick()

    def crono_tick(self):
        if self.c_ini:
            self.c_lbl.configure(text=self.crono_txt())
            self.root.after(100, self.crono_tick)

    def crono_vuelta(self):
        if self.crono_t() <= 0:
            return
        self.c_vueltas += 1
        fila = ctk.CTkFrame(self.c_lista, fg_color="transparent")
        ctk.CTkLabel(fila, text=f"Vuelta {self.c_vueltas}", text_color=GRIS,
                     font=f(12)).pack(side="left", padx=6)
        ctk.CTkLabel(fila, text=self.crono_txt(), text_color=TXT,
                     font=f(12, "bold")).pack(side="right", padx=6)
        hijos = self.c_lista.winfo_children()
        if len(hijos) > 1:
            fila.pack(fill="x", before=hijos[0])
        else:
            fila.pack(fill="x")

    def crono_reset(self):
        self.c_ini, self.c_acum, self.c_vueltas = None, 0.0, 0
        self.c_lbl.configure(text="00:00.0")
        self.c_btn.configure(text="Iniciar")
        for w in self.c_lista.winfo_children():
            w.destroy()

    # ---- Pomodoro ----
    def pag_pomo(self, p):
        self.p_anillo = Anillo(p, int(150 * self.escala), ACENTO)
        self.p_anillo.pack(pady=(0, 2), expand=True)
        self.p_info = ctk.CTkLabel(p, text="", font=f(12), text_color=GRIS)
        self.p_info.pack()
        bots = marco(p)
        bots.pack(pady=(6, 0))
        self.p_btn = boton(bots, "Iniciar", self.pomo_toggle, primario=True, ancho=80)
        self.p_btn.pack(side="left", padx=3)
        boton(bots, "Saltar", self.pomo_saltar, ancho=70).pack(side="left", padx=3)
        boton(bots, "Reset", self.pomo_reset, ancho=70).pack(side="left", padx=3)
        self.pomo_reset()

    def pomo_fase(self):
        if self.p_trabajo:
            return "Trabajo", 25 * 60, ACENTO
        if self.p_hechos and self.p_hechos % 4 == 0:
            return "Descanso largo", 15 * 60, VERDE
        return "Descanso", 5 * 60, NARANJA

    def pomo_pintar(self):
        nombre, total, color = self.pomo_fase()
        self.p_anillo.mostrar(formato(self.p_rest + 0.99), self.p_rest / total, nombre, color)
        puntos = "●" * (self.p_hechos % 4) + "○" * (4 - self.p_hechos % 4)
        self.p_info.configure(text=f"{puntos}   {self.p_hechos} completados")

    def pomo_toggle(self):
        if self.p_fin:
            self.p_rest, self.p_fin = self.p_fin - time.time(), None
            self.p_btn.configure(text="Seguir")
        else:
            self.p_fin = time.time() + self.p_rest
            self.p_btn.configure(text="Pausa")
            self.pomo_tick()

    def pomo_tick(self):
        if not self.p_fin:
            return
        self.p_rest = self.p_fin - time.time()
        if self.p_rest <= 0:
            sonar()
            self.pomo_cambiar(completo=True)
            self.p_fin = time.time() + self.p_rest   # sigue sola con la próxima fase
        self.pomo_pintar()
        self.root.after(200, self.pomo_tick)

    def pomo_cambiar(self, completo):
        if self.p_trabajo and completo:
            self.p_hechos += 1
        self.p_trabajo = not self.p_trabajo
        self.p_rest = self.pomo_fase()[1]

    def pomo_saltar(self):
        self.pomo_cambiar(completo=False)
        if self.p_fin:
            self.p_fin = time.time() + self.p_rest
        self.pomo_pintar()

    def pomo_reset(self):
        self.p_trabajo, self.p_hechos, self.p_fin = True, 0, None
        self.p_rest = 25 * 60
        self.p_btn.configure(text="Iniciar")
        self.pomo_pintar()

    # ---- Tareas ----
    def pag_tareas(self, p):
        self.tareas = self.datos.get("tareas", [])
        fila = marco(p)
        fila.pack(fill="x", pady=(0, 6))
        self.tarea_in = ctk.CTkEntry(fila, placeholder_text="Nueva tarea…", height=34,
                                     corner_radius=17, fg_color=CARD2, border_width=0)
        self.tarea_in.pack(side="left", fill="x", expand=True)
        self.tarea_in.bind("<Return>", lambda e: self.tarea_agregar())
        boton(fila, "+", self.tarea_agregar, primario=True, ancho=34).pack(side="left", padx=(6, 0))
        self.t_lista = ctk.CTkScrollableFrame(p, fg_color=BG, corner_radius=0, height=150)
        self.t_lista.pack(fill="both", expand=True)
        self.tareas_pintar()

    def tareas_pintar(self):
        for w in self.t_lista.winfo_children():
            w.destroy()
        if not self.tareas:
            ctk.CTkLabel(self.t_lista, text="Sin tareas por ahora", text_color=GRIS,
                         font=f(12), fg_color=CARD2, corner_radius=10).pack(pady=12)
        for i, t in enumerate(self.tareas):
            fila = ctk.CTkFrame(self.t_lista, fg_color=CARD2, corner_radius=10)
            fila.pack(fill="x", pady=3)
            cb = ctk.CTkCheckBox(fila, text=t["texto"],
                                 font=ctk.CTkFont(family=FUENTE, size=13, overstrike=t["hecha"]),
                                 text_color=GRIS if t["hecha"] else TXT,
                                 fg_color=ACENTO, hover_color=ACENTO_H, border_color=GRIS,
                                 checkbox_width=18, checkbox_height=18, corner_radius=9,
                                 command=lambda i=i: self.tarea_marcar(i))
            cb.pack(side="left", padx=10, pady=7)
            if t["hecha"]:
                cb.select()
            ctk.CTkButton(fila, text="✕", width=24, height=24, corner_radius=12,
                          fg_color="transparent", hover_color="#3a2a35", text_color=GRIS,
                          command=lambda i=i: self.tarea_borrar(i)).pack(side="right", padx=6)
        self.guardar()

    def tarea_agregar(self):
        texto = self.tarea_in.get().strip()
        if texto:
            self.tareas.append({"texto": texto, "hecha": False})
            self.tarea_in.delete(0, "end")
            self.tareas_pintar()

    def tarea_marcar(self, i):
        self.tareas[i]["hecha"] = not self.tareas[i]["hecha"]
        self.tareas_pintar()

    def tarea_borrar(self, i):
        del self.tareas[i]
        self.tareas_pintar()

    # ---- Notas ----
    def pag_notas(self, p):
        self.notas = ctk.CTkTextbox(p, fg_color=CARD2, corner_radius=12, border_width=0,
                                    font=f(13), text_color=TXT, wrap="word", height=170)
        self.notas.pack(fill="both", expand=True)
        self.notas.insert("1.0", self.datos.get("notas", ""))
        self.notas.bind("<KeyRelease>", lambda e: self.guardar())

    # ---- Sistema ----
    def pag_sistema(self, p):
        caja = ctk.CTkFrame(p, fg_color=CARD2, corner_radius=12)
        caja.pack(fill="x")
        self.barras = {}
        for i, (nombre, color) in enumerate((("CPU", ACENTO), ("RAM", VERDE))):
            ctk.CTkLabel(caja, text=nombre, font=f(12, "bold"), text_color=GRIS,
                         width=36).grid(row=i, column=0, padx=(12, 6), pady=8)
            barra = ctk.CTkProgressBar(caja, height=8, corner_radius=4,
                                       fg_color="#34344c", progress_color=color)
            barra.grid(row=i, column=1, sticky="ew", pady=8)
            barra.set(0)
            valor = ctk.CTkLabel(caja, text="–", font=f(12), text_color=TXT, width=44)
            valor.grid(row=i, column=2, padx=(6, 10))
            self.barras[nombre] = (barra, valor)
        caja.grid_columnconfigure(1, weight=1)
        if not psutil:
            ctk.CTkLabel(p, text="Instalá psutil para ver CPU y RAM", text_color=GRIS,
                         font=f(12)).pack(pady=8)

    def actualizar_sistema(self):
        # solo mide mientras el panel Sistema está abierto
        if not psutil or self.abierta != "Sistema":
            return
        for nombre, v in (("CPU", psutil.cpu_percent()),
                          ("RAM", psutil.virtual_memory().percent)):
            barra, lbl = self.barras[nombre]
            barra.set(v / 100)
            lbl.configure(text=f"{v:.0f}%")
        if getattr(self, "_sis_job", None):
            self.root.after_cancel(self._sis_job)
        self._sis_job = self.root.after(2000, self.actualizar_sistema)


if __name__ == "__main__":
    ctk.set_appearance_mode("dark")
    app_root = ctk.CTk()
    Widget(app_root)
    app_root.mainloop()
