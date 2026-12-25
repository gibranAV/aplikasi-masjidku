from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import User


@receiver(post_save, sender=User)
def ensure_user_defaults(sender, instance, created, **kwargs):
    if created and instance.is_superuser and not instance.is_platform_admin:
        User.objects.filter(pk=instance.pk).update(is_platform_admin=True)
