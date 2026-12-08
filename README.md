# Clong

**Metrónomo de escritorio programable, minimalista, liviano y de alta precisión para practicar partituras de piano con cambios de tempo y compás en tiempo real.**

Diseñado para Windows con Python (`PySide6`, `numpy`, `sounddevice`), **Clong** permite programar la estructura completa de una obra por bloques de intervalos y tocar de principio a fin sin soltar las manos del piano ni sufrir desfases acumulados.

---

## Principios de diseño

1. **Precisión musical absoluta (cero drift)**
   - Nunca se utilizan `time.sleep()` ni timers de la interfaz gráfica para disparar audio.
   - El motor corre sobre un callback de audio a **44,100 Hz** guiado por un reloj absoluto en muestras (`sample_index`), calculando la posición de cada evento en coma flotante de doble precisión (`float64`) acumulada desde el inicio.
   - Los cambios de BPM y compás entre bloques ocurren de forma instantánea y exacta al cambiar de compás.
2. **Expresividad rítmica real para partituras de piano**
   - Soporte para **compases simples** (`2/4`, `3/4`, `4/4` y extensibles) y **compases compuestos** (`6/8`, `9/8`, `12/8`), indicando de forma explícita si el BPM refiere a la **negra con puntillo** (pulso ternario estándar en piano) o a la **corchea**.
   - **Jerarquía sonora de 3 niveles:**
     1. *Downbeat* (Tiempo 1 del compás — acento fuerte).
     2. *Beat* (Pulsos principales — tono medio).
     3. *Sub-beat* (Subdivisiones — tono suave).
   - **Subdivisiones escalables:** comienza con *Pulso base* y *Corcheas*, modelado de forma extensible para añadir tresillos o semicorcheas sin reescribir el motor.
   - **Conteo previo (`Count-in`):** configurable en compases (`0, 1, 2, 3, 4...`), respetando la métrica y BPM del bloque de inicio y diferenciado visual y sonoramente del compás 1 real.
   - **3 timbres sintetizados proceduralmente** (sin archivos `.wav` externos): `Madera` (woodblock cálido), `Mecánico` (clic seco de péndulo clásico) y `Digital` (beep limpio con envolvente anti-clic).
3. **Bajo consumo y minimalismo funcional**
   - Ventana única en **modo oscuro minimalista** (`PySide6` + QSS personalizado).
   - Barra lateral izquierda desplegable/colapsable (modo expandido con texto o contraído a iconos) con dos vistas claras: **Canciones** y **Editor y Reproductor**.
   - Atajos pensados para operar desde el piano (`Espacio` para Play/Pausa, `Esc` para Stop) y reproducción directa desde cualquier bloque de intervalos.
4. **Arquitectura desacoplada y escalable**
   - La línea de tiempo musical (`core`) y la síntesis de audio (`audio.synth`) están completamente desacopladas del stream en vivo de `sounddevice` (`audio.engine`). En esta primera versión la reproducción es exclusivamente en vivo, pero el diseño deja el camino directo para renderizar/exportar a WAV o MP3 en el futuro.
   - Empaquetable en un ejecutable `.exe` portable con `PyInstaller`, resolviendo rutas con `sys.frozen` / `sys.executable` para guardar siempre `clong_data.json` junto al ejecutable y nunca en `_MEIPASS`.

---

## Arquitectura y estructura del proyecto

