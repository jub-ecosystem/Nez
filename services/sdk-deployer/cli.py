import argparse
import json
import os
import tempfile
from sdk import Single, Pattern, Stage, Workflow, generate_config, generate_docker_commands, run_docker_commands
STATE_FILE = ".puzzlemesh_cli_state.json"
CURRENT_PROJECT_FILE = ".puzzlemesh_current_project"
PROJECTS_DIR = "projects"
CURRENT_CONFIG_FILE = ".puzzlemesh_current_config"


def get_current_project():
    try:
        with open(CURRENT_PROJECT_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def set_current_project(name: str):
    with open(CURRENT_PROJECT_FILE, "w", encoding="utf-8") as f:
        f.write(name)


def get_current_config():
    try:
        with open(CURRENT_CONFIG_FILE, "r", encoding="utf-8") as f:
            return f.read().strip()
    except FileNotFoundError:
        return None


def set_current_config(path: str):
    # store absolute path for robustness
    abs_path = os.path.abspath(path)
    with open(CURRENT_CONFIG_FILE, "w", encoding="utf-8") as f:
        f.write(abs_path)


def clear_current_config():
    try:
        os.remove(CURRENT_CONFIG_FILE)
    except FileNotFoundError:
        pass

def project_state_path(project: str) -> str:
    return os.path.join(PROJECTS_DIR, project, "state.json")


def read_state(project: str | None = None):
    """Read state for the given project or the current project if None."""
    if project is None:
        project = get_current_project()
    if not project:
        # fallback to global state file
        path = STATE_FILE
    else:
        path = project_state_path(project)
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        return []

def write_state(data, project: str | None = None):
    if project is None:
        project = get_current_project()
    if not project:
        path = STATE_FILE
        os.makedirs(os.path.dirname(path) or '.', exist_ok=True)
    else:
        # ensure project dir exists
        os.makedirs(os.path.join(PROJECTS_DIR, project), exist_ok=True)
        path = project_state_path(project)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

def main():
    parser = argparse.ArgumentParser(description="CLI para generar y ejecutar flujos de PuzzleMesh.")
    # usar un nombre distinto a 'command' para evitar conflicto con la opción --command
    subparsers = parser.add_subparsers(dest="subcommand", help="Comandos disponibles", required=True)

    # --- Comando 'single' ---
    parser_single = subparsers.add_parser("single", help="Añadir un componente Single.")
    parser_single.add_argument("--name", required=True)
    parser_single.add_argument("--image", required=True)
    parser_single.add_argument("--command", default="")
    parser_single.add_argument("--inputs", nargs='*')
    parser_single.add_argument("--outputs", nargs='*')
    parser_single.add_argument("--ports", nargs='*')

    # --- Comando 'pattern' ---
    parser_pattern = subparsers.add_parser("pattern", help="Añadir un componente Pattern.")
    parser_pattern.add_argument("--name", required=True)
    parser_pattern.add_argument("--task", required=True)
    parser_pattern.add_argument("--pattern", required=True)
    parser_pattern.add_argument("--workers", type=int, required=True)
    parser_pattern.add_argument("--loadbalancer", required=True)
    parser_pattern.add_argument("--lbmode", required=True)
    parser_pattern.add_argument("--inputs", nargs='*')
    parser_pattern.add_argument("--outputs", nargs='*')

    # --- Comando 'stage' ---
    parser_stage = subparsers.add_parser("stage", help="Añadir un componente Stage.")
    parser_stage.add_argument("--name", required=True)
    parser_stage.add_argument("--transformations", nargs='*', required=True)
    parser_stage.add_argument("--inputs", nargs='*')
    parser_stage.add_argument("--outputs", nargs='*')

    # --- Comando 'workflow' ---
    parser_workflow = subparsers.add_parser("workflow", help="Añadir un componente Workflow.")
    parser_workflow.add_argument("--name", required=True)
    parser_workflow.add_argument("--stages", nargs='*', required=True)
    parser_workflow.add_argument("--inputs", nargs='*')
    parser_workflow.add_argument("--outputs", nargs='*')
    parser_workflow.add_argument("--catalogs", nargs='*', help="Lista de catálogos en formato name:id.")

    # --- Comando 'nfr' ---
    parser_nfr = subparsers.add_parser("nfr", help="Añadir un bloque NFR.")
    parser_nfr.add_argument("--name", required=True)

    # --- Comando 'generate' ---
    parser_generate = subparsers.add_parser("generate", help="Generar archivo y ejecutar contenedores.")
    parser_generate.add_argument("--output", default="workflow.cfg")

    # --- Comando 'project' ---
    parser_project = subparsers.add_parser("project", help="Administrar proyectos (create/select/list).")
    project_sub = parser_project.add_subparsers(dest="project_cmd", required=True)
    p_create = project_sub.add_parser("create", help="Crear un nuevo proyecto.")
    p_create.add_argument("name", help="Nombre del proyecto")
    p_select = project_sub.add_parser("select", help="Seleccionar un proyecto existente.")
    p_select.add_argument("name", help="Nombre del proyecto")
    project_sub.add_parser("list", help="Listar proyectos (detecta archivos .*_state.json)")

    # --- Comando 'config' ---
    parser_config = subparsers.add_parser("config", help="Seleccionar archivo de configuración para operaciones posteriores.")
    cfg_sub = parser_config.add_subparsers(dest="config_cmd", required=True)
    c_select = cfg_sub.add_parser("select", help="Seleccionar un archivo .cfg")
    c_select.add_argument("path", help="Ruta al archivo .cfg a seleccionar")
    cfg_sub.add_parser("clear", help="Limpiar selección de configuración actual")
    cfg_sub.add_parser("show", help="Mostrar la configuración seleccionada actualmente")

    # --- Comando 'run' ---
    parser_run = subparsers.add_parser("run", help="Desplegar/ejecutar una configuración generada.")
    parser_run.add_argument("--config", help="Ruta al archivo .cfg generado. Si no se especifica, busca en el proyecto actual.")
    parser_run.add_argument("--input-path", help="Ruta en el host para montar como @I en el contenedor.")
    parser_run.add_argument("--output-path", help="Ruta en el host para montar como @D en el contenedor.")
    parser_run.add_argument("--dry-run", action="store_true", help="Solo mostrar los comandos Docker que se ejecutarían.")

    # --- Comando 'reset' ---
    subparsers.add_parser("reset", help="Limpiar los componentes añadidos.")

    # --- Comando 'list' ---
    subparsers.add_parser("list", help="Listar los componentes añadidos.")

    args = parser.parse_args()
    # si el subcomando es project, manejar por separado antes de leer estado
    if args.subcommand == "project":
        if args.project_cmd == "create":
            # crear proyecto vacío (estado vacío) y seleccionarlo
            # ensure base project dir and cfg-files exist
            proj_base = os.path.join(PROJECTS_DIR, args.name)
            cfg_dir = os.path.join(proj_base, "cfg-files")
            os.makedirs(cfg_dir, exist_ok=True)
            write_state([], project=args.name)
            set_current_project(args.name)
            print(f"✅ Proyecto '{args.name}' creado y seleccionado.")
            return
        elif args.project_cmd == "select":
            set_current_project(args.name)
            print(f"✅ Proyecto '{args.name}' seleccionado.")
            return
        elif args.project_cmd == "list":
            projects = []
            if os.path.isdir(PROJECTS_DIR):
                for name in os.listdir(PROJECTS_DIR):
                    ppath = os.path.join(PROJECTS_DIR, name)
                    if os.path.isdir(ppath):
                        projects.append(name)
            print("📁 Proyectos detectados:")
            for p in projects:
                print(f" - {p}")
            return

    if args.subcommand == "config":
        if args.config_cmd == "select":
            set_current_config(args.path)
            curp = get_current_project() or '(sin proyecto)'
            print(f"✅ Archivo de configuración seleccionado: {os.path.abspath(args.path)} (proyecto: {curp})")
            return
        elif args.config_cmd == "clear":
            clear_current_config()
            curp = get_current_project() or '(sin proyecto)'
            print(f"ℹ️ Selección de configuración limpiada. (proyecto: {curp})")
            return
        elif args.config_cmd == "show":
            cur = get_current_config()
            if cur:
                print(f"📄 Configuración seleccionada: {cur}")
            else:
                print("(ninguna configuración seleccionada)")
            return
        

    elements = read_state()

    if args.subcommand == "single":
        element_args = vars(args)
        # eliminar la clave 'command' si existe para evitar KeyError
        element_args.pop("command", None)
        # tampoco guardar el nombre del subcomando en el estado
        element_args.pop("subcommand", None)
        elements.append({"type": "single", "args": element_args})
        write_state(elements, project=None)
        curp = get_current_project() or '(sin proyecto)'
        print(f"✅ Componente Single '{args.name}' añadido. (proyecto: {curp})")

    elif args.subcommand == "pattern":
        element_args = vars(args)
        element_args.pop("command", None)
        element_args.pop("subcommand", None)
        elements.append({"type": "pattern", "args": element_args})
        write_state(elements, project=None)
        curp = get_current_project() or '(sin proyecto)'
        print(f"✅ Componente Pattern '{args.name}' añadido. (proyecto: {curp})")

    elif args.subcommand == "stage":
        element_args = vars(args)
        element_args.pop("command", None)
        element_args.pop("subcommand", None)
        elements.append({"type": "stage", "args": element_args})
        write_state(elements, project=None)
        curp = get_current_project() or '(sin proyecto)'
        print(f"✅ Componente Stage '{args.name}' añadido. (proyecto: {curp})")

    elif args.subcommand == "workflow":
        catalogs = []
        if args.catalogs:
            for cat in args.catalogs:
                name, id = cat.split(":", 1)
                # almacenar el id tal cual (aceptar hashes y strings)
                catalogs.append({"name": name, "id": id})
        args.catalogs = catalogs
        element_args = vars(args)
        element_args.pop("command", None)
        element_args.pop("subcommand", None)
        elements.append({"type": "workflow", "args": element_args})
        write_state(elements, project=None)
        curp = get_current_project() or '(sin proyecto)'
        print(f"✅ Componente Workflow '{args.name}' añadido. (proyecto: {curp})")

    elif args.subcommand == "nfr":
        element_args = vars(args)
        element_args.pop("command", None)
        element_args.pop("subcommand", None)
        elements.append({"type": "nfr", "args": element_args})
        write_state(elements, project=None)
        curp = get_current_project() or '(sin proyecto)'
        print(f"✅ Bloque NFR '{args.name}' añadido. (proyecto: {curp})")

    elif args.subcommand == "generate":
        print("⚙️ Generando archivo de configuración...")
        # si el usuario no especificó --output, usar el nombre del primer Single
        output_name = args.output if hasattr(args, 'output') else 'workflow.cfg'
        if output_name == 'workflow.cfg':
            # buscar el primer single en elements
            single_name = None
            for el in elements:
                if el.get('type') == 'single':
                    single_name = el.get('args', {}).get('name')
                    break
            if single_name:
                output_name = f"{single_name}.cfg"

        sdk_elements = []
        for element in elements:
            t = element["type"]
            a = element["args"]
            if t == "single":
                sdk_elements.append(Single(**a))
            elif t == "pattern":
                sdk_elements.append(Pattern(**a))
            elif t == "stage":
                sdk_elements.append(Stage(**a))
            elif t == "nfr":
                # NFR only needs a name
                from sdk import NFR as SDKNFR
                sdk_elements.append(SDKNFR(**a))
            elif t == "workflow":
                sdk_elements.append(Workflow(**a))

        # Si hay un proyecto seleccionado, escribir en projects/<project>/cfg-files/
        current = get_current_project()
        if current:
            out_dir = os.path.join(PROJECTS_DIR, current, "cfg-files")
            os.makedirs(out_dir, exist_ok=True)
            output_path = os.path.join(out_dir, output_name)
        else:
            output_path = output_name

        result = generate_config(sdk_elements, output_path)

        if result["status"] == "success":
            curp = get_current_project() or '(sin proyecto)'
            print(f"✅ {result['message']} (proyecto: {curp})")
            # indicar al usuario cómo ejecutar/desplegar usando el nuevo subcomando run
            print("ℹ️ Para desplegar/ejecutar los contenedores generados, use:")
            print(f"   python cli.py run --config \"{output_path}\" --dry-run")
        else:
            print(f"❌ {result['message']}")

    elif args.subcommand == "reset":
        write_state([], project=None)
        curp = get_current_project() or '(sin proyecto)'
        print(f"🧹 Los componentes han sido limpiados. (proyecto: {curp})")

    elif args.subcommand == "list":
        # Si hay una configuración seleccionada, listar los componentes dentro de ese archivo
        cur_cfg = get_current_config()
        if cur_cfg and os.path.isfile(cur_cfg):
            print(f"📋 Componentes en configuración seleccionada: {cur_cfg}")
            # parsear archivo .cfg y listar bloques
            try:
                with open(cur_cfg, 'r', encoding='utf-8') as f:
                    text = f.read()
                comps = []
                # simple parser: buscar cabeceras [TYPE] ... [END]
                parts = text.split('\n[')
                for part in parts:
                    part = part.strip()
                    if not part:
                        continue
                    if part.startswith('['):
                        part = part[1:]
                    if ']' not in part:
                        continue
                    header, rest = part.split(']', 1)
                    header = header.strip()
                    block_text = rest
                    # extraer name si existe
                    name = None
                    for line in block_text.splitlines():
                        if '=' in line:
                            k, v = line.split('=', 1)
                            if k.strip() == 'name':
                                name = v.strip()
                                break
                    comps.append({'type': header, 'name': name or '(sin nombre)'} )
                for c in comps:
                    print(f" - {c['type']}: {c['name']}")
            except Exception as e:
                print(f"❌ Error leyendo la configuración: {e}")
            return

        # si no hay config seleccionada, caer al comportamiento previo (estado en memoria)
        print("📋 Componentes añadidos:")
        if not elements:
            print("   No hay componentes.")
        for e in elements:
            print(f" - {e['type']}: {e['args']['name']}")

    elif args.subcommand == "run":
        # resolver ruta del archivo de configuración
        cfg_arg = getattr(args, 'config', None)
        candidate_paths = []
        if cfg_arg:
            candidate_paths.append(cfg_arg)
            candidate_paths.append(os.path.join('casos_uso', 'cfg-files', os.path.basename(cfg_arg)))
            # if project selected, try project's cfg-files
            current = get_current_project()
            if current:
                candidate_paths.insert(0, os.path.join(PROJECTS_DIR, current, 'cfg-files', os.path.basename(cfg_arg)))
        else:
            # no config specified: try project cfg, then default casos_uso
            current = get_current_project()
            if current:
                candidate_paths.append(os.path.join(PROJECTS_DIR, current, 'cfg-files', 'workflow.cfg'))
            candidate_paths.append(os.path.join('casos_uso', 'cfg-files', 'workflow.cfg'))

        config_path = None
        for p in candidate_paths:
            if os.path.isfile(p):
                config_path = p
                break

        if not config_path:
            print("❌ No se encontró el archivo de configuración. Especifique --config o genere uno con 'generate'.")
            return

        # leer y aplicar sustituciones de placeholders @I, @D, @L
        with open(config_path, 'r', encoding='utf-8') as f:
            content = f.read()

        # Asumimos: @I -> input-path, @D -> output-path, @L -> local path (cwd)
        inp = args.input_path or ''
        outp = args.output_path or ''
        local = os.getcwd()
        content_sub = content.replace('@I', inp).replace('@D', outp).replace('@L', local)

        # escribir archivo temporal con el contenido sustituido
        tf = tempfile.NamedTemporaryFile(delete=False, suffix='.cfg', mode='w', encoding='utf-8')
        try:
            tf.write(content_sub)
            tf.close()
            commands = generate_docker_commands(tf.name)
            if not commands:
                print("⚠️ No se generaron comandos Docker desde la configuración procesada.")
                return

            if args.dry_run:
                print("📝 Dry-run: comandos Docker que se ejecutarían:")
                import shlex as _sh
                for c in commands:
                    print('  ' + ' '.join(_sh.quote(p) for p in c))
                return

            # ejecutar los comandos
            run_docker_commands(commands)
        finally:
            try:
                os.unlink(tf.name)
            except Exception:
                pass

if __name__ == "__main__":
        main()
        