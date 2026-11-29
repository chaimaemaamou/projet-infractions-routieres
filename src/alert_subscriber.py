import json
import paho.mqtt.client as mqtt
from datetime import datetime

BROKER = "localhost"
TOPIC = "edge/infractions/alerts"

def on_connect(client, userdata, flags, reason_code, properties):
    print("Connecté au broker, code :", reason_code)
    client.subscribe(TOPIC)

def on_message(client, userdata, msg):
    alerte = json.loads(msg.payload.decode("utf-8"))
    print(datetime.now().strftime("%H:%M:%S"), "Reçue :", alerte["event_id"])

client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
client.on_connect = on_connect
client.on_message = on_message
client.connect(BROKER, 1883)
client.loop_forever()