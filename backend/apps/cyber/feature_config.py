from .models import CyberFeatureSetting


def cyber_enabled():
    enabled = CyberFeatureSetting.objects.filter(pk=1).values_list('enabled', flat=True).first()
    return enabled is not False


def set_cyber_enabled(enabled):
    row, _ = CyberFeatureSetting.objects.update_or_create(pk=1, defaults={'enabled': enabled})
    return row.enabled
