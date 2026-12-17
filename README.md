# Meridiano

> 🤖 **100 % IA:** proyecto desarrollado íntegramente con inteligencia artificial.

**El mercado, explicado.** Un laboratorio de inversión gratuito, sin anuncios y sin muros de pago. Todo se puede leer sin registro y sin cuenta; la cartera, la watchlist y las alertas de precio viven solo en tu navegador. Cada precio, ratio y herramienta viene con su definición, su fórmula, cómo se interpreta, un ejemplo y su letra pequeña.

**App:** <https://guigarmon3.online/investing/>

![Meridiano — portada](docs/preview.png)

> Meridiano usa **Yahoo Finance** como fuente gratuita y no oficial para acciones, ETFs, índices, divisas, materias primas y bonos. La interfaz refresca sola las cotizaciones visibles cada 15-30 segundos, pero Yahoo puede seguir sirviendo acciones, ETFs e índices con 15-20 minutos de retraso. **Cripto va aparte:** BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK se actualizan por el WebSocket público de Binance, sin cuenta ni clave. Los fundamentales corresponden al último reporte disponible. Si la fuente falla para un activo, la ficha se marca como **simulada**. No es asesoramiento financiero. Meridiano no está afiliado a Yahoo, Binance ni a Investing.com.

**Edición Ronda C:** 120 activos, formularios oficiales de la SEC con enlace a EDGAR, tres guías nuevas y ocho cripto en tiempo real. Todo sigue siendo gratuito, sin anuncios y sin registro.

---

## Qué incluye

- **Portada editorial** con índices, amplitud de mercado, sectores, noticias, calendario y briefings, con la procedencia de los datos siempre visible.
- **Mercados** con índices, acciones, ETFs, cripto, divisas, materias primas y bonos. Tablas ordenables y fichas completas.
- **Ficha de activo** con gráfico SVG, rangos, métricas de valoración, calidad, riesgo, salud financiera, valor razonable, estados financieros, comparables y noticias. Cada ficha indica si sus datos son reales o simulados.
- **Capa Pro gratuita** en la ficha: consenso y objetivos de analistas, estimaciones de BPA e ingresos, cambios de rating, dividendos, propiedad institucional y operaciones de directivos, resultados, cadena de opciones con griegas calculadas bajo demanda y formularios oficiales de la SEC (10-K, 10-Q, 8-K y Form 4) con enlace a EDGAR.
- **Screener** con 19 filtros numéricos explicados, 5 pantallas preconfiguradas, URL compartible, ordenación, columnas de consenso e instituciones y exportación CSV. En móvil los filtros se pliegan para ver los resultados antes.
- **Cartera** local con posiciones, P&L, peso, donut de asignación, watchlist persistente, calculadora de interés compuesto y copia de seguridad JSON para pasar los datos a otro dispositivo.
- **Análisis de cartera** con los cierres históricos del snapshot: rentabilidad anualizada, volatilidad, Sharpe, Sortino, máxima caída, beta y correlación frente al S&P 500, matriz de correlación entre las mayores posiciones, propuesta de rebalanceo a pesos iguales y simulador de aportaciones mensuales con TIR. Todos los cálculos declaran sus límites y no son una predicción.
- **Alertas de precio locales, sin cuenta:** se guardan en el navegador, se comprueban con cada actualización de precios y avisan dentro de la app o con una notificación del navegador si la activas. Sin correo, sin push y sin servidor.
- **Cripto en tiempo real:** BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK se actualizan tick a tick con el WebSocket público de Binance. Si la conexión falla, se usa Yahoo Finance con el sondeo normal. La variación que se muestra es de 24 h.
- **Calendario** con 12 eventos macro editoriales y resultados, dividendos reales del universo, filtros por país, impacto y tipo de evento.
- **Aprender** con 89 términos de glosario, 6 guías y un índice navegable.
- **Comparar** con una explicación honesta de Investing.com e InvestingPro: qué hace bien cada uno, qué cubre Meridiano y qué no intenta sustituir.
- **Procedencia y límites**: badge clicable, diálogo de fuentes, hora de la cotización, retraso declarado y aviso legal dinámico.
- **Actualización automática**: las cotizaciones visibles se refrescan cada 15 s (hasta 3 valores) o 30 s (listas), con pausa manual, pausa al ocultar la pestaña y una píldora que muestra el estado. Si la fuente limita las peticiones, la píldora pasa a «Límite» y el reintento espera hasta 120 s; si falla un activo, pasa a «Datos parciales» y conserva el último precio. El diálogo de procedencia muestra última consulta, última respuesta, próximo intento, cadencia y errores por ticker. Cripto añade un feed WebSocket en tiempo real. No es un feed licenciado para acciones e índices.
- **Instalable como PWA:** manifiesto, iconos y service worker red-primero. La app se puede añadir a la pantalla de inicio y sigue abriendo con el snapshot si el servidor local no está; nunca cachea `/api/`.
- **Modo Explícame** global que muestra la explicación de cada métrica junto al dato.
- **Tema claro/oscuro**, tipografía autoalojada de base amplia (17 px de cuerpo y mínimo 11 px en etiquetas) y funcionamiento sin cookies ni rastreadores.

