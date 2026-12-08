# Clong

**Metrónomo de escritorio para Windows programable, minimalista, liviano y de alta precisión**, diseñado especialmente para practicar partituras de piano con cambios de tempo y compás en tiempo real.

Construido en Python con `PySide6` (Qt 6), `numpy` y `sounddevice` (PortAudio), y empaquetable en un ejecutable portable (`Clong.exe`) con `PyInstaller`.

---

## Características principales

- **Precisión musical absoluta (cero drift):**
  - El motor de audio corre a **44,100 Hz** guiado por un reloj absoluto de muestras (`sample_index`), calculando cada evento analíticamente en `float64` acumulado desde el inicio (`error <= 0.5 muestras ≈ 0.011 ms`).
  - Nunca utiliza `time.sleep()` ni timers de interfaz para disparar clics.
  - Los cambios de BPM y firma de compás entre bloques son instantáneos y exactos al cambiar de compás.
- **Compases simples y compuestos:**
  - Presets rápidos (`2/4`, `3/4`, `4/4`, `5/4`, `7/8`, `6/8`, `9/8`, `12/8`) más soporte extensible para cualquier firma válida (`Otro...`, ej. `5/8`, `2/2`, `15/8`).
  - En compases compuestos (`6/8`, `9/8`, `12/8`, etc.), permite elegir explícitamente si el BPM marca la **Negra con puntillo (`♩.`)** (pulso ternario estándar en piano) o la **Corchea (`♪`)** (ideal para práctica lenta conservando acentos ternarios en tiempos 1, 4, 7, 10).
- **Jerarquía sonora de 3 niveles y subdivisiones escalables:**
  - *Downbeat* (Tiempo 1 del compás — acento fuerte), *Beat* (pulsos principales — tono medio) y *Sub-beat* (subdivisiones — tono suave).
  - Incluye **Pulso** y **Corcheas**, modelados sobre un registro extensible (`SUBDIVISIONS`) para añadir tresillos o semicorcheas sin reescribir el motor.
- **Conteo previo (`Count-in`):**
  - Configurable de `0` a `8` compases previos respetando el compás y BPM del bloque de inicio.
  - Diferenciado tanto **sonoramente** (clic más agudo y seco) como **visualmente** (indicador en color cian y cuenta regresiva `Conteo -2, -1` antes del compás real).
- **3 timbres sintetizados por código (sin archivos `.wav` externos):**
  - **Madera** (woodblock cálido con transitorio corto).
  - **Mecánico** (clic seco tipo metrónomo de péndulo clásico con sutil campana en Tiempo 1).
  - **Digital** (onda senoidal/triangular limpia con envolvente anti-clic).
  - Cambiables **en vivo** durante la reproducción sin detener el metrónomo.
- **Editor visual de partituras y gestión de canciones:**
  - Interfaz en **modo oscuro minimalista** con acento ámbar cálido y barra lateral izquierda colapsable (expandida con texto o contraída a iconos).
  - **Canciones:** crear, buscar, abrir (botón o doble clic), renombrar, duplicar y eliminar.
  - **Bloques de intervalos:** edición en línea en tarjetas compactas, agregar, duplicar, eliminar, reordenar mediante **drag-and-drop** o botones `↑`/`↓`, cálculo automático de rangos acumulados (`Comp. 1–5`, `Comp. 6–10`) y duración total, **reproducción directa desde cualquier bloque (`▶`)** y resaltado con auto-scroll del bloque que está sonando.
- **Portable y sin dependencias externas:**
  - Todas las canciones y preferencias se guardan en un archivo local `clong_data.json` con escritura atómica (junto a la raíz del proyecto en desarrollo, o junto a `Clong.exe` en modo ejecutable — nunca dentro de `_MEIPASS`).

---

## Atajos de teclado y detalles de uso

