from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = [('horarios', '0002_horario_modalidad_alter_sesionclase_aula')]
    operations = [
        migrations.CreateModel(name='Conflicto', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('tipo', models.CharField(choices=[('docente','Docente'),('grupo','Grupo'),('aula','Aula')], max_length=10)),
            ('descripcion', models.TextField()),
            ('estado', models.CharField(choices=[('pendiente','Pendiente'),('resuelto','Resuelto')], default='pendiente', max_length=10)),
            ('fecha_deteccion', models.DateTimeField(auto_now_add=True)),
            ('fecha_resolucion', models.DateTimeField(blank=True, null=True)),
            ('sesion_1', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='conflictos_1', to='horarios.sesionclase')),
            ('sesion_2', models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name='conflictos_2', to='horarios.sesionclase')),
        ], options={'constraints': [
            models.UniqueConstraint(fields=('sesion_1','sesion_2','tipo'), name='conflicto_par_tipo_unico'),
            models.CheckConstraint(condition=models.Q(sesion_1__lt=models.F('sesion_2')), name='conflicto_par_ordenado'),
        ]}),
    ]
