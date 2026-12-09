import { ROAD_CONFIG } from './environment.js';
import { createVehicleMesh } from './vehicles.js';

const VEHICLE_LENGTHS = {
  car: 4.3,
  moto: 2.1,
  truck: 8.4,
  bus: 10.2
};

/**
 * Gestionnaire de circulation optimisé pour démonstration courte :
 * - Fréquence élevée et configurable des 2 infractions (Contresens & Feu rouge)
 * - Délais courts (3.5s à 4.5s) pour enchaîner les alertes en moins de 2 min
 * - Protection anti-collision stricte (pare-chocs à pare-chocs + réservation de voie)
 */
export class TrafficManager {
  constructor(scene, environment, onInfractionEvent) {
    this.scene = scene;
    this.env = environment;
    this.onInfractionEvent = onInfractionEvent;

    this.vehicles = [];
    this.spawnTimer = 0;
    this.showGroundTruth = false;

    this.config = {
      density: 0.65,
      speedMultiplier: 1.0,
      freqWrongWay: 0.45, // 45% par défaut pour démonstration rapide
      freqRedLight: 0.55  // 55% par défaut pour démonstration rapide
    };

    this.cooldowns = {
      WRONG_WAY: 0,
      RED_LIGHT: 0
    };

    this.stats = {
      totalInfractions: 0,
      WRONG_WAY: 0,
      RED_LIGHT: 0
    };
  }

  update(dt) {
    const scaledDt = dt * this.config.speedMultiplier;

    Object.keys(this.cooldowns).forEach((k) => {
      if (this.cooldowns[k] > 0) this.cooldowns[k] -= scaledDt;
    });

    this.spawnTimer += scaledDt;
    const spawnInterval = 2.2 - this.config.density * 1.5;
    const maxVehicles = Math.floor(10 + this.config.density * 22);

    if (this.spawnTimer >= spawnInterval && this.vehicles.length < maxVehicles) {
      this.spawnTimer = 0;
      this.trySpawnVehicle();
    }

    for (let i = this.vehicles.length - 1; i >= 0; i--) {
      const v = this.vehicles[i];
      this.updateVehicle(v, scaledDt);

      if (Math.abs(v.z) > ROAD_CONFIG.length / 2 + 14) {
        this.scene.remove(v.mesh);
        this.vehicles.splice(i, 1);
      }
    }
  }

