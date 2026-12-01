# Guía de instalación y ejecución

Guía paso a paso para clonar, instalar, verificar y usar el **Web Scraper de Inmuebles** (Venezuela, Argentina y Brasil) en Windows, Linux o macOS.

> **Repositorio:** [https://github.com/jvillegas1/WebScraperTutorial](https://github.com/jvillegas1/WebScraperTutorial)

---

## 1. Qué vas a instalar

| Componente | Función |
|------------|---------|
| **CLI** (`scraper/main.py`) | Scraping, estadísticas, scheduler, alertas |
| **SQLite** | `scraper/data/inmuebles.db` |
| **Dashboard Streamlit** | `run_dashboard.py` → http://localhost:8501 |
| **Playwright** | Navegador headless para portales con JavaScript o anti-bot |

Regiones disponibles:

| Región | ID CLI | Portales (aprox.) | Alcance |
|--------|--------|-------------------|---------|
| Venezuela | `venezuela` | 7 | Nacional (24 estados) |
| Argentina | `argentina` | 10 | Nacional + CABA/GBA |
| Brasil | `brasil` | 5 | 5 ciudades prioritarias |

---

## 2. Requisitos del sistema

| Requisito | Detalle |
|-----------|---------|
| **Python** | 3.11 o superior (`python --version`) |
| **pip** | Incluido con Python |
| **Git** | Para clonar (opcional si descargas ZIP) |
| **Internet** | Scraping y descarga de dependencias |
| **Disco** | ~500 MB (venv + Playwright Chromium) |
| **RAM** | 4 GB mínimo; 8 GB recomendado con Playwright y dashboard |
| **Windows (opcional)** | Microsoft Edge instalado — usado por Zonaprop (AR) y algunos portales BR |

### Comprobar Python

```powershell
# Windows (PowerShell)
python --version
py -3.11 --version
```

```bash
# Linux / macOS
python3 --version
```

Si `python` no existe, instala Python desde [python.org](https://www.python.org/downloads/) marcando **“Add Python to PATH”** en Windows.

---

## 3. Obtener el código

### Opción A — Clonar con Git

```powershell
cd C:\Users\TU_USUARIO\Webserv
git clone https://github.com/jvillegas1/WebScraperTutorial.git Web-scraper-Data
cd Web-scraper-Data
```

```bash
cd ~/proyectos
git clone https://github.com/jvillegas1/WebScraperTutorial.git Web-scraper-Data
cd Web-scraper-Data
```

### Opción B — Actualizar copia existente

```bash
git pull origin main
```

### Opción C — ZIP

Descarga el ZIP desde GitHub, descomprímelo y abre esa carpeta en la terminal o en Cursor.

**Importante:** ejecuta todos los comandos desde la **raíz del proyecto** (donde están `run_dashboard.py` y la carpeta `scraper/`).

---

## 4. Entorno virtual (recomendado)

Aisla las dependencias del resto del sistema.

### Windows (PowerShell)

```powershell
cd C:\Users\TU_USUARIO\Webserv\Web-scraper-Data
python -m venv venv
.\venv\Scripts\Activate.ps1
```

Si PowerShell bloquea scripts:

```powershell
Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.\venv\Scripts\Activate.ps1
```

Alternativa con **CMD**:

```cmd
venv\Scripts\activate.bat
```

### Linux / macOS

```bash
python3 -m venv venv
source venv/bin/activate
```

Deberías ver `(venv)` al inicio del prompt.

---

## 5. Instalar dependencias

Con el entorno virtual activo:

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

### Dashboard (no están en `requirements.txt`)

```bash
pip install streamlit pandas plotly sqlalchemy
```

### Playwright (obligatorio para varios portales)

```bash
playwright install chromium
```

**Linux** (si Chromium falla por librerías del sistema):

```bash
playwright install chromium --with-deps
```

**Zonaprop (Argentina) y portales Brasil** pueden usar **Edge** (`zonaprop_browser_channel: msedge` / `br_browser_channel: msedge` en `scraper/regions.py`). En Windows, Edge suele venir instalado; Playwright lo usa con:

```bash
playwright install msedge
```

---

## 6. Variables de entorno (opcional)

Copia la plantilla:

```powershell
# Windows
copy scraper\env_example.txt .env
```

```bash
# Linux / macOS
cp scraper/env_example.txt .env
```

También puedes colocar `.env` dentro de `scraper/`.

**Mínimo (sin alertas):**

```env
DEBUG=false
EMAIL_ENABLED=false
TELEGRAM_ENABLED=false
```

**Email (Gmail con contraseña de aplicación):**

```env
EMAIL_ENABLED=true
SMTP_SERVER=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=tu_email@gmail.com
SMTP_PASSWORD=contraseña_de_aplicacion
FROM_EMAIL=tu_email@gmail.com
TO_EMAILS=destinatario@email.com
```

**Telegram:**

```env
TELEGRAM_ENABLED=true
TELEGRAM_BOT_TOKEN=token_de_botfather
TELEGRAM_CHAT_IDS=tu_chat_id
```

---

## 7. Verificación inicial

Desde la raíz del proyecto, con `venv` activo:

```bash
python scraper/main.py --help
python scraper/main.py version
```

Probar conectividad a portales (no descarga listados completos):

```bash
python scraper/main.py test-connections --region venezuela
python scraper/main.py test-connections --region argentina
python scraper/main.py test-connections --region brasil
```

Prueba específica **Brasil** (HTTP vs Playwright):

```bash
python scripts/brazil_portal_probe.py
```

La primera vez se crea `scraper/data/inmuebles.db` y la carpeta `scraper/logs/`.

---

## 8. Ejecutar el scraper

Los datos se guardan en **`scraper/data/inmuebles.db`**. Hasta la primera ejecución, el dashboard mostrará las regiones vacías.

### Venezuela (todos los portales activos)

```bash
python scraper/main.py run --region venezuela
```

Un solo portal:

```bash
python scraper/main.py run --region venezuela --source mercadolibre
python scraper/main.py run --region venezuela --source olx
```

Portales: `mercadolibre`, `tuinmueble`, `infocasas`, `olx`, `rentahouse`, `remax` (y `corotos` si está activo en `regions.py`).

### Argentina

```bash
python scraper/main.py run --region argentina
```

```bash
python scraper/main.py run --region argentina --source zonaprop
python scraper/main.py run --region argentina --source mercadolibre
```

Portales: `mercadolibre`, `zonaprop`, `argenprop`, `properati`, `toctoc`, `buscainmueble`, `lamudi`, `clarin`, `remax`, `century21`.

**Zonaprop:** por defecto puede usar Playwright + Edge y rutas extra CABA/GBA; revisa `scraper/regions.py` (`zonaprop_scrape_scope`, `zonaprop_headless`).

### Brasil

```bash
python scraper/main.py run --region brasil
```

```bash
python scraper/main.py run --region brasil --source chavesnamao
```

Portales: `chavesnamao` (HTTP), `zapimoveis`, `vivareal`, `quintoandar`, `imovelweb` (Playwright).

Ciudades: Rio de Janeiro, Arraial do Cabo, Búzios, Cabo Frio, Florianópolis.

### Operación y modo debug

```bash
# Solo venta o solo alquiler
python scraper/main.py run --region argentina --operation venta
python scraper/main.py run --region argentina --operation alquiler

# Logs más verbosos en consola
python scraper/main.py --debug run --region argentina --source mercadolibre
```

### Tiempo estimado

| Región | Duración aproximada |
|--------|---------------------|
| Venezuela | 30–90 min (scope nacional) |
| Argentina | 45–120 min |
| Brasil | 20–60 min (5 ciudades × 5 portales) |

Depende de red, bloqueos y `max_pages_per_location` en `scraper/regions.py`.

---

## 9. Consultas por terminal

```bash
python scraper/main.py stats
python scraper/main.py stats --region brasil

python scraper/main.py opportunities
python scraper/main.py opportunities --region argentina

python scraper/main.py logs

python scraper/main.py test-alerts
```

---

## 10. Dashboard web

Desde la raíz:

```bash
python run_dashboard.py
```

Abre en el navegador: **http://localhost:8501**

| Pestaña | Contenido |
|---------|-----------|
| Venezuela / Argentina / **Brasil** | Tier independiente por país |
| Dashboard | Métricas y gráficos |
| Propiedades | Listado paginado (25 por página) y filtros |
| Oportunidades | Reglas de detección |
| Sistema | Portales activos y botón **Refrescar** |

Si cambiaste datos con el CLI, usa **Refrescar** en Sistema o recarga la página.

**Puerto ocupado:**

```bash
python -m streamlit run scraper/dashboard.py --server.port 8502
```

---

## 11. Scheduler (scraping automático)

Ejecuta scraping periódico y detección de oportunidades en segundo plano:

```bash
python scraper/main.py scheduler
```

| Job | Frecuencia (por defecto) |
|-----|--------------------------|
| Venezuela | Cada 6 h |
| Argentina | Cada 3 h |
| Brasil | Cada 4 h |
| Oportunidades | Configurable en `regions.py` |

Detener con `Ctrl + C`.

---

## 12. Flujo recomendado (primera vez)

```powershell
# 1. Ir al proyecto y activar venv
cd Web-scraper-Data
.\venv\Scripts\Activate.ps1

# 2. Dependencias
pip install -r requirements.txt
pip install streamlit pandas plotly sqlalchemy
playwright install chromium

# 3. (Opcional) .env
copy scraper\env_example.txt .env

# 4. Verificar
python scraper/main.py version
python scraper/main.py test-connections --region venezuela

# 5. Cargar una muestra rápida
python scraper/main.py run --region brasil --source chavesnamao
python scraper/main.py run --region argentina --source mercadolibre

# 6. Ver resultados
python scraper/main.py stats
python run_dashboard.py
```

---

## 13. Configuración principal

| Archivo | Qué controla |
|---------|--------------|
| `scraper/regions.py` | Portales activos, URLs, delays, oportunidades, Playwright |
| `scraper/config.py` | Rutas DB, alertas, logging global |
| `scraper/geo/` | Estados, provincias, barrios, ciudades BR |

Desactivar un portal sin borrar código:

```python
"active_sources": {
    "zonaprop": False,
}
```

en el bloque de la región correspondiente en `scraper/regions.py`.

---

## 14. Solución de problemas

### `ModuleNotFoundError: No module named 'scraper'`

Ejecuta desde la **raíz** del proyecto, no desde `scraper/`:

```bash
cd Web-scraper-Data
python scraper/main.py version
```

O define `PYTHONPATH` (como hace `run_dashboard.py`):

```powershell
$env:PYTHONPATH = (Get-Location).Path
```

### `playwright install` / navegador no encontrado

```bash
playwright install chromium
playwright install msedge
```

### MercadoLibre Venezuela: `mercadolibre_blocked`

MercadoLibre VE suele exigir IP local o sesión de navegador. Argentina usa HTTP contra `inmuebles.mercadolibre.com.ar`.

### Zonaprop: 0 resultados

Prueba `zonaprop_headless: False` y `zonaprop_browser_channel: "msedge"` en `regions.py`. Ejecuta en máquina con Edge instalado.

### Brasil ImovelWeb vacío

ImovelWeb suele devolver la pantalla **Cloudflare** (`Um momento…`) antes del listado. El scraper detecta esto (`imovelweb_cloudflare_blocked`) y captura listados vía `bsre.imovelweb.com.br/v3/postings` cuando el navegador pasa el reto (igual estrategia que Zonaprop).

1. Deja `br_headless: False` y `br_browser_channel: "msedge"` en `scraper/regions.py` (Brasil).
2. Por defecto ya usa perfil persistente `data/playwright-imovelweb-edge`. La **primera** ejecución: deja `br_headless: False`, abre el scrape y completa Turnstile en la ventana de Edge; las siguientes suelen reutilizar `cf_clearance`.

3. Si Edge “real” ya pasa ImovelWeb, lanza Edge con depuración remota y apunta el scraper:

   ```text
   msedge --remote-debugging-port=9222
   ```

   En `scraping` de Brasil: `"br_cdp_endpoint": "http://127.0.0.1:9222"`.

4. Diagnóstico: `python scripts/brazil_portal_probe.py` y `python scripts/imovelweb_probe.py`.

### `no such column: region`

Base antigua; inicializa o migra:

```bash
python scraper/main.py stats
```

### Dashboard sin datos

Ejecuta scrape para esa región y **Refrescar** en el dashboard.

### Logs

Revisa `scraper/logs/scraper.log` y ejecuta con `--debug` para más detalle en consola.

---

## 15. Referencia rápida

| Acción | Comando |
|--------|---------|
| Scrapear VE | `python scraper/main.py run --region venezuela` |
| Scrapear AR | `python scraper/main.py run --region argentina` |
| Scrapear BR | `python scraper/main.py run --region brasil` |
| Un portal | `python scraper/main.py run --region brasil --source chavesnamao` |
| Estadísticas | `python scraper/main.py stats --region brasil` |
| Scheduler | `python scraper/main.py scheduler` |
| Dashboard | `python run_dashboard.py` |
| Probar BR | `python scripts/brazil_portal_probe.py` |

---

## 16. Estructura de carpetas (resumen)

```
Web-scraper-Data/
├── INSTALL.md              ← esta guía
├── README.md               ← visión general del proyecto
├── run_dashboard.py
├── requirements.txt
├── scripts/
│   └── brazil_portal_probe.py
└── scraper/
    ├── main.py
    ├── regions.py
    ├── dashboard.py
    ├── data/inmuebles.db
    ├── sources/
    │   ├── argentina/
    │   └── brasil/
    └── logs/scraper.log
```

---

## 17. Próximos países

El proyecto se amplía por **tier** (`scraper/regions.py` + scrapers en `scraper/sources/`). Si agregas más países, repite el patrón: región → geo → URL builders → registro en `sources/__init__.py` → pestaña en `dashboard.py`.