## Stack

| Capa | Tecnología |
| --- | --- |
| Frontend | HTML, CSS y JavaScript vanilla con módulos ES; gráficos SVG dibujados a mano |
| Backend | Python 3.11+ y FastAPI; uvicorn como servidor ASGI |
| Datos | Snapshot de Yahoo Finance (cotizaciones, fundamentales y noticias), WebSocket público de Binance para cripto y universo determinista de respaldo; exportación a JSON estático |
| Tests | `unittest` (stdlib) y `fastapi.testclient` para el backend; `node --test` para el parser del Worker y la analítica; 109 + 10 + 7 pruebas que corren sin red |
| Accesibilidad | Objetivo WCAG 2.1 AA; auditoría axe-core sin violaciones en las rutas principales |

Sin frameworks de UI, sin bundler y sin dependencias de cliente. El frontend pesa lo justo para cargar rápido y funciona con la API o con los JSON exportados.

## Arranque rápido

```powershell
cd "D:\opencode project\Proyectos-Pequenos\meridiano"

# 1. Dependencias (idealmente en un entorno virtual)
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# 2. Generar el snapshot real (opcional; requiere red y tarda ~90 s con la capa Pro)
python scripts/refresh_live.py

# 3. Servidor de desarrollo
python -m uvicorn app:app --host 127.0.0.1 --port 8765

# 4. Abrir
# http://127.0.0.1:8765
```

La API y el frontend se sirven desde el mismo proceso. La documentación interactiva de la API está en `http://127.0.0.1:8765/api/docs`.

### Modos de datos

| Variable | Comportamiento |
| --- | --- |
| `MERIDIAN_DATA_MODE=auto` (por defecto) | Usa `web/data/live/` si existe; si no, degrada a demo y lo declara. |
| `MERIDIAN_DATA_MODE=live` | Intenta datos reales; si el snapshot falta, sigue respondiendo con demo y muestra el motivo. |
| `MERIDIAN_DATA_MODE=demo` | Fuerza el universo simulado. Útil para tests y para trabajar sin red. |
| `MERIDIAN_LIVE_ONDEMAND=0` | Desactiva la consulta on-demand de tickers que no están en el universo. |
| `MERIDIAN_DB=ruta.db` | Cambia la base SQLite de la API de cuentas, hoy dormida (por defecto `data/meridiano.db`). |

El snapshot se puede regenerar sin reiniciar el servidor con `POST /api/refresh` o con `python scripts/refresh_live.py`. El refresco en segundo plano no bloquea la API; mientras dura, se sigue sirviendo el snapshot anterior.

### Actualización automática de cotizaciones

- **Qué hace:** el frontend consulta `GET /api/quotes?tickers=…` cada 15 s si hay tres valores o menos, y cada 30 s si la lista es mayor. Actualiza precio, variación y hora en el DOM sin recargar la página.
- **Caché y límites:** el servidor guarda cada símbolo 10 s y acepta como máximo 30 tickers por petición. Varias pestañas abiertas no multiplican las llamadas a Yahoo.
- **Pausa:** la píldora «En vivo» de la barra superior permite pausar y reanudar. La preferencia se guarda en `localStorage`; al ocultar la pestaña se detiene el sondeo y al volver se hace un refresco inmediato.
- **Qué no significa:** no es un feed en tiempo real licenciado. El refresco de la interfaz no elimina el retraso de la fuente: Yahoo puede mantener el mismo precio 15-20 minutos en acciones, ETFs e índices. Cripto y divisas suelen estar más al día. La hora que se muestra es la de la cotización, no la de la consulta.
- **Cripto:** BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK se conectan al WebSocket público de Binance (`wss://stream.binance.com`). No requiere clave ni cuenta. Si Binance no responde (red, país bloqueado), el socket se cierra y la interfaz sigue con el sondeo de Yahoo; el fallback es silencioso y no inventa precios. Mientras el WebSocket está conectado, los ticks de cripto no se sobrescriben con el sondeo.
- **Modos:** con `MERIDIAN_DATA_MODE=demo` el endpoint responde `409` y la píldora muestra «Simulado». En modo estático sin endpoint de cotizaciones muestra «Snapshot»; en la versión publicada el Worker sirve `/investing/api/quotes` y la píldora sigue activa.
- **Opciones:** la cadena de opciones no entra en este sondeo. Se descarga bajo demanda y se cachea 10 minutos porque cambia con menos frecuencia y es más costosa.