  trySpawnVehicle() {
    const dir = Math.random() < 0.5 ? 1 : -1;

    const r = Math.random();
    let type = 'car';
    if (r < 0.58) type = 'car';
    else if (r < 0.78) type = 'moto';
    else if (r < 0.90) type = 'truck';
    else type = 'bus';

    const newLength = VEHICLE_LENGTHS[type];

    const validLanes = dir === 1
      ? [ROAD_CONFIG.lanes.SOUTH_OUTER, ROAD_CONFIG.lanes.SOUTH_INNER]
      : [ROAD_CONFIG.lanes.NORTH_INNER, ROAD_CONFIG.lanes.NORTH_OUTER];

    // Garder uniquement les voies qui n'ont pas de véhicule en contresens
    const safeNormalLanes = validLanes.filter(
      (lx) => !this.hasOppositeTrafficOnLane(lx, dir)
    );

    if (safeNormalLanes.length === 0) return;

    let laneX = safeNormalLanes[Math.floor(Math.random() * safeNormalLanes.length)];
    const spawnZ = dir === 1 ? -ROAD_CONFIG.length / 2 + 4 : ROAD_CONFIG.length / 2 - 4;

    // --- INFRACTION 1 : CIRCULATION À CONTRESENS ---
    let isWrongWay = false;
    if (
      (type === 'car' || type === 'moto') &&
      this.cooldowns.WRONG_WAY <= 0 &&
      Math.random() < this.config.freqWrongWay * 0.75
    ) {
      const oppositeLanes = dir === 1
        ? [ROAD_CONFIG.lanes.NORTH_INNER, ROAD_CONFIG.lanes.NORTH_OUTER]
        : [ROAD_CONFIG.lanes.SOUTH_INNER, ROAD_CONFIG.lanes.SOUTH_OUTER];

      // Cherche une voie opposée sans trafic face à face (au moins 1 voie normale reste toujours libre)
      for (const candidateX of oppositeLanes) {
        if (this.canSpawnWrongWayOnLane(candidateX, dir)) {
          laneX = candidateX;
          isWrongWay = true;
          this.cooldowns.WRONG_WAY = 4.5; // Délai court pour répéter facilement l'alerte
          break;
        }
      }
    }

    if (!this.isSpawnSafe(laneX, spawnZ, newLength)) return;

    const model = createVehicleMesh(type);
    model.gtBox.visible = this.showGroundTruth;
    model.mesh.position.set(laneX, 0.03, spawnZ);
    model.mesh.rotation.y = dir === 1 ? 0 : Math.PI;
    this.scene.add(model.mesh);

    const baseSpeedByType = {
      car: 14.5 + Math.random() * 4.0,
      moto: 16.5 + Math.random() * 4.5,
      truck: 11.0 + Math.random() * 2.0,
      bus: 11.5 + Math.random() * 2.0
    };

    const vehicle = {
      id: crypto.randomUUID().slice(0, 6),
      type,
      dir,
      x: laneX,
      z: spawnZ,
      speed: baseSpeedByType[type],
      desiredSpeed: baseSpeedByType[type],
      mesh: model.mesh,
      length: model.length,
      brakeLights: model.brakeLights,
      gtBox: model.gtBox,
      infractionType: isWrongWay ? 'WRONG_WAY' : null,
      infractionLogged: false,
      decidedRedLight: false,
      willRunRedLight: false
    };

    if (isWrongWay) {
      this.triggerInfraction(vehicle, 'WRONG_WAY');
    }

    this.vehicles.push(vehicle);
  }

  isSpawnSafe(x, z, newLength) {
    for (const v of this.vehicles) {
      if (Math.abs(v.x - x) < 2.2) {
        const centerDist = Math.abs(v.z - z);
        const minRequiredDist = (v.length + newLength) / 2 + 10.5;
        if (centerDist < minRequiredDist) return false;
      }
    }
    return true;
  }

  /**
   * Autorise le contresens sur une voie opposée dès qu'aucun véhicule normal
   * n'est engagé sur cette voie (aucun risque de collision frontale).
   */
  canSpawnWrongWayOnLane(candidateX, dir) {
    return !this.vehicles.some((v) => Math.abs(v.x - candidateX) < 2.2 && v.dir !== dir);
  }

  hasOppositeTrafficOnLane(x, dir) {
    return this.vehicles.some((v) => Math.abs(v.x - x) < 2.2 && v.dir !== dir);
  }

