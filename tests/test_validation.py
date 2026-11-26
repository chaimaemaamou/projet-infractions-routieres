import unittest

from src.alert_sender import AlertSender


def alerte_valide():
    return {
        "event_id": "INF001",
        "camera_id": "CAM01",
        "track_id": 12,
        "infraction_type": "red_light",
        "timestamp": "2026-11-17T18:17:27Z",
        "confidence": 0.95,
    }


class TestValidation(unittest.TestCase):

    def test_alerte_valide(self):
        AlertSender.valider(alerte_valide())

    def test_champ_manquant(self):
        a = alerte_valide()
        del a["camera_id"]
        with self.assertRaises(ValueError):
            AlertSender.valider(a)

    def test_type_invalide(self):
        a = alerte_valide()
        a["infraction_type"] = "vitesse"
        with self.assertRaises(ValueError):
            AlertSender.valider(a)

    def test_track_id_negatif_ou_texte(self):
        for valeur in (-1, "12", 1.5, True):
            a = alerte_valide()
            a["track_id"] = valeur
            with self.assertRaises(ValueError):
                AlertSender.valider(a)

    def test_timestamp_invalide(self):
        for valeur in ("hier", "2026-11-17 18:17:27", "2026-13-40T99:00:00Z"):
            a = alerte_valide()
            a["timestamp"] = valeur
            with self.assertRaises(ValueError):
                AlertSender.valider(a)

    def test_confidence_hors_plage(self):
        for valeur in (1.5, -0.1, "0.9"):
            a = alerte_valide()
            a["confidence"] = valeur
            with self.assertRaises(ValueError):
                AlertSender.valider(a)

    def test_confidence_facultative(self):
        a = alerte_valide()
        del a["confidence"]
        AlertSender.valider(a)


if __name__ == "__main__":
    unittest.main()