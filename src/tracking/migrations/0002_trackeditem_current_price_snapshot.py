# Generated manually for current price snapshot fields.

import django.core.validators
from decimal import Decimal
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ('tracking', '0001_initial'),
    ]

    operations = [
        migrations.AddField(
            model_name='trackeditem',
            name='current_price',
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=12,
                null=True,
                validators=[django.core.validators.MinValueValidator(Decimal('0.00'))],
            ),
        ),
        migrations.AddField(
            model_name='trackeditem',
            name='previous_price',
            field=models.DecimalField(
                blank=True,
                decimal_places=2,
                max_digits=12,
                null=True,
                validators=[django.core.validators.MinValueValidator(Decimal('0.00'))],
            ),
        ),
        migrations.AddField(
            model_name='trackeditem',
            name='current_availability',
            field=models.CharField(
                choices=[
                    ('in_stock', 'In Stock'),
                    ('out_of_stock', 'Out of Stock'),
                    ('unknown', 'Unknown'),
                ],
                default='unknown',
                max_length=20,
            ),
        ),
        migrations.AddField(
            model_name='trackeditem',
            name='current_price_observed_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name='trackeditem',
            index=models.Index(
                fields=['current_price'],
                name='tracking_tr_current_b97061_idx',
            ),
        ),
        migrations.AddIndex(
            model_name='trackeditem',
            index=models.Index(
                fields=['current_price_observed_at'],
                name='tracking_tr_current_76c6f0_idx',
            ),
        ),
    ]
