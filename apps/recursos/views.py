from django.contrib import messages
from django.core.exceptions import ValidationError
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.contrib.auth.decorators import login_required
from django.views.decorators.http import require_POST

from apps.usuarios.decoradores import rol_requerido, usuario_actual
from apps.usuarios.models import Estudiante, Usuario

from . import selectors
from apps.horarios.presentacion import matriz

from .exportar import reporte_csv
from .facade import recursos
from .forms import (FORMULARIOS_AULA, AulasLibresForm, CopiarGruposForm, GrupoEstudianteForm, InscribirGrupoForm,
                    IntegrarEstudianteForm, IntegrarVariosForm, MateriaForm)
from .models import Aula, GrupoEstudiante, Materia, TipoAula


# --------------------------------------------------------------------------
# Ayudantes comunes del CRUD
# --------------------------------------------------------------------------

def _formulario(request, form, *, titulo, volver, exito):
    """Muestra y procesa un formulario de creación o edición."""
    if form.is_valid():
        try:
            objeto = recursos.guardar(form.save(commit=False))
            form.save_m2m()
            messages.success(request, exito.format(objeto=objeto))
            return redirect(volver)
        except ValidationError as error:
            form.add_error(None, error)
    return render(request, "recursos/formulario.html",
                  {"form": form, "titulo": titulo, "volver": volver})


def _eliminar(request, objeto, volver):
    try:
        recursos.eliminar(objeto)
        messages.success(request, f"{objeto} eliminado.")
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    return redirect(volver)


POR_PAGINA = 20


def _paginar(request, consulta):
    """Página pedida y la query string sin 'pagina', para los enlaces."""
    pagina = Paginator(consulta, POR_PAGINA).get_page(request.GET.get("pagina"))
    parametros = request.GET.copy()
    parametros.pop("pagina", None)
    return pagina, parametros.urlencode()


def _url_aviso(clave):
    """A dónde lleva cada aviso de la portada."""
    if clave == "materias_sin_docente":
        return reverse("recursos:reporte", args=["materias"]) + "?sin_docente=1"
    destinos = {"grupos_sin_materias": "recursos:grupos",
                "aulas_inactivas": "recursos:aulas",
                "grupos_llenos": "recursos:grupos"}
    return reverse(destinos[clave])


@login_required
def inicio_view(request):
    avisos = []
    if getattr(request.user, "rol", "") == "administrador":
        avisos = [(texto, _url_aviso(clave)) for clave, texto in selectors.avisos()]
    return render(request, "recursos/inicio.html", {
        "resumen": selectors.resumen(),
        "avisos": avisos,
    })


# --------------------------------------------------------------------------
# Materias
# --------------------------------------------------------------------------

@login_required
def materias_view(request):
    semestre = request.GET.get("semestre") or None
    buscar = request.GET.get("q", "").strip()
    pagina, consulta = _paginar(request, selectors.materias(semestre=semestre, buscar=buscar))
    return render(request, "recursos/materias.html", {
        "materias": pagina,
        "pagina": pagina,
        "consulta": consulta,
        "semestre": semestre,
        "buscar": buscar,
    })


@login_required
def detalle_materia_view(request, pk):
    materia = get_object_or_404(Materia, pk=pk)
    return render(request, "recursos/materia_detalle.html", {
        "materia": materia,
        "docentes": materia.docentes.order_by("last_name", "username"),
        "prerrequisitos": materia.prerrequisitos.all(),
        "habilita": materia.habilita.all(),
        "grupos": selectors.grupos().filter(materias=materia),
    })


@rol_requerido("administrador")
def crear_materia_view(request):
    return _formulario(request, MateriaForm(request.POST or None),
                       titulo="Nueva materia", volver="recursos:materias",
                       exito="Materia {objeto} creada.")


@rol_requerido("administrador")
def editar_materia_view(request, pk):
    materia = get_object_or_404(Materia, pk=pk)
    return _formulario(request, MateriaForm(request.POST or None, instance=materia),
                       titulo=f"Editar {materia}", volver="recursos:materias",
                       exito="Materia {objeto} actualizada.")


@rol_requerido("administrador")
@require_POST
def eliminar_materia_view(request, pk):
    return _eliminar(request, get_object_or_404(Materia, pk=pk), "recursos:materias")


# --------------------------------------------------------------------------
# Aulas
# --------------------------------------------------------------------------

@login_required
def aulas_view(request):
    tipo = request.GET.get("tipo") or None
    pagina, consulta = _paginar(request, selectors.aulas(tipo=tipo))
    return render(request, "recursos/aulas.html", {
        "aulas": [a.especializado() for a in pagina],
        "pagina": pagina,
        "consulta": consulta,
        "tipo": tipo,
        "tipos": TipoAula.choices,
    })


@login_required
def aulas_libres_view(request):
    form = AulasLibresForm(request.GET or None)
    aulas = None
    if form.is_valid():
        datos = form.cleaned_data
        aulas = selectors.aulas_libres(datos["dia"], datos["hora_inicio"], datos["hora_fin"],
                                       periodo=datos["periodo"] or None,
                                       tipo=datos["tipo"] or None,
                                       capacidad_minima=datos["capacidad_minima"])
    return render(request, "recursos/aulas_libres.html", {"form": form, "aulas": aulas})


