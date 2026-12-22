import uuid, tempfile
from datetime import timedelta
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework.decorators import api_view, parser_classes, authentication_classes, permission_classes
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from .models import Incident, IncidentAlert
from . import services
from . import ai

MAX_VIDEO_MB = 50
MAX_REPORTS_PER_HOUR = 5


@api_view(["POST"])
@authentication_classes([])
@permission_classes([AllowAny])
@parser_classes([MultiPartParser])
def report_accident(request):
    video = request.FILES.get("video")
    device_id = request.data.get("device_id", "")

    # 1. basic checks
    try:
        lat = float(request.data.get("lat"))
        lng = float(request.data.get("lng"))
    except (TypeError, ValueError):
        return Response({"error": "Location is required."}, status=400)
    if not (-90 <= lat <= 90 and -180 <= lng <= 180):
        return Response({"error": "Invalid location."}, status=400)
    if not device_id:
        return Response({"error": "device_id is required."}, status=400)
    if not video or not video.content_type.startswith("video/"):
        return Response({"error": "A video file is required."}, status=400)
    if video.size > MAX_VIDEO_MB * 1024 * 1024:
        return Response({"error": f"Video must be under {MAX_VIDEO_MB} MB."}, status=400)

    device_hash = services.sha256_of_text(device_id)

    # 2. spam check
    since = timezone.now() - timedelta(hours=1)
    recent = Incident.objects.filter(device_hash=device_hash, created_at__gte=since).count()
    if recent >= MAX_REPORTS_PER_HOUR:
        return Response({"error": "Too many reports. Please try again later."}, status=429)

    # 3. duplicate / old video check
    video_hash = services.sha256_of_file(video)
    if Incident.objects.filter(video_hash=video_hash).exists():
        return Response({"error": "This video was already submitted."}, status=409)

    # 4. store the video, then the record
    incident_id = uuid.uuid4()
    ext = "webm" if "webm" in video.content_type else "mp4"
    path = f"{incident_id}.{ext}"
    services.upload_video(path, video, video.content_type)
    services.insert_incident(incident_id, lat, lng, path, video_hash, device_hash)

    # 5. AI check runs in the background, so the reporter doesn't wait
    video.seek(0)
    with tempfile.NamedTemporaryFile(suffix=f".{ext}", delete=False) as tmp:
        for chunk in video.chunks():
            tmp.write(chunk)
    ai.start_analysis(incident_id, tmp.name)

    return Response({"incident_id": str(incident_id), "status": "pending_ai"}, status=201)


@api_view(["GET"])
@authentication_classes([])
@permission_classes([AllowAny])
def report_status(request, incident_id):
    incident = get_object_or_404(Incident, id=incident_id)
    alerts = IncidentAlert.objects.filter(incident=incident).select_related("org")
    return Response({
        "incident_id": str(incident.id),
        "status": incident.status,
        "alerts": [{"type": a.org.type, "status": a.status} for a in alerts],
    })