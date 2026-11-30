# Tempo

Widget de escritorio flotante para Windows hecho en Python con [CustomTkinter](https://github.com/TomSchimansky/CustomTkinter). Muestra la hora y el día, y tiene paneles con herramientas que se abren y cierran con un clic.

## Funciones

- **Reloj y fecha**: es la página principal.
- **Timer**: con anillo de progreso, botones rápidos (1, 5, 10 y 25 min) y alarma al terminar.
- **Cronómetro**: con registro de vueltas.
- **Pomodoro**: ciclos de 25 min de trabajo y 5 de descanso, con un descanso largo cada 4.
- **Tareas**: lista con casillas que se guarda entre sesiones.
- **Notas**: se guardan solas mientras escribís.
- **Sistema**: uso de CPU y RAM, que solo se mide con el panel abierto.

Lo que tengas corriendo (timer, cronómetro o pomodoro) se muestra debajo de la fecha, aunque el panel esté cerrado.

## Características

- Fondo transparente: solo se ven el texto y los botones.
- Siempre encima de las demás ventanas (se puede desactivar con ⬆).
- No ocupa lugar en la barra de tareas.
- Vive en la bandeja del sistema (la flechita ^ de la barra de tareas): la **✕** lo esconde ahí, un clic en el ícono lo vuelve a mostrar y con clic derecho → **Salir** se cierra del todo.
- Se mueve arrastrando la etiqueta **⠿ tempo** y se cambia de tamaño con **◢**.
- Recuerda su posición, su tamaño, las tareas y las notas.

## Instalación

1. Instalá [Python 3](https://www.python.org/downloads/) y tildá **"Add Python to PATH"** durante la instalación.
2. Hacé doble clic en **`instalar.bat`**. El instalador:
   - instala las dependencias (`customtkinter`, `psutil`, `pillow` y `pystray`),
   - crea un acceso directo **Widget** en el escritorio,
   - te pregunta si querés que se abra al iniciar Windows.

### Instalación manual

```
pip install customtkinter psutil pillow pystray
pythonw widget.pyw
```

## Uso

| Acción | Cómo |
|---|---|
| Abrir un panel | Tocar su botón |
| Cerrar el panel | Tocar el mismo botón otra vez |
| Mover el widget | Arrastrar **⠿ tempo** |
| Cambiar el tamaño | Arrastrar **◢** (abajo a la derecha) |
| Quedar encima o no | Botón **⬆** |
| Esconder en la flechita | Botón **✕** |
| Volver a mostrarlo | Clic en el ícono de la flechita |
| Cerrar del todo | Clic derecho en el ícono → **Salir** |

Las tareas y las notas se guardan en `widget_datos.json`, que está excluido del repositorio.

## Archivos

- `widget.pyw`: el widget.
- `instalar.bat`: instalador y creador de accesos directos.
