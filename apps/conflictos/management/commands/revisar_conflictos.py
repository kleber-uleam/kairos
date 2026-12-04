from django.core.management.base import BaseCommand
from apps.horarios.models import Horario
from apps.conflictos.services import conflictos


class Command(BaseCommand):
    help = 'Detecta y registra conflictos en horarios existentes.'

    def add_arguments(self, parser):
        parser.add_argument('--periodo')

    def handle(self, *args, **options):
        horarios = Horario.objects.all()
        if options['periodo']:
            horarios = horarios.filter(periodo=options['periodo'])
        ids = set()
        for horario in horarios:
            ids.update(c.pk for c in conflictos.revisar(horario))
        self.stdout.write(self.style.SUCCESS(f'Conflictos encontrados: {len(ids)}'))