  updateVehicle(v, dt) {
    let targetSpeed = v.desiredSpeed;
    let emergencyStop = false;

    // 1. Évitement strict des collisions avec le véhicule devant
    const lead = this.findLeadVehicle(v);
    if (lead) {
      const bumperGap = Math.abs(lead.z - v.z) - (v.length / 2 + lead.length / 2);
      const minStandstillGap = 3.2;
      const safeFollowingGap = minStandstillGap + v.speed * 0.6;

      if (bumperGap <= minStandstillGap) {
        targetSpeed = 0;
        emergencyStop = true;
      } else if (bumperGap < safeFollowingGap) {
        const ratio = (bumperGap - minStandstillGap) / (safeFollowingGap - minStandstillGap);
        targetSpeed = Math.min(targetSpeed, lead.speed * ratio + 1.5 * ratio);
      }
    }

    // 2. Gestion du feu tricolore à l'approche de l'intersection
    const stopZ = v.dir === 1 ? ROAD_CONFIG.stopLineNorth : ROAD_CONFIG.stopLineSouth;
    const distToStop = (stopZ - v.z) * v.dir;
    const lightState = this.env.trafficLights.mainRoad;

    if (distToStop > 0 && distToStop < 30 && v.infractionType !== 'WRONG_WAY') {
      if (lightState === 'RED' || lightState === 'YELLOW') {
        if (!v.decidedRedLight && lightState === 'RED' && distToStop < 22) {
          v.decidedRedLight = true;
          // --- INFRACTION 2 : FRANCHISSEMENT DE FEU ROUGE ---
          // Uniquement si aucun véhicule arrêté ne bloque la voie devant lui
          const pathBlockedByStoppedCar = lead && Math.abs(lead.z - v.z) < 18 && lead.speed < 2.0;

          if (
            !v.infractionType &&
            !pathBlockedByStoppedCar &&
            this.cooldowns.RED_LIGHT <= 0 &&
            Math.random() < this.config.freqRedLight * 0.85
          ) {
            v.willRunRedLight = true;
            this.cooldowns.RED_LIGHT = 3.5; // Permet plusieurs franchissements rapides
          }
        }

        if (!v.willRunRedLight) {
          const brakingDist = distToStop - v.length / 2 - 1.2;
          if (brakingDist <= 0.4) {
            targetSpeed = 0;
            emergencyStop = true;
          } else {
            targetSpeed = Math.min(targetSpeed, brakingDist * 0.85);
          }
        }
      } else {
        v.decidedRedLight = false;
        v.willRunRedLight = false;
      }
    }

    // Enregistrement de l'alerte au moment exact du franchissement de la ligne au rouge
    if (v.willRunRedLight && !v.infractionLogged && distToStop <= 0 && lightState === 'RED') {
      this.triggerInfraction(v, 'RED_LIGHT');
    }

    // 3. Accélération / Freinage fluide
    const isBraking = targetSpeed < v.speed - 0.5 || emergencyStop;
    if (emergencyStop) {
      v.speed = 0;
    } else {
      const accel = isBraking ? 22.0 : 8.5;
      if (v.speed < targetSpeed) {
        v.speed = Math.min(targetSpeed, v.speed + accel * dt);
      } else {
        v.speed = Math.max(targetSpeed, v.speed - accel * dt);
      }
    }

    v.brakeLights.forEach((mat) => {
      mat.color.setHex(isBraking || v.speed < 0.5 ? 0xff1e1e : 0x7f1d1d);
    });

    // 4. Déplacement strict dans la voie
    v.z += v.dir * v.speed * dt;
    v.mesh.rotation.y = v.dir === 1 ? 0 : Math.PI;
    v.mesh.position.set(v.x, 0.03, v.z);
  }

  findLeadVehicle(v) {
    let closest = null;
    let minDiff = Infinity;

    for (const other of this.vehicles) {
      if (other === v) continue;
      if (Math.abs(other.x - v.x) > 2.0) continue;

      const diff = (other.z - v.z) * v.dir;
      if (diff > 0 && diff < minDiff) {
        minDiff = diff;
        closest = other;
      }
    }
    return closest;
  }

  triggerInfraction(vehicle, type) {
    vehicle.infractionType = type;
    vehicle.infractionLogged = true;
    vehicle.gtBox.material.color.setHex(0xef4444);

    this.stats.totalInfractions++;
    this.stats[type]++;

    if (this.onInfractionEvent) {
      this.onInfractionEvent({
        type,
        vehicleId: vehicle.id,
        vehicleCategory: vehicle.type,
        position: { x: Number(vehicle.x.toFixed(2)), z: Number(vehicle.z.toFixed(2)) },
        timestamp: new Date().toISOString()
      });
    }
  }

  setShowGroundTruth(enabled) {
    this.showGroundTruth = enabled;
    this.vehicles.forEach((v) => {
      v.gtBox.visible = enabled;
    });
  }

  reset() {
    this.vehicles.forEach((v) => this.scene.remove(v.mesh));
    this.vehicles = [];
    this.spawnTimer = 0;
    this.cooldowns = { WRONG_WAY: 0, RED_LIGHT: 0 };
    this.stats = { totalInfractions: 0, WRONG_WAY: 0, RED_LIGHT: 0 };
  }
}