# Guía de Luna y Freefall en Windows

## Abrir Luna

Si ya está instalada, usá **Luna - Freefall** en el escritorio o abrí **Luna.cmd** en la carpeta de instalación. También podés iniciarla desde PowerShell.

~~~powershell
$install = Join-Path $env:LOCALAPPDATA 'FreefallCLI'
& "$install\Scripts\pythonw.exe" -I "$install\luna.py"
~~~

## Dónde está cada cosa

| Ubicación | Contenido |
| --- | --- |
| Carpeta donde clonaste Luna | Copia de Git. Contiene el README, los archivos de Luna y el código de Freefall. Ejecutá git rev-parse --show-toplevel dentro del clon para obtener su ruta. |
| %LOCALAPPDATA%\FreefallCLI | Instalación que carga el acceso directo, con el entorno de Python y tus archivos locales. |
| %LOCALAPPDATA%\FreefallCLI\mis-comandos.json | Tus atajos de búsqueda. |
| %LOCALAPPDATA%\FreefallCLI\notebooks | Notebooks personales de Colab y Kaggle, si los guardaste allí. |
| [Fork de Luna en GitHub](https://github.com/jaimefreyre/luna/tree/luna) | Código publicado en la rama luna. El proyecto original está en [Freefall](https://github.com/walidboulanouar/freefall). |

En el clon, luna_windows/luna.py contiene el panel, escritorio.py y panel_worker.py conectan el control de PC, voz-luna.py maneja el micrófono, flujo.py captura Firefox y canales.py conecta los modelos. El motor de Freefall está en src/freefall.

## Uso del panel

Pulsá el nombre del modelo en la parte superior para elegir tu proveedor.

| Sección | Ejemplo de uso |
| --- | --- |
| **Chat** | Escribí una pregunta y pulsá Enter. Para introducirla por voz, pulsá **Dictar**, revisá el texto y envialo. |
| **Buscar** | Escribí un tema o usá **/buscar historia del ajedrez**. Luna muestra un resumen con enlaces. |
| **PC** | Escribí **Abrí la Calculadora**. Usá Codex Plus visual para tareas guiadas por pantalla. DeepSeek gratuito admite abrir aplicaciones conocidas, escribir texto literal y hacer clic en coordenadas explícitas. |
| **Juegos** | Seleccioná Codex Plus visual y elegí **Ajedrez** o **Tres en raya** para jugar contra la computadora. |
| **Video** | Abrí un video de Firefox en **Imagen en imagen**, entrá en **Video** y pulsá **Iniciar**. Podés activar **Leer en voz alta** y **Gestos faciales**. |

Para conversar sin pulsar Dictar en cada turno, activá **Micrófono** y **Conversación por voz continua**. Decí «Luna pregunta» y esperá **Escuchando**. Después de la respuesta, esperá que vuelva a aparecer **Escuchando** antes de continuar. La transcripción local puede confundir frases cortas. **Borrar contexto** limpia la memoria de esa sesión. El contador de video mide el tiempo de seguimiento de Luna.

Para el control real revisá las confirmaciones y escribí **live** cuando Freefall lo pida. Podés interrumpir con **Detener** o con dos pulsaciones de Esc en un segundo. Para ver tus atajos escribí **/miscomandos**. Agregá plantillas como **"/recetas": "recetas fáciles con {tema}"** a tu mis-comandos.json local, conservando la sintaxis JSON.

## Control y video con NOCA

### Comprobar un clic

En **PC** usá una tarea que puedas revisar, como marcar una casilla en una aplicación de prueba. Comprobá la orden antes de autorizar LIVE. Si la geometría de la pantalla cambia entre la observación y el clic, Luna detiene la operación. Si el último paso del turno es un clic o doble clic por coordenadas, Luna compara el área alrededor del puntero con la captura usada para decidir.

* **Cambio estable** indica que dos muestras posteriores muestran un cambio persistente en esa zona. Puede deberse a un efecto visual del propio botón.
* **Resultado sin verificar** indica que falta evidencia. Por ejemplo, si solo cambió otra zona y el modelo dio la tarea por terminada en el mismo turno, Luna se detiene para que revises. Una acción que abre un panel lejos del botón puede haber funcionado. Evitá repetir envíos o compras.

La comprobación usa capturas del flujo LIVE existente y conserva los permisos de Freefall. El filtro puede esperar hasta 550 ms adicionales dentro del tiempo máximo de reacción. No valida el significado del texto escrito ni el resultado de cada paso intermedio.

### Preguntar por una parte de la escena

1. En Firefox abrí **Imagen en imagen**. En Luna seleccioná un modelo con imágenes, entrá en **Video** y pulsá **Iniciar**. Elegí **Preguntas** para enviar solo consultas manuales.
2. Hacé clic dentro de la vista previa. El recuadro verde señala la zona de interés. Escribí o dictá «¿Qué objeto tiene en la mano?» y pulsá Enter. Luna usa el cuadro disponible cuando prepara la consulta. Si necesitás conservar un instante, pausá el reproductor antes de preguntar.
3. Otro clic mueve la zona. Un clic derecho o detener el seguimiento la borra. La selección queda fija en la pantalla y no sigue a una persona. Gradio recibe su clip completo y no usa la lupa.

El modelo recibe una secuencia de la **escena completa** y el detalle del cuadro más reciente. La lupa no oculta el resto del video ni recupera texto que resulte ilegible. Los tiempos indican segundos desde el inicio del seguimiento. Si la imagen queda quieta, se conserva la hora del cuadro original. La selección automática prioriza momentos distintos alrededor de posibles cortes. Cuando hay diálogo nuevo, Luna puede comentar aunque la imagen apenas cambie.

Para revisar el código, consultá [el verificador de clics](../src/freefall/capture/region.py) y [la selección de fotogramas y regiones](../luna_windows/noca_vision.py). Los filtros se ejecutan en la PC. Las consultas siguen usando la cuota del proveedor elegido.

## Actualizar una instalación existente

Cerrá todas las ventanas de Luna y las sesiones de Freefall. Abrí PowerShell en el clon del repositorio. El bloque requiere un clon limpio en la rama luna. Si detecta cambios locales, se detiene para que puedas conservarlos. Si todavía no tenés un clon, ejecutá git clone --branch luna https://github.com/jaimefreyre/luna.git y entrá a la carpeta creada.

El procedimiento guarda una copia fechada de los archivos del programa que va a reemplazar y registra las versiones del entorno Python. Actualiza el paquete Freefall y copia solo archivos del programa versionados. Conserva mis-comandos.json, los modelos, los notebooks, los historiales y las sesiones. Si modificaste un script del programa, recuperá tu versión desde el respaldo y revisá las diferencias antes de aplicarla nuevamente.

~~~powershell
& {
    $ErrorActionPreference = 'Stop'
    $install = Join-Path $env:LOCALAPPDATA 'FreefallCLI'
    $python = Join-Path $install 'Scripts\python.exe'

    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw 'No se encontró una instalación existente. Consultá el README para instalar Luna.'
    }
    if ((git branch --show-current) -ne 'luna' -or -not (Test-Path -LiteralPath 'luna_windows\Luna.cmd')) {
        throw 'Abrí PowerShell en la raíz del repositorio, en la rama luna.'
    }
    if (git status --porcelain) {
        throw 'El repositorio contiene cambios locales. Guardalos antes de actualizar.'
    }
    git pull --ff-only https://github.com/jaimefreyre/luna.git luna
    if ($LASTEXITCODE) { throw 'No se pudo actualizar la copia de Git.' }

    $program = @(git ls-files -- luna_windows | Where-Object {
        $_ -match '^luna_windows/[^/]+\.(py|cmd|toml|html|txt)$' -and
        $_ -notmatch '^luna_windows/test_'
    })
    if ($LASTEXITCODE -or $program.Count -eq 0) { throw 'No se pudo identificar el código de Luna.' }

    $backup = Join-Path $install ('respaldo-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Path $backup | Out-Null
    foreach ($file in $program) {
        $installedFile = Join-Path $install (Split-Path $file -Leaf)
        if (Test-Path -LiteralPath $installedFile -PathType Leaf) {
            Copy-Item -LiteralPath $installedFile -Destination $backup
        }
    }
    & $python -m pip freeze | Set-Content -LiteralPath (Join-Path $backup 'paquetes-antes.txt')
    if ($LASTEXITCODE) { throw 'No se pudo registrar el entorno anterior.' }

    & $python -m pip install --only-binary=:all: --require-hashes -r scripts/brain-lock-windows.txt
    if ($LASTEXITCODE) { throw 'Falló la actualización de las dependencias base.' }
    & $python -m pip install -r luna_windows/requirements.txt
    if ($LASTEXITCODE) { throw 'Falló la actualización de las dependencias de Luna.' }
    & $python -m pip install --no-deps .
    if ($LASTEXITCODE) { throw 'Falló la actualización de Freefall.' }
    & $python -m pip check
    if ($LASTEXITCODE) { throw 'Revisá las dependencias antes de copiar los archivos de Luna.' }

    foreach ($file in $program) {
        Copy-Item -LiteralPath $file -Destination $install -Force
    }
    Write-Output "Actualización aplicada. Respaldo en $backup"
}
~~~

Volvé a abrir **Luna - Freefall** y revisá **/miscomandos**. El respaldo permite recuperar los scripts anteriores. Para volver también a una versión anterior del paquete Freefall, instalá esa revisión de Git con el mismo Python y consultá paquetes-antes.txt para revisar las dependencias.

## Pruebas desde el clon

~~~powershell
$python = Join-Path $env:LOCALAPPDATA 'FreefallCLI\Scripts\python.exe'
& $python -I -m unittest discover -s luna_windows -p 'test_*.py'
~~~