| Acción | Atajo / Control | Comportamiento |
| :--- | :--- | :--- |
| **Reproducir / Pausar / Reanudar** | `Espacio` | Activo en la vista **Editor y Reproductor**. No interfiere cuando estás escribiendo dentro de un campo de texto ni cuando hay un diálogo abierto. |
| **Detener reproducción** | `Esc` | Detiene y reinicia el cursor al inicio. Si estabas escribiendo en una etiqueta, también libera el foco del texto para que puedas pulsar `Espacio` enseguida. |
| **Abrir canción rápido** | Doble clic en la tarjeta | Abre la canción directamente en el Editor y Reproductor. |
| **Practicar un pasaje** | Botón `▶` en cualquier bloque | Inicia desde ese bloque exacto aplicando el `Count-in` con la métrica y BPM de ese bloque. |
| **Reordenar bloques** | Arrastrar tarjeta (`⋮⋮`) o `↑` / `↓` | Recalcula al instante todos los rangos (`Comp. X–Y`) y guarda en `clong_data.json`. |
| **Cambiar Timbre / Volumen** | Controles superiores | Se aplican **en vivo** sin detener la reproducción y se guardan automáticamente. |
| **Editar un bloque mientras suena** | Edición en tarjeta | Detiene automáticamente la reproducción para que la línea de tiempo nunca quede desfasada con lo editado. |

---

## Instalación y ejecución desde GitHub (Windows)

### Requisitos previos
- **Windows 10 / 11** (64 bits recomendado).
- **Python 3.10+** instalado y en el `PATH` (probado con Python 3.12).
- **Git** instalado.

### 1. Clonar el repositorio

```powershell
git clone https://github.com/Joshua-RG/Clong.git
cd Clong
```

### 2. Crear y activar el entorno virtual (`venv`)

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> **Nota de PowerShell:** si Windows bloquea la ejecución de `Activate.ps1`, habilítala una sola vez para tu usuario con:
> `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`

### 3. Instalar dependencias

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

- `requirements.txt` instala únicamente lo necesario para ejecutar Clong (`PySide6`, `numpy`, `sounddevice`).
- `requirements-dev.txt` añade `pytest` (pruebas) y `pyinstaller` (compilación a `.exe`).

### 4. Ejecutar Clong desde código fuente

```powershell
python main.py
```

### 5. Compilar el ejecutable portable (`dist/Clong.exe`)

```powershell
pyinstaller --noconfirm --clean clong.spec
```

Al terminar, el archivo ejecutable queda en `dist\Clong.exe`. Puedes moverlo a cualquier carpeta o anclarlo a la barra de tareas de Windows; el archivo `clong_data.json` se creará automáticamente en la misma carpeta donde coloques `Clong.exe`.

---

## Cómo funciona internamente (Arquitectura)

Clong separa estrictamente la teoría musical, el audio en tiempo real, el almacenamiento y la interfaz gráfica:

```text
[ UI PySide6 (src/ui/) ]
   ├── Edita Song / IntervalBlock ──► [ Storage JSON (src/storage/repository.py) ] ──► clong_data.json
   ├── Solicita Play / Play bloque ─► [ Core Timeline (src/core/timeline.py) ]
   │                                       └── Construye eventos exactos en muestras (float64 @ 44.1 kHz)
   └── Lee PlaybackSnapshot (~60 Hz) ◄── [ Audio Engine (src/audio/engine.py) ]
                                           ├── Callback PortAudio guiado por sample_index absoluto
                                           └── Mezcla clics pre-sintetizados de [ Synth DSP (src/audio/synth.py) ]
```

