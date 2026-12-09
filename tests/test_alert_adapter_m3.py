import unittest
from datetime import datetime, timezone

from src.alert_adapter import AlertAdapter
from src.alert_sender import AlertSender


class FauxSender:
    def __init__(self):
        self.alertes = []

    def envoyer(self, alerte):
        AlertSender.valider(alerte)
        self.alertes.append(alerte)
        return True


def infraction_enrichie(**extra):
    """Infraction telle que le main.py de M3 la complète avant affichage."""
    base = {
        "type": "wrong_way",
        "track_id": 4,
        "bbox": [1, 2, 3, 4],
        "camera_id": "camera_01",
        "frame_id": 120,
        "timestamp": "2026-11-28T20:33:00.123456+00:00",
        "video_timestamp_ms": 4000,
        "scene_id": "scene_A",
    }
    base.update(extra)
    return base


class TestAdapterAvecDonneesM3(unittest.TestCase):

    def setUp(self):
        self.sender = FauxSender()
        self.adapter = AlertAdapter(self.sender, camera_id="CAM_DEFAUT")

    def test_camera_id_vient_de_l_infraction(self):
        a = self.adapter.convertir(infraction_enrichie())
        self.assertEqual(a["camera_id"], "camera_01")

    def test_camera_id_absent_ou_none_utilise_le_defaut(self):
        a = self.adapter.convertir(infraction_enrichie(camera_id=None))
        self.assertEqual(a["camera_id"], "CAM_DEFAUT")

    def test_timestamp_iso_avec_decalage(self):
        a = self.adapter.convertir(infraction_enrichie())
        self.assertEqual(a["timestamp"], "2026-11-28T20:33:00Z")

    def test_timestamp_avec_z(self):
        a = self.adapter.convertir(
            infraction_enrichie(timestamp="2026-11-28T20:33:00Z"))
        self.assertEqual(a["timestamp"], "2026-11-28T20:33:00Z")

    def test_timestamp_datetime(self):
        dt = datetime(2026, 11, 28, 20, 33, 0, tzinfo=timezone.utc)
        a = self.adapter.convertir(infraction_enrichie(timestamp=dt))
        self.assertEqual(a["timestamp"], "2026-11-28T20:33:00Z")

    def test_timestamp_nombre_epoch(self):
        dt = datetime(2026, 11, 28, 20, 33, 0, tzinfo=timezone.utc)
        a = self.adapter.convertir(
            infraction_enrichie(timestamp=dt.timestamp()))
        self.assertEqual(a["timestamp"], "2026-11-28T20:33:00Z")

    def test_timestamp_illisible_retombe_sur_l_heure_actuelle(self):
        a = self.adapter.convertir(infraction_enrichie(timestamp="n'importe quoi"))
        AlertSender.valider(a)               # reste une alerte valide
        self.assertTrue(a["timestamp"].endswith("Z"))

    def test_infraction_complete_de_m3_est_envoyee(self):
        n = self.adapter.publier([infraction_enrichie()])
        self.assertEqual(n, 1)
        a = self.sender.alertes[0]
        self.assertEqual(a["infraction_type"], "wrong_way")
        self.assertNotIn("bbox", a)
        self.assertNotIn("scene_id", a)


if __name__ == "__main__":
    unittest.main()