### Modo estático (sin backend)

El frontend detecta si `/api/health` responde. Si no, intenta cargar el snapshot de `web/data/live/` y, si no existe, usa los JSON de demostración de `web/data/`. Para servirlos hace falta un servidor HTTP local; **abrir `web/index.html` con `file://` no funciona** porque el navegador bloquea `fetch`. En modo estático se puede leer todo y las alertas locales siguen funcionando con el snapshot. Si no hay endpoint de cotizaciones, solo cripto se actualiza por Binance; en la versión publicada el Worker añade `/investing/api/quotes` y también se refrescan acciones, ETFs, índices y divisas.

```powershell
# Opción A: servir solo el frontend con Python
python -m http.server 8000 --directory web
# http://127.0.0.1:8000

# Opción B: usar el propio FastAPI, que ya monta web/ en la raíz
python -m uvicorn app:app --host 127.0.0.1 --port 8765
```

### Publicación en `guigarmon3.online/investing`

La versión pública se sirve desde el Worker `portfolio-2026` de Cloudflare, en `https://guigarmon3.online/investing/`. No hay FastAPI en producción: el snapshot estático cubre fichas, fundamentales, glosario, noticias y calendario; el Worker añade las cotizaciones y Binance añade la cripto.

| Pieza | Dónde vive | Qué hace |
| --- | --- | --- |
| Frontend | `meridiano/web/` | HTML, CSS, JS y snapshot. Es la única fuente; no se duplica a mano. |
| Copia de build | `portfolio-2026/scripts/sync-meridiano.mjs` | Copia `web/` a `dist/investing`, añade `<base href="/investing/">` y activa `MERIDIAN_CONFIG`. |
| Cotizaciones | `portfolio-2026/worker/index.mjs` | `GET /investing/api/quotes?tickers=…` consulta Yahoo, cachea 8 s y limita a 30 tickers. |
| Rutas | `portfolio-2026/wrangler.jsonc` | `/investing/api/*` entra en `run_worker_first`; los assets se sirven desde `./dist`. |
| PWA | `web/manifest.webmanifest` y `web/sw.js` | Manifest y service worker con scope `/investing/`; cachea el shell, los módulos y los JSON. |

Para publicar:

```powershell
cd "D:\opencode project\Proyectos-Importantes\portfolio-2026"
npm run deploy
```

`npm run deploy` compila el portfolio, ejecuta `sync-meridiano.mjs` y despliega el Worker. Si la carpeta hermana `../meridiano/web` no existe, el build falla con un mensaje claro; se puede apuntar a otra ruta con `MERIDIAN_WEB`.

Límites del despliegue:

- Yahoo Finance sigue siendo una fuente gratuita y no oficial; las acciones, ETFs e índices pueden llegar con 15-20 minutos de retraso.
- El endpoint del Worker no sustituye a un proveedor licenciado: no hay profundidad de mercado, datos auditados ni SLA.
- Si Yahoo devuelve un error o limita las peticiones, la interfaz conserva el último precio y lo declara; no inventa cotizaciones.
- El plan gratuito de Cloudflare tiene cuota de peticiones. El sondeo es de 15-30 s y solo consulta los tickers visibles, la watchlist y las alertas activas.
- El snapshot se genera a mano con `python scripts/refresh_live.py`. No se actualiza solo en producción; la fecha del snapshot aparece en el diálogo de procedencia.

## Comandos

| Comando | Qué hace |
| --- | --- |
| `python -m uvicorn app:app --host 127.0.0.1 --port 8765` | Arranca API + frontend |
| `python scripts/refresh_live.py` | Descarga y escribe el snapshot real en `web/data/live/` (incluye la capa Pro) |
| `python scripts/refresh_live.py --fast` | Snapshot sin estados financieros ni noticias (más rápido) |
| `python scripts/refresh_live.py --no-pro` | Snapshot sin consenso, dividendos, propiedad, resultados ni eventos corporativos |
| `python -m unittest discover -s tests` | Ejecuta los 109 tests de Python sin red |
| `node --test tests/analytics.test.mjs` | Ejecuta las 7 pruebas de la analítica de cartera, sin red |
| `cd ../portfolio-2026 && npm run test:worker` | Ejecuta las 10 pruebas del parser de Yahoo del Worker, sin red |
| `python scripts/check_data.py` | Inspección rápida del universo y las métricas |
| `python scripts/export_static.py` | Regenera `web/data/` (respaldo demo) desde Python |
| `python scripts/export_static.py --out ruta` | Exporta a otra carpeta |

