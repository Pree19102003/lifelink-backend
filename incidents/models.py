import uuid
from django.db import models


class Organization(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    name = models.TextField()
    type = models.TextField()            # 'police' or 'hospital'
    phone = models.TextField(null=True)

    class Meta:
        managed = False
        db_table = "organizations"


class Incident(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    created_at = models.DateTimeField()
    lat = models.FloatField(null=True, editable=False)
    lng = models.FloatField(null=True, editable=False)
    video_path = models.TextField(null=True)
    video_hash = models.TextField(null=True, unique=True)
    device_hash = models.TextField(null=True)
    ai_score = models.FloatField(null=True)
    trust_score = models.FloatField(null=True)
    status = models.TextField(default="pending_ai")

    class Meta:
        managed = False
        db_table = "incidents"


class IncidentAlert(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4)
    incident = models.ForeignKey(Incident, on_delete=models.CASCADE, db_column="incident_id")
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, db_column="org_id")
    status = models.TextField(default="sent")
    updated_at = models.DateTimeField(null=True)

    class Meta:
        managed = False
        db_table = "incident_alerts"