```text
Clong/
├── main.py                     # Punto de entrada de la aplicación de escritorio
├── clong.spec                  # Especificación oficial de PyInstaller para Clong.exe
├── pyproject.toml              # Configuración de pytest (pythonpath y testpaths)
├── requirements.txt            # Dependencias de ejecución (PySide6, numpy, sounddevice)
├── requirements-dev.txt        # Dependencias de desarrollo (pytest, pyinstaller)
├── .gitignore
├── README.md
├── assets/
│   └── clong.ico               # Icono multi-resolución de Windows (16..256 px) para Clong.exe
├── src/
│   ├── __init__.py
│   ├── core/                   # Dominio musical puro (sin dependencias de UI ni audio I/O)
│   │   ├── __init__.py
│   │   ├── models.py           # Song, IntervalBlock, AppSettings y cálculos de rangos/duración
│   │   ├── music.py            # Firmas simples/compuestas, pulso compuesto y subdivisiones escalables
│   │   ├── timeline.py         # Generador de eventos en muestras (float64) + count-in (cero drift)
│   │   └── paths.py            # Resolución de rutas para ejecución local y PyInstaller (sys.frozen)
│   ├── audio/                  # Síntesis DSP y motor de reproducción en tiempo real
│   │   ├── __init__.py
│   │   ├── synth.py            # Generación procedural de timbres (Madera, Mecánico, Digital + Count-in)
│   │   └── engine.py           # Callback sounddevice a 44.1 kHz guiado por sample_index absoluto
│   ├── storage/                # Persistencia local en JSON
│   │   ├── __init__.py
│   │   └── repository.py       # Carga/guardado atómico de clong_data.json (canciones y preferencias)
│   └── ui/                     # Interfaz gráfica de escritorio construida con PySide6
│       ├── __init__.py
│       ├── styles.qss          # Hoja de estilos oscura minimalista (acento ámbar cálido)
│       ├── icons.py            # Iconos vectoriales QPainter (nítidos en HiDPI, sin PNG/SVG)
│       ├── main_window.py      # Ventana principal, sidebar colapsable y atajos globales
│       ├── songs_view.py       # Vista de gestión de canciones (crear, duplicar, renombrar, eliminar)
│       ├── editor_view.py      # Vista combinada de reproductor en vivo y editor de intervalos
│       └── widgets/            # Componentes reutilizables
│           ├── __init__.py
│           ├── sidebar.py      # Barra lateral izquierda desplegable/colapsable animada
│           ├── block_card.py   # Tarjeta editable compacta de bloque de intervalos
│           ├── beat_indicator.py # Indicador visual vectorial de pulsos (QPainter)
│           └── playback_panel.py # Barra de timbre/volumen/count-in y monitor en vivo
└── tests/                      # Pruebas unitarias (pytest)
    ├── test_paths.py           # Resolución de rutas en modo desarrollo y PyInstaller
    ├── test_music.py           # Compases simples/compuestos, subdivisiones y cálculos
    ├── test_timeline.py        # Precisión cero drift en piezas largas, cambios de BPM y count-in
    ├── test_synth.py           # Validación de timbres, envolventes y ausencia de clipping
    ├── test_engine.py          # Renderizado exacto por muestras, pausa/reanudación y cambio en vivo
    ├── test_repository.py      # Persistencia, serialización y recuperación de clong_data.json
    ├── test_ui_shell.py        # Pruebas headless de ventana principal, QSS y sidebar persistente
    ├── test_songs_view.py      # Pruebas headless de gestión CRUD y búsqueda en SongsView
    ├── test_editor_view.py     # Pruebas headless del editor de bloques, reordenamiento y cálculos
    └── test_playback_ui.py     # Pruebas headless de reproducción sincronizada y atajos Espacio/Esc
```

> **Nota sobre la sincronización UI ↔ Audio:** El hilo de audio nunca bloquea ni llama directamente a Qt. El motor mantiene su estado actual (muestra en curso, índice de evento, bloque activo, compás y pulso actual) de forma liviana y thread-safe; la UI consulta ese estado a ~60 Hz mediante un `QTimer` únicamente para pintar indicadores visuales.

---

## Pipeline de desarrollo en Windows

### Requisitos previos
- **Windows 10 / 11**
- **Python 3.10+** disponible en el `PATH` (verificar con `python --version`)
- **Git** instalado

### 1. Crear y activar el entorno virtual (`venv`)

En PowerShell, desde la raíz del repositorio:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

> Si PowerShell restringe la ejecución de scripts locales, puedes habilitarlo solo para tu usuario con:
> `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned`
> o ejecutar directamente con `.\venv\Scripts\python.exe` sin activar el script.

### 2. Instalar dependencias

