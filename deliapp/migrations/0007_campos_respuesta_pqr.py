
from django.db import migrations, models
import django.core.validators


class Migration(migrations.Migration):

    dependencies = [
        (
            "deliapp",
            "0006_alter_cliente_options_alter_detallepedido_options_and_more",
        ),
    ]

    operations = [

        # Actualizar el mensaje del PQR:
        # obligatorio y con un mínimo de 10 y máximo de 200 caracteres.
        migrations.AlterField(
            model_name="pqr",
            name="mensaje",
            field=models.CharField(
                max_length=200,
                validators=[
                    django.core.validators.MinLengthValidator(10),
                    django.core.validators.MaxLengthValidator(200),
                ],
            ),
        ),

        # Actualizar la respuesta del administrador o empleado:
        # máximo de 200 caracteres y campo opcional.
        migrations.AlterField(
            model_name="pqr",
            name="respuesta",
            field=models.CharField(
                blank=True,
                default="",
                max_length=200,
                validators=[
                    django.core.validators.MinLengthValidator(10),
                    django.core.validators.MaxLengthValidator(200),
                ],
            ),
        ),

    ]