**Puntos clave de diseño a recordar si modificas el código:**
1. **El hilo de audio nunca toca Qt ni hace asignaciones pesadas:** `MetronomeEngine` mezcla buffers `float32` ya pre-sintetizados (`SoundBank`) usando un `threading.Lock` mínimo. Para evitar deadlocks con PortAudio, `stream.stop()` y `stream.close()` se ejecutan siempre **fuera** de `self._lock`.
2. **La UI solo consulta (`polling`) cuando está reproduciendo:** un `QTimer` de `16 ms` (~60 Hz) en `MainWindow` pide `engine.snapshot()` para pintar pulsos, compás actual y resaltar el bloque activo. Al detenerse la reproducción, el timer se apaga (`0% CPU` en reposo).
3. **Rutas portables con `PyInstaller`:** `src/core/paths.py` distingue `get_app_dir()` (carpeta junto a `Clong.exe` para escribir `clong_data.json`) de `get_resource_dir()` (carpeta `_MEIPASS` de solo lectura donde `PyInstaller` extrae `src/ui/styles.qss`).
4. **Icono nativo en la barra de tareas de Windows:** `main.py` llama a `SetCurrentProcessExplicitAppUserModelID("Clong.Metronome.App.1")` antes de crear `QApplication`, asigna el icono multi-resolución en `QApplication` y `MainWindow`, y `clong.spec` embebe `assets/clong.ico` dentro del `.exe`.

---

## Estructura del proyecto y qué hace cada archivo

### Raíz del repositorio
| Archivo | Responsabilidad |
| :--- | :--- |
| `main.py` | Punto de entrada: registra el `AppUserModelID` en Windows, inicializa `QApplication`, aplica `styles.qss` e icono, y lanza `MainWindow`. Acepta `--info` para imprimir diagnóstico de rutas. |
| `clong.spec` | Especificación de `PyInstaller` para generar `dist/Clong.exe` (`--onefile`, sin consola, con `assets/clong.ico`, `styles.qss`, DLL de PortAudio y exclusión de módulos Qt no usados). |
| `pyproject.toml` | Configuración de `pytest` (`pythonpath = ["."]`, `testpaths = ["tests"]`). |
| `requirements.txt` | Dependencias de ejecución: `PySide6`, `numpy`, `sounddevice`. |
| `requirements-dev.txt` | Dependencias de desarrollo: `pytest`, `pyinstaller`. |
| `assets/clong.ico` | Icono multi-resolución de Windows (`16, 24, 32, 48, 64, 128, 256 px`) embebido en `Clong.exe`. |

### `src/core/` — Dominio musical puro (sin UI ni hardware de audio)
| Archivo | Responsabilidad |
| :--- | :--- |
| `src/core/paths.py` | Detecta modo desarrollo vs. `sys.frozen` (`PyInstaller`). Expone `get_app_dir()`, `get_data_file_path()` (`clong_data.json`) y `get_resource_path()` (`styles.qss`). |
| `src/core/music.py` | Define `AccentLevel` (3 niveles), `TimeSignature` (simples/compuestos y cálculo exacto de duración), `CompoundBpmUnit` (`♩.` vs. `♪`), `MeasurePattern`, `MeasureStep` y el registro extensible `SUBDIVISIONS` (`Pulso`, `Corcheas`). |
| `src/core/models.py` | Modelos `Timbre`, `IntervalBlock`, `BlockRange`, `Song`, `AppSettings`, cálculo en tiempo real de rangos acumulados (`Comp. 1–5`) y duración (`format_duration`), clonado/duplicado y serialización `to_dict`/`from_dict`. |
| `src/core/timeline.py` | Generador `build_timeline()` que proyecta bloques y `count-in` a `TimelineEvent` en `float64` a 44,100 Hz sin drift, con búsquedas `O(log N)` (`event_at_or_before`, `events_in_range`). |

### `src/audio/` — Síntesis DSP y motor de reproducción en tiempo real
| Archivo | Responsabilidad |
| :--- | :--- |
| `src/audio/synth.py` | Síntesis procedural determinista con `numpy` de `Madera`, `Mecánico` y `Digital` en 3 niveles de acento + variación de `count-in`, con rampas anti-clic *raised-cosine*. Expone `SoundBank`, `build_sound_bank()` y `build_all_sound_banks()`. |
| `src/audio/engine.py` | `MetronomeEngine`: abre `sounddevice.OutputStream` (`blocksize=512`, 44.1 kHz, mono `float32`), mezcla voces activas entre buffers (`render_frames`), gestiona `Play / Pausa / Reanudar / Stop`, cambios en vivo de timbre/volumen y `PlaybackSnapshot` thread-safe. |