Con el entorno virtual activado:

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
pip install -r requirements-dev.txt
```

### 3. Ejecutar la aplicación en local

```powershell
python main.py
```

### 4. Ejecutar pruebas unitarias

```powershell
pytest -v
```

### 5. Compilar ejecutable `.exe` para Windows (`PyInstaller`)

Con el entorno virtual activado:

```powershell
pyinstaller --noconfirm --clean clong.spec
```

El ejecutable resultante se generará en `dist/Clong.exe` (con el icono embebido `assets/clong.ico`, sin ventana de consola y con la DLL de PortAudio incluida). Al ejecutarse, **Clong** detecta `sys.frozen` y utiliza el directorio de `sys.executable` para crear y leer `clong_data.json` junto al `.exe` (nunca dentro del directorio temporal `_MEIPASS`).

---

## Roadmap detallado (commit por commit)

**Progreso actual:** 12 / 12 commits completados (`build: configure PyInstaller packaging for Windows standalone executable`) — **v0.1.0 lista**.

El proyecto se construye de manera incremental en fases pequeñas, verificables y probables localmente antes de avanzar a la siguiente:

| # | Estado | Conventional Commit sugerido | Alcance de la entrega |
| :-: | :-: | :--- | :--- |
| **1** | ✅ | `docs: initialize repository with README and gitignore` | Creación de `.gitignore` (Python/Windows/PyInstaller/datos locales) y `README.md` con arquitectura, pipeline y roadmap completo. |
| **2** | ✅ | `chore: setup python project structure, dependencies and path resolver` | Esqueleto de carpetas (`src/`, `tests/`), `pyproject.toml`, `requirements.txt`, `requirements-dev.txt`, `main.py` inicial, `src/core/paths.py` compatible con `PyInstaller` y pruebas en `tests/test_paths.py`. |
| **3** | ✅ | `feat(core): implement musical models, time signatures and extensible subdivisions` | Modelos `Song`, `IntervalBlock` y `AppSettings`; soporte de compases simples y compuestos (`6/8`, `9/8`, `12/8` con modo de BPM en negra con puntillo o corchea); subdivisiones extensibles (`Pulso`, `Corcheas`); cálculo automático de rangos (`Comp. 1–5`) y duración total; pruebas en `tests/test_music.py`. |
| **4** | ✅ | `feat(core): build sample-accurate zero-drift timeline generator with count-in` | Generador `Timeline` basado en `float64` acumulado a 44,100 Hz; eventos con 3 niveles de acentuación (*Downbeat*, *Beat*, *Sub-beat*); `count-in` configurable y generación desde cualquier bloque; pruebas de precisión cero drift en piezas largas en `tests/test_timeline.py`. |
| **5** | ✅ | `feat(audio): add procedural DSP synthesizer for wood, mechanical and digital timbres` | Síntesis procedural con `numpy` de los timbres `Madera`, `Mecánico` y `Digital` en 3 niveles jerárquicos + timbre diferenciado de `count-in`, con envolventes limpias anti-clic y pruebas en `tests/test_synth.py`. |
| **6** | ✅ | `feat(audio): implement real-time sounddevice playback engine` | Motor en tiempo real con `sounddevice.OutputStream` guiado por `sample_index` absoluto, mezcla sin asignaciones innecesarias, volumen, `Play / Pausa / Stop`, reproducción desde un bloque específico, estado thread-safe para la UI y pruebas en `tests/test_engine.py`. |
| **7** | ✅ | `feat(storage): add local JSON persistence for songs and preferences` | Persistencia local atómica en `clong_data.json` para canciones, intervalos y preferencias de usuario (timbre, volumen, count-in) con pruebas en `tests/test_repository.py`. |
| **8** | ✅ | `feat(ui): create dark minimalist main window with collapsible sidebar` | Ventana principal en `PySide6` con tema oscuro minimalista (`styles.qss` en ámbar cálido), iconos vectoriales `QPainter`, barra lateral izquierda desplegable/colapsable persistente y navegación entre **Canciones** y **Editor y Reproductor**. |
| **9** | ✅ | `feat(ui): build songs management view` | Vista de **Canciones** conectada a `storage`: listar, buscar, crear, abrir, renombrar, duplicar y eliminar canciones, mostrando bloques, compases totales, rango de BPM y duración estimada. |
| **10** | ✅ | `feat(ui): build interval blocks editor with reorder and real-time calculations` | Editor completo de bloques de intervalos en tarjetas compactas de 2 filas: agregar, edición en línea sin pérdida de foco, eliminar, duplicar, reordenar (drag-and-drop y botones `↑`/`↓`), selector de compás extensible (`Otro...`), selector condicional de unidad compuesta (`♩.` vs `♪`), BPM, subdivisión y cálculo en vivo de rangos acumulados y duración total. |
| **11** | ✅ | `feat(ui): integrate live playback panel, visual beat indicators and keyboard shortcuts` | Panel de reproducción sincronizado (`PlaybackPanel` + `BeatIndicatorWidget`), controles persistentes de timbre/volumen/`count-in` en vivo, indicador visual diferenciado en cian para `count-in`, compás/etiqueta/BPM activos, resaltado y auto-scroll del bloque en curso, botón `▶` por bloque y atajos `Espacio` / `Esc` respetando campos de texto. |
| **12** | ✅ | `build: configure PyInstaller packaging for Windows standalone executable` | Limpieza final de demos/ejemplos, icono multi-resolución `assets/clong.ico` (16–256 px) + `AppUserModelID` para la barra de tareas de Windows, `clong.spec` con empaquetado de `styles.qss` y PortAudio, y verificación de `dist/Clong.exe`. |

---

## Decisiones técnicas registradas

- **Separación de rutas persistentes vs. recursos empaquetados (Commit 2):** `src/core/paths.py` distingue `get_app_dir()` (siempre junto a `sys.executable` en modo `sys.frozen`, donde se guarda `clong_data.json`) de `get_resource_dir()` (apunta a `sys._MEIPASS` en ejecutable `--onefile` para recursos estáticos de solo lectura como `styles.qss`).
- **Configuración de `pytest` mediante `pyproject.toml` (Commit 2):** Se añade un `pyproject.toml` mínimo con `pythonpath = ["."]` y `testpaths = ["tests"]` para que `pytest -v` funcione directamente desde PowerShell en Windows sin configurar variables de entorno `PYTHONPATH`.
- **Unidad de BPM en compases compuestos (Commit 3):** En `6/8`, `9/8`, `12/8` el usuario elige explícitamente entre `Negra con puntillo (♩.)` (pulso ternario estándar en piano: `Pulso` marca los grupos ternarios y `Corcheas` divide cada grupo en 3) o `Corchea (♪)` (ideal para estudio lento: marca cada corchea al BPM indicado preservando los acentos ternarios en los tiempos 1, 4, 7, 10).
- **Subdivisiones extensibles mediante `SubdivisionRegistry` (Commit 3):** Cada subdivisión se registra como un `SubdivisionSpec` desacoplado que construye un `MeasurePattern` inmutable (`MeasureStep` + `AccentLevel`). Añadir tresillos o semicorcheas en el futuro no requerirá reescribir la línea de tiempo ni el motor de audio.
- **Cálculo analítico de muestras y `count-in` en pulso principal (Commit 4):** En `src/core/timeline.py` cada evento se proyecta desde `block_start_seconds + (m + step/N) * sec_per_measure` en `float64` sin acumular redondeos enteros, manteniendo el error acotado a `<= 0.5` muestras (`~0.011 ms` a 44.1 kHz). El `count-in` utiliza siempre el pulso principal (`SubdivisionId.BEAT`) del bloque de inicio (en cuenta regresiva `-N .. -1`) para ofrecer una entrada limpia antes del compás real.
- **Bancos de sonido pre-sintetizados y deterministas (Commit 5):** `src/audio/synth.py` pre-genera buffers mono `float32` deterministas (semillas fijas de `np.random.default_rng`) con rampas raised-cosine anti-clic en inicio/fin y sin archivos `.wav`. Esto evita cálculos trigonométricos o asignaciones de memoria dentro del callback de audio en tiempo real y permite cambiar de timbre instantáneamente sin glitches.
- **Cierre de stream fuera del lock y `blocksize=512` (Commit 6):** En `src/audio/engine.py`, `stream.stop()` y `stream.close()` se ejecutan siempre fuera de `self._lock` para eliminar cualquier posibilidad de deadlock con el hilo de PortAudio. El tamaño de bloque por defecto (`512` muestras ≈ `11.6 ms` a 44.1 kHz) ofrece respuesta ágil sin xruns en Windows, y en `pause()` se libera el dispositivo conservando exactamente `sample_index` para reanudar sin drift.
- **Escritura atómica y recuperación segura en JSON (Commit 7):** `src/storage/repository.py` guarda `clong_data.json` en UTF-8 legible (`ensure_ascii=False`) mediante archivo temporal + `os.fsync` + `os.replace` para evitar corrupción ante cierres inesperados, e incluye `load_safe()` que respalda automáticamente un archivo dañado (`clong_data.corrupt.<timestamp>.json`) antes de restaurar valores por defecto.
- **Identidad visual oscura minimalista e iconos vectoriales (Commit 8):** Tema oscuro carbón (`#0F1115` / `#14171D` / `#171B23`) con acento **ámbar/dorado cálido** (`#E5A93B`) diseñado para estudio con poca luz, e iconos dibujados por código con `QPainter` a 2x HiDPI (`src/ui/icons.py`) para evitar archivos gráficos externos. Los bloques del editor usarán tarjetas compactas en lista vertical.
- **Edición en línea y recálculo in-place de bloques (Commit 10):** Cada `BlockCard` permite editar etiqueta, compases, compás (presets + diálogo validado `Otro...`), unidad compuesta (visible solo en `6/8`, `9/8`, `12/8`, etc.), BPM y subdivisión directamente en la tarjeta; al cambiar un valor se actualizan los rangos (`Comp. 1–5`, `Comp. 6–10`) y la duración total *in-place* sin reconstruir widgets ni perder foco, y el drag-and-drop (`BlockListWidget`) reconstruye limpiamente las tarjetas a partir del nuevo orden de `block_id`.
- **Sincronización visual sin carga en reposo y atajos inteligentes (Commit 11):** El `QTimer` de 16 ms (~60 Hz) solo corre durante la reproducción activa (0% CPU en reposo) y únicamente pinta `PlaybackSnapshot` sin intervenir nunca en el reloj de audio. Los atajos `Espacio` (Play/Pausa) y `Esc` (Stop) se filtran en `MainWindow.eventFilter` respetando diálogos modales y la escritura dentro de `QLineEdit`; cambiar timbre o volumen actúa en vivo, mientras que editar un bloque detiene la reproducción para mantener la línea de tiempo consistente.
- **Icono nativo en barra de tareas y empaquetado liviano con `PyInstaller` (Commit 12):** Se registra `SetCurrentProcessExplicitAppUserModelID("Clong.Metronome.App.1")` antes de instanciar `QApplication` y se asigna un icono multi-resolución (`16..256 px`, idéntico al `assets/clong.ico` embebido en `Clong.exe`) tanto en `QApplication` como en `MainWindow`. El archivo `clong.spec` excluye módulos Qt no utilizados, incluye `styles.qss` y solo la DLL de PortAudio de la arquitectura actual, y desactiva UPX para evitar falsos positivos de antivirus.