Al cambiar `meridiano/data.py`, `metrics.py`, `universe.py`, `glossary.py` o `editorial.py`, regenera los JSON:

```powershell
python scripts/export_static.py
```

Al cambiar CSS o JS, sube la versión de la hoja de estilos en `web/index.html` (`styles.css?v=...`) para evitar cachés viejas. Además, `app.py` envía `Cache-Control: no-cache` para HTML, JS, CSS y JSON (el navegador revalida con ETag en cada visita) y caché larga e inmutable para las fuentes de `web/fonts/`.

## Estructura

```text
meridiano/
├─ app.py                    # FastAPI: API live/demo + StaticFiles
├─ meridiano/
│  ├─ live.py                # Yahoo Finance, parseo, fundamentales, snapshot y LiveStore
│  ├─ pro.py                 # Consenso, dividendos, propiedad, resultados y opciones
│  ├─ sec.py                 # Formularios oficiales de la SEC vía EDGAR
│  ├─ data.py                # Universo demo, fichas, screener, agregados
│  ├─ universe.py            # 120 activos con perfiles y fundamentales de referencia
│  ├─ metrics.py             # Fórmulas: retornos, riesgo, valoración, salud
│  ├─ glossary.py            # 89 términos con definición, fórmula y ejemplo
│  ├─ accounts.py            # Cuentas locales, sesiones y alertas en SQLite
│  └─ editorial.py           # Noticias editoriales, calendario, guías, pantallas y mapa Pro
├─ scripts/
│  ├─ refresh_live.py        # Genera web/data/live/ desde Yahoo Finance
│  ├─ export_static.py       # Exportador del respaldo demo
│  ├─ make_icons.py          # Genera los iconos PNG de la PWA
│  └─ check_data.py          # Diagnóstico de datos
├─ tests/
│  ├─ test_metrics.py
│  ├─ test_data.py
│  ├─ test_live.py           # Provider falso, parseo, fundamentales, snapshot y store
│  ├─ test_pro.py            # Normalización Pro, griegas y eventos corporativos
│  ├─ test_sec.py            # Cliente y parser de EDGAR, sin red
│  ├─ test_accounts.py       # Registro, sesión, alertas y aislamiento entre usuarios
│  ├─ test_api.py
│  ├─ test_static_export.py
│  └─ analytics.test.mjs     # Analítica de cartera con datos sintéticos, sin red
└─ web/
   ├─ index.html             # Shell accesible
   ├─ styles.css             # Sistema visual y responsive
   ├─ manifest.webmanifest   # Manifiesto PWA
   ├─ sw.js                  # Service worker red-primero (nunca cachea /api/)
   ├─ icons/                 # Iconos PNG de la PWA
   ├─ fonts/                 # Instrument Serif + Inter autoalojadas
   ├─ data/                  # Respaldo demo (120 fichas + núcleo)
   ├─ data/live/             # Snapshot real: bootstrap, noticias, manifiesto y 120 fichas
   └─ js/
      ├─ app.js              # Router hash, arranque, copia JSON y notificaciones
      ├─ data.js             # Capa API/JSON estático con fallback live → demo
      ├─ realtime.js         # Sondeo, pausa, cripto y actualización del DOM
      ├─ crypto.js           # WebSocket de Binance con reconexión y fallback
      ├─ store.js            # Watchlist, cartera, alertas locales y copia de seguridad
      ├─ auth.js             # Cuenta opcional dormida; la interfaz ya no la usa
      ├─ analytics.js        # Riesgo, correlación, DCA y rebalanceo con cierres del snapshot
      ├─ charts.js           # Gráficos SVG
      ├─ format.js           # Formato español y etiquetas de procedencia
      ├─ ui.js               # Componentes, diálogos, fuentes, búsqueda y tema
      └─ views/              # 9 vistas
```

## API

