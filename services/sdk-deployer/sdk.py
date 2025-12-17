from __future__ import annotations
import os
from typing import List, Dict, Optional, Union, Any
import shlex
import subprocess

# ----------------------------
# Función interna de formateo
# ----------------------------
def _format_config(element_type: str, data: Dict[str, Any]) -> str:
	"""Convierte un diccionario en texto de configuración."""
	lines = [f"[{element_type}]"]
	for key, value in data.items():
		if not value:
			continue
		if isinstance(value, list):
			lines.append(f"{key}={' '.join(map(str, value))}")
		else:
			lines.append(f"{key}={value}")
	lines.append("[END]")
	return "\n".join(lines)


# ----------------------------
# Clase: Single
# ----------------------------
class Single:
	"""Representa un bloque básico (BB) dentro del sistema."""

	def __init__(
		self,
		name: str,
		image: str,
		command: str = "",
		inputs: Optional[List[str]] = None,
		outputs: Optional[List[str]] = None,
		ports: Optional[List[str]] = None,
	) -> None:
		self.name: str = name
		self.image: str = image
		self.command: str = command
		self.inputs: List[str] = inputs or []
		self.outputs: List[str] = outputs or []
		self.ports: List[str] = ports or []

	def to_config(self) -> str:
		"""Genera la sección de configuración del componente Single."""
		data = {
			"name": self.name,
			"image": self.image,
			"command": self.command,
			"source": self.inputs,
			"sink": self.outputs,
			"port": self.ports,
		}
		return _format_config("BB", data)


# ----------------------------
# Clase: Pattern
# ----------------------------
class Pattern:
	"""Representa un patrón de procesamiento distribuido."""

	def __init__(
		self,
		name: str,
		task: str,
		pattern: str,
		workers: int,
		loadbalancer: str,
		lbmode: str,
		inputs: Optional[List[str]] = None,
		outputs: Optional[List[str]] = None,
	) -> None:
		self.name: str = name
		self.task: str = task
		self.pattern: str = pattern
		self.workers: int = workers
		self.loadbalancer: str = loadbalancer
		self.lbmode: str = lbmode
		self.inputs: List[str] = inputs or []
		self.outputs: List[str] = outputs or []

	def to_config(self) -> str:
		"""Genera la sección de configuración del Pattern."""
		data = {
			"name": self.name,
			"task": self.task,
			"pattern": self.pattern,
			"workers": self.workers,
			"loadbalancer": f"{self.loadbalancer}:{self.lbmode}",
			"source": self.inputs,
			"sink": self.outputs,
		}
		return _format_config("PATTERN", data)


# ----------------------------
# Clase: Stage
# ----------------------------
class Stage:
	"""Representa una etapa dentro de un flujo de trabajo."""

	def __init__(
		self, 
		name: str, 
		transformations: List[str], 
		inputs: Optional[List[str]] = None, 
		outputs: Optional[List[str]] = None
	) -> None:
		self.name: str = name
		self.transformations: List[str] = transformations
		self.inputs: List[str] = inputs or []
		self.outputs: List[str] = outputs or []

	def to_config(self) -> str:
		"""Genera la sección de configuración del Stage."""
		data = {
			"name": self.name,
			"source": self.inputs,
			"sink": self.outputs,
			"transformation": self.transformations,
		}
		return _format_config("STAGE", data)


# ----------------------------
# Clase: Workflow
# ----------------------------
class Workflow:
	"""Representa un flujo de trabajo (workflow) compuesto de etapas."""

	def __init__(
		self,
		name: str,
		stages: List[str],
		inputs: Optional[List[str]] = None,
		outputs: Optional[List[str]] = None,
		catalogs: Optional[List[Dict[str, Union[str, int]]]] = None,
	) -> None:
		self.name: str = name
		self.stages: List[str] = stages
		self.inputs: List[str] = inputs or []
		self.outputs: List[str] = outputs or []
		self.catalogs: List[Dict[str, Union[str, int]]] = catalogs or []

	def to_config(self) -> str:
		"""Genera la sección de configuración del Workflow."""
		catalogs_str = " ".join(
			f"{cat['name']}:{cat['id']}" for cat in self.catalogs
		)
		data = {
			"name": self.name,
			"stages": self.stages,
			"source": self.inputs,
			"sink": self.outputs,
			"catalogs": catalogs_str,
		}
		return _format_config("WORKFLOW", data)


