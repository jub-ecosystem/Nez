sdk-deployer
=============

Contenido mínimo para ejecutar la aplicación web (Flask) incluida en este repositorio.

Cómo usar
1. Crear y activar un virtualenv (recomendado):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

2. Iniciar la aplicación (modo dev):

```powershell
python webapp.py
```

3. Alternativa: iniciar detached (genera logs/bg.pid):

```powershell
python background_launcher.py webapp.py
```

Archivos incluidos
- webapp.py
- sdk.py
- background_launcher.py
- scripts/run_background.ps1
- templates/index.html
- templates/project.html
- requirements.txt

Notas
- La carpeta `logs/` será creada en el directorio actual por `background_launcher.py` cuando se inicie en modo detached.
- Si usas `python webapp.py` en desarrollo, verás la app en http://127.0.0.1:8080
- Este paquete no incluye un virtualenv ni Docker; instálalos en la máquina destino si los necesitas.