@login_required
def detalle_aula_view(request, pk):
    aula = get_object_or_404(Aula, pk=pk).especializado()
    periodo = request.GET.get("periodo") or None
    sesiones = selectors.sesiones_de_aula(aula, periodo)
    return render(request, "recursos/aula_detalle.html", {
        "aula": aula,
        "matriz": matriz(sesiones),
        "sesiones_total": len(sesiones),
        "periodo": periodo,
        "periodos": selectors.periodos(),
    })


@rol_requerido("administrador")
def crear_aula_view(request, tipo):
    if tipo not in FORMULARIOS_AULA:
        raise Http404("Tipo de aula no válido")
    form = FORMULARIOS_AULA[tipo](request.POST or None)
    return _formulario(request, form,
                       titulo=f"Nueva aula ({TipoAula(tipo).label.lower()})",
                       volver="recursos:aulas", exito="Aula {objeto} creada.")


@rol_requerido("administrador")
def editar_aula_view(request, pk):
    aula = get_object_or_404(Aula, pk=pk).especializado()
    form = FORMULARIOS_AULA[aula.tipo](request.POST or None, instance=aula)
    return _formulario(request, form, titulo=f"Editar aula {aula}",
                       volver="recursos:aulas", exito="Aula {objeto} actualizada.")


@rol_requerido("administrador")
@require_POST
def alternar_aula_view(request, pk):
    """Activa o desactiva un aula sin pasar por el formulario de edición."""
    aula = get_object_or_404(Aula, pk=pk)
    aula.activa = not aula.activa
    aula.save(update_fields=["activa"])
    estado = "activada" if aula.activa else "desactivada"
    messages.success(request, f"Aula {aula.codigo} {estado}.")
    return redirect("recursos:aulas")


@rol_requerido("administrador")
@require_POST
def eliminar_aula_view(request, pk):
    return _eliminar(request, get_object_or_404(Aula, pk=pk).especializado(),
                     "recursos:aulas")


# --------------------------------------------------------------------------
# Grupos
# --------------------------------------------------------------------------

@login_required
def grupos_view(request):
    periodo = request.GET.get("periodo") or None
    return render(request, "recursos/grupos.html", {
        "grupos": selectors.grupos(periodo=periodo),
        "periodo": periodo,
        "periodos": selectors.periodos(),
    })


@rol_requerido("administrador")
def crear_grupo_view(request):
    return _formulario(request, GrupoEstudianteForm(request.POST or None),
                       titulo="Nuevo grupo", volver="recursos:grupos",
                       exito="Grupo {objeto} creado.")


@rol_requerido("administrador")
def copiar_grupos_view(request):
    form = CopiarGruposForm(request.POST or None, periodos=list(selectors.periodos()))
    if request.method == "POST" and form.is_valid():
        try:
            creados, omitidos = recursos.copiar_grupos(form.cleaned_data["origen"],
                                                       form.cleaned_data["destino"])
        except ValidationError as error:
            form.add_error(None, error)
        else:
            mensaje = f"{creados} grupo(s) copiados a {form.cleaned_data['destino']}."
            if omitidos:
                mensaje += f" {omitidos} ya existían y se dejaron igual."
            messages.success(request, mensaje)
            return redirect(f"{reverse('recursos:grupos')}?periodo={form.cleaned_data['destino']}")
    return render(request, "recursos/formulario.html", {
        "form": form, "titulo": "Copiar grupos a otro periodo", "volver": "recursos:grupos",
    })


