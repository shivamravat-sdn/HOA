from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('community', '0076_board_requirements'),
    ]

    operations = [
        migrations.AddField(
            model_name='categoryname',
            name='non_compliance_text',
            field=models.TextField(blank=True, null=True),
        ),
    ]
