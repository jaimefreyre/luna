# Luna para Windows

Luna es un **fork independiente de [Freefall](https://github.com/walidboulanouar/freefall)** basado en [v0.3.0](https://github.com/walidboulanouar/freefall/tree/v0.3.0). Conserva la [licencia MIT](LICENSE) y la [documentación original](README.freefall.md). El proveedor de ChatGPT incorpora el trabajo de [Freefall #633](https://github.com/walidboulanouar/freefall/pull/633) para Windows y comprueba que la cuenta sea Plus.

Luna reúne chat, búsqueda, control de Windows, juegos y seguimiento de videos de Firefox en un panel. Podés elegir el modelo, escribir o dictar, y activar comentarios por voz.

**Si Luna ya está instalada**, abrí **Luna - Freefall** en el escritorio o ejecutá **Luna.cmd** en la carpeta de instalación. La guía incluye las rutas de Windows, el mapa del código y cómo actualizar desde GitHub conservando tus configuraciones. [Guía de Luna en Windows](docs/guia-windows.md) · [Actualizar una instalación existente](docs/guia-windows.md#actualizar-una-instalación-existente)

## Panel unificado

Abrí **Luna.cmd** en la carpeta de instalación. Pulsá el nombre del modelo para elegir proveedor. Escribí en el campo inferior y pulsá Enter. El panel mantiene los controles de seguridad y abre cada tarea LIVE en un proceso separado.

| Sección | Cómo usarla |
| --- | --- |
| Chat | Hacé una pregunta o activá Web para incluir fuentes. |
| Buscar | Escribí el tema. Podés desmarcar la apertura de Google. Los comandos /buscar, /aprender y /fuentes abren el navegador. |
| PC | Describí una acción como «Abrí el Bloc de notas». Ocultá información privada antes de autorizar la captura. |
| Juegos | Elegí Ajedrez o Tres en raya para jugar contra la computadora. Tablero abre la página de tres en raya y Sugerir lee el tablero visible. |
| Video | Abrí Imagen en imagen en Firefox, elegí el idioma y la frecuencia y pulsá Iniciar. Salir de esta sección detiene la captura. |

Para controlar la PC a partir de lo que aparece en pantalla y jugar, elegí **Codex Plus** con un modelo visual. **DeepSeek gratuito** de OpenCode también admite tareas individuales de PC. Puede abrir aplicaciones admitidas, escribir texto literal y hacer clic con coordenadas explícitas. La consola independiente sigue usando Terra para ajedrez por defecto. Escribí `live` en el diálogo de Freefall solo después de revisar la orden. Si no contestás se cancela. Atendé las confirmaciones adicionales y pulsá Esc dos veces en un segundo para interrumpir el control real.

Pulsá **Dictar** para llenar el campo con tu voz, revisá el texto y pulsá Enter. En **PC** también podés activar **Micrófono**, decir «Luna orden» y dictar la tarea antes de pulsar Ejecutar. «Luna buscar» y «Luna pregunta» esperan una segunda frase. También podés decir «Luna ajedrez», «Luna tres en raya», «Luna video», «Luna iniciar» o «Luna pausa». Las autorizaciones de escritorio siempre requieren intervención manual. El navegador, las aplicaciones controladas y el video conservan sus propias ventanas.

Con **Conversación por voz continua**, Luna vuelve a escuchar al terminar de responder. Iniciá con «Luna pregunta» y esperá **Escuchando** entre turnos. La memoria de la sesión conserva las últimas preguntas y respuestas, el contexto de video y el tiempo de seguimiento. Podés limpiarla con **Borrar contexto**.

## Control y video con aportes de NOCA

En **PC**, cuando la última acción de un turno es un clic, Luna comprueba si la zona cambió y se estabilizó. Esto ayuda a detectar cambios pequeños como una casilla marcada. Si aparece **Resultado sin verificar**, revisá la pantalla antes de repetir. Un cambio visual por sí solo no garantiza que la tarea se haya completado.

En **Video**, hacé clic sobre la vista previa para señalar un detalle. Preguntá, por ejemplo, «¿Qué dice el cartel?». El clic derecho quita la selección. Luna conserva el contexto de la escena, elige cuadros distintos y avisa si la imagen está quieta. [Cómo funciona la lupa y qué se comparte](docs/guia-windows.md#control-y-video-con-noca).

La integración adapta las [coordenadas de NOCA](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/agent/src/noca_agent/interaction.py) y usa una implementación local basada en sus [condiciones visuales](https://github.com/NVIDIA/NOCA/blob/0807956d52a0da2664259973ceb5d1e9122dd00f/controllers/computer_controller/contracts/verification.py). El código adaptado conserva su [licencia Apache 2.0](luna_windows/NOCA-LICENSE.txt) y [aviso](luna_windows/NOCA-NOTICE.txt). No requiere el agente remoto, OpenShell, máquinas virtuales, credenciales de NVIDIA ni un proveedor adicional.

## Instalación en Windows x64

Usá Python 3.13 con Tk, el iniciador py y Codex instalado desde Microsoft Store con sesión de ChatGPT Plus. Ejecutá este bloque en PowerShell desde la raíz del repositorio. Está pensado para una instalación nueva. Para una instalación existente, seguí el [procedimiento de actualización](docs/guia-windows.md#actualizar-una-instalación-existente).

~~~powershell
& {
  $d = "$env:LOCALAPPDATA\FreefallCLI"
  if (Test-Path $d) { throw "Ya existe FreefallCLI" }
  py -3.13 -m venv $d
  if ($LASTEXITCODE) { throw "Error al crear el entorno" }
  $p = "$d\Scripts\python.exe"
  & $p -m pip install --only-binary=:all: --require-hashes -r scripts/brain-lock-windows.txt
  if ($LASTEXITCODE) { throw "Error en dependencias base" }
  & $p -m pip install --no-deps .
  if ($LASTEXITCODE) { throw "Error en Freefall" }
  & $p -m pip install -r luna_windows/requirements.txt
  if ($LASTEXITCODE) { throw "Error en dependencias de Luna" }
  Get-ChildItem luna_windows -File | Copy-Item -Destination $d -ErrorAction Stop
  & $p -I "$d\vosk-get.py"
  if ($LASTEXITCODE) { throw "Error en modelos Vosk" }
  & $p -I "$d\whisper-get.py"
}
~~~

## Integración de IACINE

Luna conserva el reconocimiento local de voz para órdenes y diálogo en español e inglés. Instala Vosk y SoundDevice en su propio entorno. El instalador descarga los [modelos Vosk](https://alphacephei.com/vosk/models) y verifica sus sumas SHA-256 antes de extraerlos en la carpeta .models. Whisper Tiny de Systran se descarga desde Hugging Face para la detección automática. El código no necesita la instalación de CineJuntos. No se distribuyen grabaciones, modelos binarios, notebooks ni proveedores externos de IACINE.

## Mirar juntos

1. Abrí un solo video en Firefox en modo Imagen en imagen y dejá la ventana visible.
2. En PowerShell ejecutá lo siguiente. Agregá `--voz` al final para habilitar el micrófono local.

~~~powershell
$d = "$env:LOCALAPPDATA\FreefallCLI"
& "$d\Scripts\pythonw.exe" -I "$d\luna.py"
~~~

3. Iniciá el seguimiento, elegí audio automático y activá la lectura de comentarios si querés escuchar a Luna. Con micrófono probá «Luna pausa», «Luna iniciar» y «Luna pregunta».
4. Abrí [la guía HTML](luna_windows/guia.html) localmente para ver cómo extender los comandos.

El reconocimiento de audio es local. El audio de Firefox puede incluir otras pestañas. Luna envía imágenes seleccionadas, texto transcrito y contexto a Codex. No transmite video continuo. Puede perder diálogos, interpretar mal un chiste o responder tarde. Evitá contenido privado y cerrá la sesión al terminar. El uso consume cuota de tu plan.

## Escritorio y juegos

En la carpeta de instalación abrí Freefall-Demo.cmd para una simulación o Freefall-Control-Real.cmd para operar el escritorio. LIVE puede compartir capturas y efectuar acciones reales. Revisá cada autorización. Usá `/buscar tema`, `/miscomandos` o `/luna`.

Los juegos requieren Edge y dependen de la interfaz de los sitios. Usá `/autojugar` para tres en raya y `/ajedrez` solo contra la IA. Ajedrez requiere Node.js en PATH. La consola clásica usa Terra. Instalá su motor local con este comando.

~~~powershell
npm.cmd install --prefix "$env:LOCALAPPDATA\FreefallCLI\chess-tools" stockfish@19.0.2 --ignore-scripts --no-audit --no-fund
~~~

## Pruebas

Ejecutá `py -3.13 -I luna_windows/test_luna.py` para probar comandos y pausas sin iniciar una sesión. En la instalación, ejecutá diagnostico.py con el Python del entorno para comprobar la actualización de imágenes en Firefox.

## Colab y Kaggle opcionales

Abrí Luna-Notebook.cmd desde FreefallCLI. Elegí un servidor propio ya iniciado. El modo habitual de Luna sigue usando Plus. Estos conectores son independientes de la suscripción y usan los recursos de tu servidor. No contrates recursos de pago para probarlos.

* **T** usa la URL HTTPS de un servidor compatible con Chat Completions, el nombre del modelo y la clave del servidor. Envía texto con la conversación reciente, el diálogo transcrito y el movimiento estimado. También acepta HTTP en localhost para desarrollo.
* **V** usa un servidor Gradio compatible con el notebook de CineJuntos. Pegá el enlace temporal de gradio.live y su clave de sesión. El cliente llama a /gradio_api/call/scene con la clave y un JSON serializado. Incluye un MP4 silencioso de hasta diez segundos, transcripción, pregunta y contexto. Espera un evento complete con una cadena JSON que contenga answer.

Comprobá el destino antes de aceptar. No ingreses credenciales de GitHub, ChatGPT ni de tu cuenta de Kaggle. Los secretos se mantienen en memoria. Se inicia en Preguntas. Abrí el video flotante en Firefox, pulsá Iniciar y esperá unos segundos antes de preguntar. Elegir una frecuencia activa envíos periódicos. Detener frena la captura, pero una consulta enviada puede terminar en el servidor. Cerrá el panel para cambiar de proveedor y apagá el notebook al terminar.

Los scripts y notebooks personales de despliegue se conservan fuera del repositorio público. Para probar ambos protocolos sin conexión ejecutá desde la raíz con el Python del entorno instalado:

~~~powershell
& "$env:LOCALAPPDATA\FreefallCLI\Scripts\python.exe" -I luna_windows/test_notebook.py
~~~

## Cambiar de modelo desde el panel

Pulsá el nombre del modelo debajo del título. Elegí proveedor y modelo y pulsá **Usar modelo**. Cambiar detiene la captura y reinicia el contexto. Para reanudar, pulsá Iniciar y elegí la frecuencia. También podés escribir sin video, salvo en Gradio.

| Proveedor | Entrada | Requisito |
| --- | --- | --- |
| Codex Plus | Imágenes y texto | Sesión Plus. El catálogo incluye modelos ocultos y de texto. Algunos requieren permisos adicionales |
| OpenCode | Imágenes opcionales y texto | opencode.exe en PATH. El selector filtra los identificadores gratuitos terminados en -free |
| Claude | Imágenes opcionales y texto | claude.exe en PATH y sesión Pro o Max. Usá claude auth login para renovar |
| Gemini | Imágenes opcionales y texto | Antigravity CLI con inicio de sesión de Google |
| Colab / Kaggle API | Texto | URL base HTTPS de tu servidor, nombre de modelo y clave temporal |
| Gradio video | Video y texto | Servidor compatible con la ruta scene |

Cada CLI usa su propia cuenta y puede conservar historial. Revisá las cuotas y los ajustes de facturación de cada servicio. No se cambia automáticamente de proveedor. Para Gemini instalá [Antigravity CLI](https://antigravity.google/docs/getting-started/?app=antigravity&tab=cli), colocá agy.exe en FreefallCLI y ejecutá Luna-Gemini.cmd para iniciar sesión. El argumento --gemini de luna.py abre el panel con Gemini Helium Low en pausa.

### Órdenes de Freefall

Abrí Freefall-Control-Real.cmd y escribí una tarea por línea. Por ejemplo, `/buscar historia del ajedrez` abre Google y resume los resultados visibles. Para acciones de escritorio escribí sin barra, por ejemplo `Abrí el Bloc de notas y escribí Hola sin guardar`. Pulsá Esc dos veces en un segundo para detener el control. Enter en blanco cierra la sesión.

Con `/miscomandos` ves los atajos de búsqueda de mis-comandos.json. Para crear otro, agregá una entrada como `"/recetas": "recetas fáciles con {tema}"` separada de la anterior por una coma. Usá una sola aparición de {tema}. Guardá y probá `/recetas lentejas`. Los atajos son plantillas de búsqueda. Las acciones de escritorio se indican en texto libre.

### Consultas web

Marcá **Web**, escribí una pregunta y pulsá Preguntar. El buscador recibe hasta 350 caracteres de esa pregunta. Luna busca fragmentos mediante DDGS y usa Wikipedia en español si faltan resultados. Los títulos y enlaces se muestran en el panel. Pulsá un enlace para comprobar la fuente. El modelo recibe los fragmentos y, si el seguimiento está activo, el contexto habitual del video. No se hacen búsquedas automáticas a partir del micrófono o de la transcripción.

Para comprobar los adaptadores sin usar tus cuentas, ejecutá en la raíz del repositorio el siguiente comando.

~~~powershell
& "$env:LOCALAPPDATA\FreefallCLI\Scripts\python.exe" -I -m unittest discover -s luna_windows -p "test_*.py"
~~~


### Visión en OpenCode, Claude y Gemini

Elegí un modelo multimodal y marcá **Enviar imágenes del video de Firefox**. En OpenCode probá opencode/mimo-v2.6-flash-free si está disponible. El argumento --mimo abre Luna con ese modelo y la captura en pausa. Abrí una sola ventana Imagen en imagen en Firefox y pulsá Iniciar. Elegí No en audio si querés enviar solo imágenes y preguntas. Para comentar automáticamente elegí una frecuencia, por ejemplo 20 s.

Las preguntas visuales adjuntan una cuadrícula de fotogramas y el último cuadro completo o el detalle elegido. Las reacciones automáticas de las CLI externas usan una sola imagen con hasta dos momentos para reducir la transferencia. Las CLI reciben imágenes JPEG, sin transmitir un flujo de video continuo. OpenCode usa adjuntos, Claude usa bloques de imagen en la entrada JSON y Gemini recibe imágenes por ACP. La CLI o el proveedor pueden conservar historial. El modelo puede confundir letras pequeñas y los tiempos de respuesta dependen del servicio. La selección de un modelo no garantiza que admita imágenes.


### MiMo con comentarios por voz

Abrí Luna con los argumentos `--mimo --comentar` para seleccionar el modelo gratuito, activar lectura local y dejar el micrófono apagado. Pulsá Iniciar con Firefox en Imagen en imagen. Para iniciar de inmediato agregá `--iniciar`. El audio automático se transcribe en la PC y se envían texto e imágenes al proveedor. El audio puede incluir otras pestañas. Esc detiene la sesión desde el panel.

La frecuencia de cinco segundos es el intervalo mínimo entre solicitudes. Luna espera diálogo nuevo y no superpone consultas. Si el comentario automático de la CLI tarda más de 16 segundos, lo descarta. Tras 30 análisis automáticos se detiene. Las preguntas explícitas pueden tardar más. La transcripción automática reutiliza el idioma detectado y lo revisa periódicamente. El argumento `--base` de whisper-get.py instala Whisper Base de manera local para mejorar el reconocimiento. Si está instalado se usa en lugar de Tiny.

En el selector Codex Plus se recorren todas las páginas del catálogo de la cuenta. Los modelos de texto reciben únicamente el contexto textual. Los ocultos pueden tener fines específicos o rechazar una consulta normal. La aparición en la lista no concede permisos.

## Modelos visuales y Gemma 4

En Video, PC y Juegos, Luna abre un aviso si el modelo que intentás usar carece de la capacidad requerida. Desde el aviso podés abrir el selector de GPT visual de Codex Plus. Video también admite modelos multimodales en otros proveedores. Para PC y Juegos se requiere Codex Plus visual.

OpenCode admite MiMo Flash Free y Nemotron Super VL Free para video cuando están disponibles en su catálogo. Para Gemma 4, usá Ollama en la misma PC y descargá `ollama pull gemma4:e2b` o `ollama pull gemma4:e4b`. Con Ollama escuchando en localhost, comprobá que `opencode models` liste el identificador ollama/gemma4:e2b o ollama/gemma4:e4b. Volvé a abrir Luna y seleccioná ese modelo en OpenCode con el envío de imágenes activado. La integración apunta a 127.0.0.1:11434. No incluye los pesos.

Para Colab con una T4, empezá por Gemma 4 E2B cuantizado a 4 bits. Para Kaggle con una GPU de 16 GB, probá Gemma 4 E4B cuantizado a 4 bits si querés priorizar calidad y volvés a E2B si falta memoria o sobra demora. Empezá con 4096 tokens de contexto, un fotograma por consulta y concurrencia de uno. Evitá 26B y 31B para una sola GPU de ese tamaño. Los pesos de Ollama y la memoria efectiva son distintos porque el contexto y la visión también consumen memoria.

La opción Colab / Kaggle API de Luna envía texto. Para video usá Gradio y adaptá scene a Gemma 4 para extraer imágenes del clip y pasarlas al modelo junto al diálogo. El notebook de ejemplo conserva su modelo original. Protegé el enlace temporal con la clave del servidor. Consultá [las variantes de Gemma](https://gemma.ai/get-started/) y [los tamaños en Ollama](https://ollama.com/library/gemma4).

### Gestos faciales

En **Video**, activá **Gestos faciales · análisis local**. El detector muestra si hay un rostro frontal aislado o una posible sonrisa. Las imágenes se procesan con OpenCV en la PC y el detector no envía sus resultados al proveedor. Con varios rostros, poca luz o caras de perfil, la señal puede faltar. Una expresión facial no determina felicidad, comodidad ni veracidad.