---

## Flujo de trabajo con Git

Este proyecto sigue un flujo de **desarrollo incremental con control manual de Git**:

1. Cada fase corresponde a una entrega pequeña y revisable del roadmap.
2. Al finalizar una fase, se explican los archivos creados/modificados y se entregan los comandos exactos para probar el avance en local.
3. Los comandos `git status`, `git add`, `git commit` (siguiendo **Conventional Commits**) y `git push` los ejecuta manualmente el desarrollador tras validar cada cambio.

---

## Roadmap futuro (v2+)

Gracias al desacoplamiento entre `src/core/`, `src/audio/synth.py` y `src/audio/engine.py`, futuras versiones podrán incorporar sin reescribir la base:

- **Exportación offline a WAV y MP3:** renderizar la `Timeline` directamente a un buffer de audio usando los mismos sintetizadores.
- **Nuevas subdivisiones:** tresillos, semicorcheas, dosillos en compases compuestos y patrones personalizados.
- **Cambios progresivos de tempo:** soporte para *ritardando* y *accelerando* interpolados muestra a muestra.
- **Utilidades de práctica:** *loop* (bucle) de un bloque o rango de compases, *Tap Tempo* e importación/exportación de canciones individuales (`.clong.json`).
- **Perfiles de sonido adicionales:** nuevos timbres sintetizados o carga opcional de muestras personalizadas.