# ----------------------------
# Clase: NFR
# ----------------------------
class NFR:
	"""Representa un Non-Functional Requirement block."""

	def __init__(self, name: str) -> None:
		self.name: str = name

	def to_config(self) -> str:
		data = {"name": self.name}
		return _format_config("NFR", data)


# ----------------------------
# Generar archivo de configuración
# ----------------------------
def generate_config(
	elements: List[Union[Single, Pattern, Stage, Workflow]],
	filename: str = "workflow.cfg",
) -> Dict[str, Any]:
	"""Genera el archivo de configuración final dentro de casos_uso/cfg-files."""
	try:
		# Si filename contiene un directorio, tratarlo como ruta completa y crear padres
		if os.path.dirname(filename):
			file_path = filename
			parent = os.path.dirname(file_path)
			if parent:
				os.makedirs(parent, exist_ok=True)
		else:
			# crear carpeta por defecto si no existe
			cfg_dir = os.path.join("casos_uso", "cfg-files")
			os.makedirs(cfg_dir, exist_ok=True)
			file_path = os.path.join(cfg_dir, filename)
		config_content = "\n\n".join(element.to_config() for element in elements)

		with open(file_path, "w", encoding="utf-8") as file:
			file.write(config_content)

		return {
			"status": "success",
			"message": f"Archivo de configuración generado en: {file_path}"
		}
	except Exception as e:
		return {"status": "error", "message": f"Error al generar el archivo: {e}"}


# ----------------------------
# Generar comandos Docker
# ----------------------------
def generate_docker_commands(config_file_path: Optional[str] = None) -> List[List[str]]:
	"""
	Lee un archivo .cfg y genera los comandos Docker necesarios.
	Por defecto busca en casos_uso/cfg-files/workflow.cfg
	"""
	commands: List[List[str]] = []
	try:
		# if no path provided, use default location
		if not config_file_path:
			config_file_path = os.path.join("casos_uso", "cfg-files", "workflow.cfg")

		# try opening the given path, if fails try inside casos_uso/cfg-files
		tried_paths = [config_file_path]
		try:
			with open(config_file_path, "r", encoding="utf-8") as file:
				content = file.read()
		except FileNotFoundError:
			alt_path = os.path.join("casos_uso", "cfg-files", os.path.basename(config_file_path))
			tried_paths.append(alt_path)
			with open(alt_path, "r", encoding="utf-8") as file:
				content = file.read()

		blocks = content.split("[BB]")
		for block in blocks:
			if not block.strip():
				continue
            
			lines = block.strip().split('\n')
			data = {}
			for line in lines:
				if "=" in line:
					key, value = line.split("=", 1)
					data[key.strip()] = value.strip()
            
			# if image exists, always create a docker run command; append command parts if present
			if "image" in data:
				image = data.get("image")
				cmd_part = data.get("command", "")
				# build argument list
				args_list = ["docker", "run", "-d", image]
				if cmd_part:
					try:
						extra_parts = shlex.split(cmd_part)
					except Exception:
						extra_parts = cmd_part.split()
					args_list.extend(extra_parts)
				commands.append(args_list)

	except FileNotFoundError:
		print(f"❌ No se encontró el archivo de configuración en {config_file_path}")
	except Exception as e:
		print(f"❌ Error generando comandos Docker: {e}")
        
	return commands


# ----------------------------
# Ejecutar comandos Docker
# ----------------------------
def run_docker_commands(commands: List[List[str]]) -> None:
	"""
	Ejecuta una lista de comandos Docker y muestra los resultados.
	"""
	if not commands:
		print("⚠️  No hay comandos Docker para ejecutar.")
		return

	for i, args_list in enumerate(commands, start=1):
		display_cmd = " ".join(shlex.quote(part) for part in args_list)
		print(f"\n▶️  Ejecutando contenedor {i}: {display_cmd}")
		try:
			proc = subprocess.run(args_list, check=False)
			if proc.returncode == 0:
				print("✅ Contenedor ejecutado correctamente.")
			else:
				print(f"❌ Error al ejecutar el contenedor (código {proc.returncode}).")
		except FileNotFoundError:
			print(f"❌ docker no está disponible en el sistema PATH; comando: {display_cmd}")
		except Exception as e:
			print(f"❌ Error ejecutando comando: {e}")

	print("\n🚀 Todos los comandos Docker han sido procesados.")