@rol_requerido("administrador")
def editar_grupo_view(request, pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    return _formulario(request, GrupoEstudianteForm(request.POST or None, instance=grupo),
                       titulo=f"Editar grupo {grupo}", volver="recursos:grupos",
                       exito="Grupo {objeto} actualizado.")


@rol_requerido("administrador")
@require_POST
def eliminar_grupo_view(request, pk):
    return _eliminar(request, get_object_or_404(GrupoEstudiante, pk=pk),
                     "recursos:grupos")


# --------------------------------------------------------------------------
# Matrícula
# --------------------------------------------------------------------------

@login_required
def detalle_grupo_view(request, pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    perfil = usuario_actual(request)
    # El estudiante solo consulta su propia matrícula; docentes y administración
    # necesitan ver cualquier grupo para programar clases.
    if (perfil.rol == Usuario.Rol.ESTUDIANTE
            and not grupo.estudiantes.filter(pk=perfil.pk).exists()):
        messages.error(request, "Solo puedes ver la matrícula de tu propio grupo.")
        return redirect("recursos:grupos")
    return render(request, "recursos/grupo_detalle.html", {
        "grupo": grupo,
        "estudiantes": grupo.estudiantes.order_by("last_name", "username"),
        "materias": grupo.materias.all(),
        "movimientos": grupo.movimientos.select_related("estudiante", "realizado_por")[:20],
        "form_integrar": IntegrarEstudianteForm(
            disponibles=selectors.estudiantes_disponibles(grupo)),
        "form_varios": IntegrarVariosForm(
            disponibles=selectors.estudiantes_disponibles(grupo)),
        "form_inscribir": InscribirGrupoForm(
            disponibles=selectors.materias_disponibles(grupo)),
    })


def _accion_matricula(request, grupo, accion, *args, exito, **kwargs):
    try:
        accion(grupo, *args, **kwargs)
        messages.success(request, exito)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    return redirect("recursos:grupo_detalle", pk=grupo.pk)


@rol_requerido("administrador")
@require_POST
def integrar_view(request, pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    form = IntegrarEstudianteForm(
        request.POST, disponibles=selectors.estudiantes_disponibles(grupo))
    if not form.is_valid():
        messages.error(request, "Selecciona un estudiante válido.")
        return redirect("recursos:grupo_detalle", pk=pk)
    estudiante = form.cleaned_data["estudiante"]
    return _accion_matricula(request, grupo, recursos.integrar, estudiante, por=request.user,
                             exito=f"{estudiante.username} integrado al grupo.")


@rol_requerido("administrador")
@require_POST
def integrar_varios_view(request, pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    form = IntegrarVariosForm(request.POST, disponibles=selectors.estudiantes_disponibles(grupo))
    if not form.is_valid():
        messages.error(request, "Selecciona al menos un estudiante.")
        return redirect("recursos:grupo_detalle", pk=pk)
    estudiantes = list(form.cleaned_data["estudiantes"])
    return _accion_matricula(request, grupo, recursos.integrar_varios, estudiantes,
                             por=request.user,
                             exito=f"{len(estudiantes)} estudiante(s) integrados al grupo.")


@rol_requerido("administrador")
@require_POST
def retirar_view(request, pk, estudiante_pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    estudiante = get_object_or_404(Estudiante, pk=estudiante_pk)
    return _accion_matricula(request, grupo, recursos.retirar, estudiante, por=request.user,
                             exito=f"{estudiante.username} retirado del grupo.")


@rol_requerido("administrador")
@require_POST
def inscribir_grupo_view(request, pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    form = InscribirGrupoForm(
        request.POST, disponibles=selectors.materias_disponibles(grupo))
    if not form.is_valid():
        messages.error(request, "Selecciona al menos una materia.")
        return redirect("recursos:grupo_detalle", pk=pk)
    materias = list(form.cleaned_data["materias"])
    return _accion_matricula(request, grupo, recursos.inscribir_grupo, materias,
                             exito=f"Grupo inscrito en {len(materias)} materia(s).")


@rol_requerido("estudiante")
def mi_matricula_view(request):
    """El estudiante consulta su grupo y sus materias de cada periodo."""
    estudiante = get_object_or_404(Estudiante, pk=request.user.pk)
    matriculas = [
        {"grupo": grupo, "materias": grupo.materias.all(),
         "companeros": grupo.numero_estudiantes() - 1}
        for grupo in selectors.grupos_de(estudiante).order_by("-periodo")
    ]
    return render(request, "recursos/mi_matricula.html", {"matriculas": matriculas})


@rol_requerido("administrador")
@require_POST
def inscribir_todas_view(request, pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    try:
        materias = recursos.inscribir_en_todas(grupo)
    except ValidationError as error:
        messages.error(request, " ".join(error.messages))
    else:
        messages.success(request, f"Grupo inscrito en {len(materias)} materia(s) de su semestre.")
    return redirect("recursos:grupo_detalle", pk=pk)


@rol_requerido("administrador")
@require_POST
def desinscribir_grupo_view(request, pk, materia_pk):
    grupo = get_object_or_404(GrupoEstudiante, pk=pk)
    materia = get_object_or_404(Materia, pk=materia_pk)
    return _accion_matricula(request, grupo, recursos.desinscribir_grupo, materia,
                             exito=f"Materia {materia.codigo} quitada del grupo.")


# --------------------------------------------------------------------------
# Reportes
# --------------------------------------------------------------------------

@rol_requerido("administrador")
def reporte_view(request, tipo):
    filtros = {}
    periodo = request.GET.get("periodo") or None
    if periodo:
        filtros["periodo"] = periodo
    if tipo == "aulas" and request.GET.get("tipo"):
        filtros["tipo"] = request.GET["tipo"]
    if tipo in ("materias", "matricula") and request.GET.get("semestre"):
        filtros["semestre"] = request.GET["semestre"]
    if tipo == "materias" and request.GET.get("sin_docente"):
        filtros["sin_docente"] = True
    try:
        filas = recursos.reporte(tipo, **filtros)
    except ValueError:
        raise Http404("Tipo de reporte no válido")
    if request.GET.get("formato") == "csv":
        return reporte_csv(tipo, filas)
    parametros = request.GET.copy()
    parametros["formato"] = "csv"
    return render(request, f"recursos/reporte_{tipo}.html", {
        "url_csv": "?" + parametros.urlencode(),
        "filas": filas,
        "periodo": periodo,
        "periodos": selectors.periodos(),
        "tipos": TipoAula.choices,
        "filtros": request.GET,
    })