| Método | Ruta | Descripción |
| --- | --- | --- |
| GET | `/api/health` | Estado, modo de datos, proveedor y número de activos |
| GET | `/api/status` | Estado detallado: cobertura, antigüedad del snapshot, errores y refresco |
| GET | `/api/sources` | Procedencia, retraso, licencia, notas, símbolos Yahoo y bloque `cryptoRealtime` de Binance |
| GET | `/api/bootstrap` | Datos iniciales: mercado, sectores, pantallas, noticias |
| GET | `/api/quotes?tickers=AAPL,SPX,BTC` | Cotizaciones ligeras con caché de 10 s, estado de sesión y retraso declarado; máximo 30 tickers |
| GET | `/api/assets/{ticker}` | Ficha completa de un activo del universo o ticker Yahoo on-demand, con su capa Pro |
| GET | `/api/assets/{ticker}/options?expiry=` | Cadena de opciones bajo demanda con griegas, IV ATM, put/call OI y max pain; caché de 10 minutos |
| GET | `/api/screener` | Filtros, ordenación, búsqueda y sector sobre el universo live, incluidos los filtros Pro |
| GET | `/api/glossary` | Glosario completo |
| GET | `/api/glossary/{slug}` | Un término |
| GET | `/api/news` | Titulares de Yahoo Finance o briefings editoriales |
| GET | `/api/calendar` | Calendario macro editorial + resultados y dividendos reales del universo |
| GET | `/api/guides` | Guías |
| GET | `/api/guides/{slug}` | Una guía |
| GET | `/api/pro-map` | Mapa de funciones Pro y principios editoriales |
| GET | `/api/search?q=` | Búsqueda de activos y conceptos |
| POST | `/api/refresh` | Regenera el snapshot en segundo plano |
| POST | `/api/auth/register` | Crea una cuenta local y abre sesión |
| POST | `/api/auth/login` | Inicia sesión con correo y contraseña |
| POST | `/api/auth/logout` | Cierra la sesión y borra la cookie |
| GET | `/api/auth/me` | Devuelve el usuario de la sesión o `null` |
| GET | `/api/alerts` | Lista y comprueba las alertas del usuario |
| POST | `/api/alerts` | Crea una alerta de precio |
| DELETE | `/api/alerts/{id}` | Elimina una alerta |
| POST | `/api/alerts/{id}/reset` | Reactiva una alerta ya activada |

Las rutas `/api/auth/*` y `/api/alerts` pertenecen a la API de cuentas dormida: siguen documentadas y testeadas, pero la interfaz actual no las llama. Las alertas que ves en la web son locales.

Ejemplos:

```powershell
curl "http://127.0.0.1:8765/api/screener?pe_max=20&roe_min=15&sort=score&order=desc"
curl "http://127.0.0.1:8765/api/assets/AAPL"
curl "http://127.0.0.1:8765/api/search?q=per"
```

Los filtros del screener aceptan nombres en `snake_case` (`debt_equity_max`, `net_margin_min`, `dividend_yield_min`…) y los traducen a los campos de la ficha. Los valores `None` se colocan al final al ordenar, nunca como ceros.

### Cartera, alertas y copia de seguridad

- **Todo local:** cartera, watchlist y alertas viven en `localStorage` (`meridiano:portfolio`, `meridiano:watchlist`, `meridiano:local-alerts`). La interfaz no pide cuenta ni envía datos personales al servidor.
- **Alertas sin cuenta:** máximo 50, con dirección (por encima o por debajo), precio objetivo y nota de 120 caracteres. Se comprueban con cada tick de cripto y con cada sondeo, aunque estés en otra sección, y también al arrancar con el snapshot.
- **Avisos:** dentro de la app siempre; notificación del navegador si concedes el permiso. Solo funcionan con Meridiano abierto: no hay push ni correo.
- **Copia de seguridad:** «Descargar copia JSON» exporta cartera, watchlist y alertas. «Restaurar copia» reemplaza los datos actuales tras confirmar. Nada sale del navegador.
- **API de cuentas dormida:** `meridiano/accounts.py` y `web/js/auth.js` siguen en el proyecto, con sus tests, pero la interfaz ya no los usa. Si algún día quieres volver a sincronizar alertas entre dispositivos, la base SQLite está lista.

## Datos y metodología

### Fuente, snapshot y procedencia