### `src/storage/` — Persistencia local
| Archivo | Responsabilidad |
| :--- | :--- |
| `src/storage/repository.py` | `JsonRepository` y `AppData`: lee y guarda `clong_data.json` en UTF-8 con escritura atómica (`tempfile` + `os.fsync` + `os.replace`). `load_safe()` respalda automáticamente archivos corruptos (`clong_data.corrupt.<fecha>.json`) en lugar de fallar. |

### `src/ui/` — Interfaz gráfica (`PySide6`)
| Archivo | Responsabilidad |
| :--- | :--- |
| `src/ui/styles.qss` | Hoja de estilos oscura minimalista (superficies carbón `#0F1115`/`#14171D`/`#171B23`, acento ámbar `#E5A93B`, estado `count-in` en cian `#4FB3C8` y diálogos oscuros). |
| `src/ui/icons.py` | Dibuja todos los iconos vectoriales con `QPainter` a 2x HiDPI (sin PNG/SVG externos) y contiene `export_app_ico()` para regenerar `assets/clong.ico`. |
| `src/ui/main_window.py` | Ventana principal (`MainWindow`): coordina `JsonRepository`, `MetronomeEngine`, `CollapsibleSidebar`, `SongsView`, `EditorView`, el `QTimer` de sincronización a 60 Hz y el `eventFilter` de los atajos `Espacio` y `Esc`. |
| `src/ui/songs_view.py` | Vista **Canciones** (`SongsView`, `SongCard`, diálogo oscuro de nombre): búsqueda instantánea, creación, apertura, renombrado, duplicación y eliminación con confirmación. |
| `src/ui/editor_view.py` | Vista **Editor y Reproductor** (`EditorView`, `BlockListWidget`): cabecera de métricas de la canción, panel de reproducción, lista con drag-and-drop (`InternalMove`) y resaltado/auto-scroll del bloque activo. |
| `src/ui/widgets/sidebar.py` | `CollapsibleSidebar`: barra lateral animada (`150 ms`) entre modo expandido (`224 px`) y contraído (`64 px`), con estado persistido en `clong_data.json`. |
| `src/ui/widgets/block_card.py` | `BlockCard`: tarjeta compacta editable de 2 filas (rango acumulado, etiqueta, compases, compás con diálogo `Otro...`, unidad compuesta condicional, BPM, subdivisión y botones `▶`, `↑`, `↓`, duplicar y eliminar) con recálculo *in-place*. |
| `src/ui/widgets/playback_panel.py` | `PlaybackPanel`: barra de timbre, volumen y `count-in`, botones de transporte, indicador de pulsos, lectura en vivo de compás/bloque/BPM y barra de progreso. |
| `src/ui/widgets/beat_indicator.py` | `BeatIndicatorWidget`: componente `QPainter` que dibuja los pulsos del compás activo (`1..N`) con halo dorado en Tiempo 1, tono cian en `count-in` y feedback de subdivisiones. |

