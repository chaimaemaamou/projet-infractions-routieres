import unittest
from datetime import datetime, timezone

import numpy as np

from src.alert_adapter import AlertAdapter
from src.alert_sender import AlertSender


class FauxSender:
    def __init__(self):
        self.alertes = []

    def envoyer(self, alerte):
        AlertSender.valider(alerte)   # même contrôle que l'envoi réel
        self.alertes.append(alerte)
        return True


def infraction_m3(track_id=12, type_="red_light"):
    return {
        "type": type_,
        "track_id": track_id,
        "class_name": "car",
        "bbox": [10, 20, 30, 40],
        "position": [20, 40],
        "light_states": {"Feu A": "red", "Feu B": "red"},
        "stop_line": [[0, 0], [100, 0]],
    }


INSTANT = datetime(2026, 11, 28, 20, 33, 0, 123456, tzinfo=timezone.utc)


class TestAlertAdapter(unittest.TestCase):

    def setUp(self):
        self.sender = FauxSender()
        self.adapter = AlertAdapter(self.sender, camera_id="CAM01")

    def test_conversion_red_light(self):
        a = self.adapter.convertir(infraction_m3(), INSTANT)
        self.assertEqual(a["infraction_type"], "red_light")
        self.assertEqual(a["camera_id"], "CAM01")
        self.assertEqual(a["track_id"], 12)
        self.assertEqual(a["timestamp"], "2026-11-28T20:33:00Z")
        self.assertEqual(a["event_id"], "RL-CAM01-20261128T203300123456-12")
        self.assertNotIn("bbox", a)

    def test_track_id_numpy_converti_en_int(self):
        a = self.adapter.convertir(infraction_m3(track_id=np.int64(5)), INSTANT)
        self.assertIs(type(a["track_id"]), int)

    def test_event_id_unique_par_vehicule(self):
        a = self.adapter.convertir(infraction_m3(1), INSTANT)
        b = self.adapter.convertir(infraction_m3(2), INSTANT)
        self.assertNotEqual(a["event_id"], b["event_id"])

    def test_publier_envoie_les_infractions_valides(self):
        n = self.adapter.publier(
            [infraction_m3(1), infraction_m3(2, "wrong_way")], INSTANT)
        self.assertEqual(n, 2)
        types = [a["infraction_type"] for a in self.sender.alertes]
        self.assertEqual(types, ["red_light", "wrong_way"])

    def test_type_inconnu_ignore(self):
        n = self.adapter.publier([infraction_m3(1, "vitesse")], INSTANT)
        self.assertEqual(n, 0)
        self.assertEqual(self.sender.alertes, [])

    def test_infraction_sans_track_id_ignoree(self):
        sans_track = infraction_m3()
        del sans_track["track_id"]
        self.assertEqual(self.adapter.publier([sans_track], INSTANT), 0)

    def test_instant_sans_fuseau_traite_comme_utc(self):
        naif = datetime(2026, 11, 28, 20, 33, 0)
        a = self.adapter.convertir(infraction_m3(), naif)
        self.assertEqual(a["timestamp"], "2026-11-28T20:33:00Z")


if __name__ == "__main__":
    unittest.main()