- **Fuente principal:** Yahoo Finance. Las cotizaciones e históricos usan el endpoint público de gráficos (`/v8/finance/chart`); los fundamentales, estados financieros y noticias usan `yfinance`. **Cripto** añade el WebSocket público de Binance para BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK.
- **Snapshot:** `python scripts/refresh_live.py` descarga el universo completo y escribe `web/data/live/manifest.json`, `bootstrap.json`, `news.json` y una ficha por activo. La API y el frontend estático leen ese snapshot.
- **Procedencia visible:** cada ficha incluye `dataMode` (`live` o `demo`), `source`, `asOf`, `provenance` con proveedor, símbolo Yahoo, retraso, licencia y notas. El badge de la cabecera abre el diálogo de fuentes.
- **Degradación:** si Yahoo falla para un activo, ese activo usa el respaldo simulado y se marca como `demo`; el manifiesto registra el fallo. Si no hay snapshot, toda la app funciona en modo demo y lo declara.
- **Cobertura del snapshot actual:** 120/120 activos live, 0 fallbacks, 200 secciones Pro, 60 eventos corporativos y 34 compañías con 408 formularios SEC. Los símbolos que no coinciden con el ticker interno se documentan en `manifest.json` (por ejemplo, `MSCIW → URTH`, `US10Y → ^TNX`, `VWCE → VWCE.DE`).
- **Tickers fuera del universo:** `GET /api/assets/{ticker}` puede consultar Yahoo on-demand. Es una comodidad, no una garantía de cobertura ni de calidad fundamental.
- **Cotización ligera:** `GET /api/quotes` descarga solo un día de gráfico por símbolo, no cinco años. Usa `chartPreviousClose` para la variación, cachea cada símbolo 10 s y devuelve `asOf`, `marketState` y `delay` para que la interfaz no tenga que fingir precisión.
- **Cripto en tiempo real:** BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK se actualizan por el WebSocket público de Binance. Es el único bloque que puede decir «tiempo real» sin mentir: Binance publica cada operación y no pide clave ni cuenta. La variación mostrada es de 24 h, no de la sesión de Wall Street. Si el socket falla, la interfaz vuelve al sondeo de Yahoo sin romper la página ni inventar un precio.

### Capa Pro gratuita

Meridiano llama «Pro» a la parte de la ficha que en otros portales suele estar detrás de una suscripción. No es una copia de InvestingPro: es un conjunto de datos gratuitos de Yahoo Finance, normalizados, explicados y con la fuente a la vista.

- **Analistas:** consenso (media, mediana, máximo y mínimo), número de analistas, potencial frente al precio, reparto de recomendaciones, estimaciones de BPA e ingresos por periodo y cambios de rating recientes. No se presenta como una recomendación propia.
- **Dividendos:** dividendo de los últimos doce meses (TTM), rentabilidad actual, crecimiento anual compuesto a cinco años, racha de pagos, frecuencia inferida por los intervalos reales, payout, próximas fechas, historial por ejercicio y últimos pagos.
- **Propiedad:** porcentaje institucional y de directivos, porcentaje sobre el free float, número de instituciones, concentración del top 10, mayores accionistas con su cambio y fecha, y operaciones de directivos. Las posiciones 13F llegan con retraso trimestral.
- **Resultados:** próxima fecha, BPA estimado y reportado, sorpresa y últimos trimestres. Las fechas pueden cambiar y Yahoo no siempre publica una estimación.
- **Opciones:** cadena bajo demanda para acciones live. Se descarga al pulsar, no se guarda en el snapshot y se cachea 10 minutos. Incluye vencimientos, calls y puts cercanas al precio, última cotización, bid/ask, volumen, open interest, volatilidad implícita, IV ATM, put/call OI y max pain. Las griegas (delta, gamma, theta, vega y rho) se estiman con Black-Scholes usando una tasa libre de riesgo del 4,5 %, la IV publicada y el tiempo hasta el vencimiento; no modelan dividendos ni cambios de tasa.
- **Screener y calendario:** los filtros de consenso, número de analistas, crecimiento del dividendo, propiedad institucional, beta, RSI y retorno se aplican sobre el universo live. El calendario mezcla 12 eventos macro editoriales con resultados y dividendos reales; cada evento corporativo indica ticker, tipo y fuente.

**Lo que no sustituye:** no hay ProPicks, modelos de IA, transcripciones, estimaciones propias, datos licenciados ni tiempo real garantizado. La actualización automática de la interfaz no cambia la naturaleza de la fuente. La capa Pro cubre una parte del análisis fundamental y de seguimiento, no la operativa ni la profundidad de un terminal profesional.

### Hechos SEC (EDGAR)

- **Qué añade:** una pestaña «SEC» en las fichas de acciones con los últimos formularios oficiales: 10-K (informe anual), 10-Q (trimestral), 8-K (hecho relevante) y Form 4 (operaciones de directivos). Cada fila incluye fecha, tipo, descripción y enlace al documento original en `sec.gov`.
- **Fuente:** `https://www.sec.gov/files/company_tickers.json` para resolver el CIK y `https://data.sec.gov/submissions/CIK##########.json` para los envíos. Es un servicio público y gratuito de la SEC, con User-Agent identificable y pausas entre peticiones.
- **Alcance:** solo se descarga durante el snapshot, no en la consulta on-demand, para no ralentizar la API. Se guardan hasta 12 formularios por compañía y se descartan los envíos sin enlace oficial.
- **Degradación:** si la SEC no responde o el ticker no tiene CIK, la ficha sigue funcionando sin la pestaña SEC. El manifiesto declara cuántas compañías y formularios se obtuvieron.
- **Límites:** la SEC publica con su propio calendario; un 10-K puede tardar días en aparecer. Meridiano no interpreta ni resume el documento: enlaza la fuente para que puedas leerlo.