### `tests/` — Suite de pruebas unitarias (`68 tests` con `pytest`)
| Archivo | Qué valida |
| :--- | :--- |
| `tests/test_paths.py` | Resolución de rutas en modo fuente, `PyInstaller --onefile` (`_MEIPASS`) y `--onedir`. |
| `tests/test_music.py` | Firmas simples/compuestas, equivalencia `♩.` vs `♪`, acentos, extensibilidad de `SUBDIVISIONS` y cálculos de `Song`/`BlockRange`. |
| `tests/test_timeline.py` | Precisión `<= 0.5` muestras sin drift tras 1,000 compases con BPMs no divisibles, cambios inmediatos de tempo y `count-in`. |
| `tests/test_synth.py` | Integridad `float32`, ausencia de clipping y clics en extremos, jerarquía de volumen, distinción de `count-in` y determinismo. |
| `tests/test_engine.py` | Renderizado exacto cruzando fronteras de buffer, `CallbackStop`, pausa/reanudación, `snapshot()` y cambios en vivo (sin hardware). |
| `tests/test_repository.py` | Carga inicial, round-trip UTF-8 atómico sin `.tmp` residuales, CRUD y respaldo ante JSON corrupto. |
| `tests/test_ui_shell.py` | Carga de `styles.qss`, validez de `assets/clong.ico`, navegación y persistencia del estado colapsado de la barra lateral. |
| `tests/test_songs_view.py` | Flujo CRUD completo, filtro de búsqueda y persistencia en `SongsView`. |
| `tests/test_editor_view.py` | Edición en línea, visibilidad condicional de unidad compuesta, duplicado, reordenamiento y protección del último bloque. |
| `tests/test_playback_ui.py` | Sincronización de `PlaybackPanel`, resaltado de bloques, persistencia de preferencias y atajos `Espacio` / `Esc` respetando `QLineEdit`. |

---

## ¿Dónde tocar si quieres extender o modificar algo?

- **Añadir nuevas subdivisiones (ej. tresillos o semicorcheas):** registra un nuevo `SubdivisionSpec` en `SUBDIVISIONS` dentro de `src/core/music.py`. Aparecerá automáticamente en el selector de cada `BlockCard` y funcionará en `Timeline` y `MetronomeEngine` sin tocar nada más.
- **Afinar o añadir un timbre:** ajusta las frecuencias/envolventes en `src/audio/synth.py` (para un timbre nuevo, añádelo al enum `Timbre` en `src/core/models.py` y a `build_sound_bank()` en `src/audio/synth.py`).
- **Cambiar colores, fuentes o tamaños visuales:** edita `src/ui/styles.qss` (y los colores de `QPainter` en `src/ui/widgets/beat_indicator.py` o `src/ui/icons.py`).
- **Cambiar el diseño del icono:** modifica `_draw_app_mark()` en `src/ui/icons.py` y regenera `assets/clong.ico` con el comando de la sección siguiente antes de recompilar `Clong.exe`.
- **Implementar exportación offline a WAV/MP3 (v2):** reutiliza directamente `build_timeline()`, `build_sound_bank()` y un bucle sobre `MetronomeEngine.render_frames()` (o un renderizador dedicado sobre `Timeline.events`) sin tocar la interfaz de reproducción en vivo.

---

## Comandos útiles de mantenimiento

*(Ejecutar desde la raíz del proyecto en PowerShell con `.\venv\Scripts\Activate.ps1` activado)*

```powershell
# Ejecutar la aplicación en modo desarrollo
python main.py

# Verificar rutas detectadas (carpeta de app, assets y clong_data.json)
python main.py --info

# Correr toda la suite de pruebas (68 tests)
pytest -v

# Correr un solo archivo de pruebas (ejemplo: precisión del timeline)
pytest tests/test_timeline.py -v

# Regenerar assets/clong.ico si modificas el dibujo en src/ui/icons.py
python -c "from pathlib import Path; from PySide6.QtWidgets import QApplication; from src.ui.icons import export_app_ico; app = QApplication([]); export_app_ico(Path('assets/clong.ico'))"

# Recompilar el ejecutable portable dist\Clong.exe tras cualquier cambio
pyinstaller --noconfirm --clean clong.spec

# Probar el ejecutable recién compilado
.\dist\Clong.exe
```

---

## Ideas para futuras versiones (v2+)

- Exportación offline a **WAV / MP3** aprovechando el desacoplamiento `Timeline` + `SoundBank`.
- Nuevas subdivisiones registradas en `SUBDIVISIONS`: **tresillos**, **semicorcheas** y patrones personalizados.
- Cambios graduales de tempo (**ritardando / accelerando**) interpolados muestra a muestra.
- **Bucle (loop)** de un bloque o rango de compases y **Tap Tempo**.
- Importación/exportación de partituras individuales (`.clong.json`).
