"""Événement M3 enrichi et projection du contrat d'interface MQTT 1.0."""
from uuid import uuid5, NAMESPACE_URL


def create_alert(infraction, vehicle, packet, scene_id, run_id, epoch, calibration_status):
    kind = infraction["type"]
    identity = f"{run_id}/{epoch}/{packet['camera_id']}/{scene_id}/{vehicle['track_id']}/{kind}"
    return {
        **infraction,
        "schema_version": "1.0",
        "event_id": str(uuid5(NAMESPACE_URL, identity)),
        "camera_id": packet["camera_id"],
        "scene_id": scene_id,
        "scene_epoch": epoch,
        "lane_id": infraction.get("lane_id"),
        "infraction_type": kind,
        "timestamp": packet["timestamp"],
        "frame_id": packet["frame_id"],
        "source_frame_id": packet["source_frame_id"],
        "video_timestamp_ms": packet["video_timestamp_ms"],
        "class_id": vehicle["class_id"],
        "confidence": vehicle["confidence"],
        **{key: vehicle[key] for key in ("class_status", "class_agreement", "class_confidence",
                                         "raw_class_id", "raw_class_name") if key in vehicle},
        "coordinate_space": "source_image",
        "calibration_status": infraction.get("calibration_status", calibration_status),
    }


MQTT_FIELDS = ("schema_version", "event_id", "camera_id", "track_id", "infraction_type",
               "timestamp", "confidence")


def mqtt_payload(alert):
    if alert["calibration_status"] != "reviewed":
        raise ValueError("Seules les alertes de calibrations revues sont exportables vers M5")
    return {key: alert[key] for key in MQTT_FIELDS}