### Cálculos

- **Universo:** 50 acciones, 12 índices, 19 ETFs, 8 cripto, 11 divisas, 11 materias primas y 9 bonos (120 activos).
- **Series:** cinco años de cierres diarios reales cuando la fuente los devuelve; el modo demo genera 1.305 sesiones con un modelo de un factor y semilla determinista por ticker.
- **Riesgo:** volatilidad anualizada, máxima caída, Sharpe, Sortino, VaR 95 %, RSI, medias de 50 y 200 sesiones, beta y correlación. En modo live, beta y correlación se calculan alineando la serie del activo con la del S&P 500.
- **Valoración:** DCF a 5 años con valor terminal, múltiplo de beneficios y descuento de dividendos (Gordon-Shapiro). El valor razonable es una media ponderada, no una predicción. Los múltiplos sectoriales se calculan con las empresas live del mismo sector.
- **Salud financiera:** puntuación 0-100 con pilares de rentabilidad, solidez, crecimiento y riesgo. Los bancos usan un conjunto de métricas adaptado.
- **Estados financieros:** magnitudes monetarias en **millones** de la divisa del activo; el BPA y los ratios no se escalan. Se muestran hasta cuatro ejercicios reportados.
- **Screener:** filtros numéricos con alias, ordenación estable y exportación CSV en el cliente, aplicados sobre el universo live disponible.
- **Analítica de cartera:** usa los cierres diarios del snapshot y los pesos actuales. La serie de la cartera es un índice base 100 con pesos constantes, alineado por fecha y con arrastre del último cierre cuando un mercado está cerrado. Sharpe y Sortino usan una tasa libre de riesgo tomada del bono a 3 meses (4 % si no está disponible). Beta y correlación se calculan contra el S&P 500. El rebalanceo propone pesos iguales y no ejecuta órdenes. El DCA compra el primer día de cada mes y calcula la TIR mensual por bisección. No incluye dividendos, comisiones, impuestos, inflación ni cambios de divisa; los valores de la cartera se asumen en USD.

Las fórmulas y su interpretación están en el glosario y en los paneles «i» de cada métrica. El objetivo es que puedas replicar el cálculo, no que aceptes un número.

### Límites de la fuente

Yahoo Finance es una fuente **gratuita, no oficial y con retraso**. La interfaz puede consultarla cada 15-30 segundos, pero eso no crea un feed en tiempo real: Yahoo no garantiza la frescura, puede devolver huecos o metadatos incoherentes y no está licenciada para redistribución comercial ni para operar. Meridiano calcula el cierre previo a partir de la serie cuando el metadato de Yahoo no es plausible, pero no puede convertir una fuente no oficial en un feed profesional. **La excepción es cripto:** el WebSocket público de Binance sí entrega ticks en tiempo real para BTC, ETH, SOL, XRP, ADA, DOGE, AVAX y LINK, sin cuenta ni clave; aun así, es una fuente no licenciada y puede bloquearse por red o país. El calendario macro sigue siendo **editorial** porque no hay un proveedor gratuito fiable de agenda en tiempo real.

## Accesibilidad y rendimiento

- HTML semántico, un solo `h1` por vista, landmarks y skip link funcional.
- Diálogos nativos con foco atrapado, cierre con `Esc` y retorno del foco.
- Pestañas con roles ARIA y navegación por flechas.
- Tablas desplazables con `tabindex="0"`, `role="region"` y etiqueta.
- Contraste AA en tema claro y oscuro; axe-core sin violaciones en las rutas principales.
- `prefers-reduced-motion`: animaciones y scroll suave desactivados.
- Fuentes autoalojadas con `font-display: swap`, sin peticiones a terceros.
- Gráficos SVG sin librerías; JS modular sin bundler.
- Cartera, watchlist, alertas y preferencias en `localStorage` (`meridiano:watchlist`, `meridiano:portfolio`, `meridiano:local-alerts`, `meridiano:theme`, `meridiano:explain`, `meridiano:auto-refresh`). Nada de eso viaja al servidor.
- PWA instalable con manifiesto, iconos y service worker red-primero. El service worker cachea el shell y los JSON, nunca `/api/`, para no reutilizar cotizaciones viejas ni sesiones.

## Límites conocidos

- **Datos con retraso:** Yahoo Finance no es un proveedor licenciado ni garantiza tiempo real. La latencia habitual es de 15-20 minutos y puede variar por mercado. El sondeo cada 15-30 s acerca la interfaz a la fuente, pero no elimina ese retraso.
- **Datos Pro de Yahoo, no licenciados:** el consenso y las estimaciones pueden llegar incompletos, desactualizados o con menos analistas de los que muestra un terminal de pago. Las opciones solo están disponibles para acciones live y se descargan bajo demanda; las griegas son una aproximación con Black-Scholes y no modelan dividendos. No hay transcripciones, futuros avanzados ni históricos ajustados con garantía.
- **Sin ejecución:** no se envían órdenes ni se conecta a brókers. La cartera es un laboratorio local.
- **Sin cuentas en la interfaz:** no hay registro, verificación de correo, recuperación de contraseña ni sincronización en la nube. La API de cuentas sigue dormida y sus tests se mantienen, pero la web no la usa.
- **Cobertura acotada:** 120 activos en el universo principal. La consulta on-demand depende de lo que Yahoo devuelva.
- **Bonos sin Reino Unido ni Japón:** Yahoo no publica series de rendimiento para UK10Y y JP10Y en el endpoint de gráficos. Para mantener 9 bonos se usan el BTP italiano (`MIT10.AS`) y la OAT francesa (`MFR10.AS`), ambos con histórico disponible. Si Yahoo expone esos rendimientos, se pueden añadir sin cambiar la estructura.
- **Calendario mixto:** los 12 eventos macro son editoriales y no un feed en tiempo real; los resultados y dividendos vienen de Yahoo, pueden cambiar de fecha y dependen de que la fuente los publique.
- **Alertas sin push:** las alertas se comprueban con Meridiano abierto, con cada tick de cripto o sondeo. No hay correo, notificación push ni vigilancia en segundo plano; la notificación del navegador requiere permiso y la pestaña abierta.
- **Noticias de terceros:** los titulares reales se muestran con enlace a la fuente y sin traducción automática. Meridiano no los valida ni los reescribe.
- **TER y datos de ETFs:** Yahoo no siempre publica el TER; cuando falta, se muestra como no disponible en lugar de inventarlo.
- **No es asesoramiento financiero:** el proyecto no recomienda comprar ni vender.
- No se usan datos, marcas, diseños ni textos propietarios de Investing.com. Las referencias a Yahoo e Investing.com son nominativas.

## Tests

```powershell
python -m unittest discover -s tests -v
node --test tests/analytics.test.mjs
cd ../portfolio-2026; npm run test:worker
```

Cubren formato español, series deterministas, métricas de riesgo, valoración, salud financiera, contrato del universo, filtros y ordenación del screener, glosario, endpoints, exportación estática, resolución de imports del frontend, la capa live (parseo de Yahoo, cierre previo coherente, fundamentales en millones, fichas con procedencia, snapshot completo y degradación de `LiveStore`), las cotizaciones ligeras (cierre previo, sesión abierta/cerrada/pre, cripto, bonos, lotes y errores por ticker), el bloque `cryptoRealtime` de `/api/sources`, la capa Pro (normalización de consenso, dividendos, propiedad, resultados, opciones y griegas, y conversión de eventos corporativos), los formularios SEC (resolución de CIK, parser de envíos, enlaces oficiales y degradación sin red) y las cuentas locales: registro, login, logout, hash de contraseña, aislamiento entre usuarios, límite de alertas, activación por precio, reactivación y borrado. Los tests live usan un proveedor falso y los de cuentas una base SQLite temporal; ninguno necesita red. Hay 109 tests de Python.

Las pruebas del Worker cubren el parser de Yahoo: cotización normal, cierre previo inválido, bonos, cripto, estados de sesión, errores descriptivos y ausencia de `regularMarketTime`. Las de analítica cubren Pearson, construcción de la serie de cartera, ausencia de look-ahead, métricas de riesgo, simetría de la matriz de correlación, DCA y rebalanceo. Son 10 + 7 pruebas adicionales, también sin red.

## Licencia y aviso

Proyecto educativo sin ánimo de lucro. Las marcas citadas pertenecen a sus titulares. Si reutilizas el código, mantén el aviso de procedencia y no lo presentes como servicio de inversión real. Los datos de Yahoo Finance están sujetos a sus propios términos de uso; no redistribuyas el snapshot con fines comerciales.
