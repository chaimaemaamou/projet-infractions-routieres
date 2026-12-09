import * as THREE from 'three';

export const ROAD_CONFIG = {
  length: 240,
  laneWidth: 3.5,
  lanesPerDirection: 2,
  totalWidth: 14,
  crossRoadWidth: 12,
  stopLineNorth: -8.5,
  stopLineSouth: 8.5,
  lanes: {
    SOUTH_OUTER: -5.25,
    SOUTH_INNER: -1.75,
    NORTH_INNER: 1.75,
    NORTH_OUTER: 5.25
  }
};

export class UrbanEnvironment {
  constructor(scene) {
    this.scene = scene;
    this.trafficLights = {
      mainRoad: 'GREEN',
      crossRoad: 'RED'
    };
    this.timer = 0;
    this.lightBulbs = { main: [], cross: [] };

    this.buildGroundAndRoads();
    this.buildRoadMarkings();
    this.buildTrafficLights();
    this.buildSignsAndLamps();
    this.buildBuildings();
  }

  buildGroundAndRoads() {
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(320, 320),
      new THREE.MeshStandardMaterial({ color: 0x2d3a2e, roughness: 0.9 })
    );
    ground.rotation.x = -Math.PI / 2;
    ground.receiveShadow = true;
    this.scene.add(ground);

    const sidewalkMat = new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.85 });
    const quadSize = 110;
    const offsetX = ROAD_CONFIG.totalWidth / 2 + quadSize / 2;
    const offsetZ = ROAD_CONFIG.crossRoadWidth / 2 + quadSize / 2;

    [
      [-offsetX, -offsetZ],
      [offsetX, -offsetZ],
      [-offsetX, offsetZ],
      [offsetX, offsetZ]
    ].forEach(([qx, qz]) => {
      const sw = new THREE.Mesh(new THREE.BoxGeometry(quadSize, 0.25, quadSize), sidewalkMat);
      sw.position.set(qx, 0.125, qz);
      sw.receiveShadow = true;
      this.scene.add(sw);
    });

    const asphaltMat = new THREE.MeshStandardMaterial({ color: 0x1e242b, roughness: 0.8 });
    const mainRoad = new THREE.Mesh(
      new THREE.PlaneGeometry(ROAD_CONFIG.totalWidth, ROAD_CONFIG.length),
      asphaltMat
    );
    mainRoad.rotation.x = -Math.PI / 2;
    mainRoad.position.y = 0.02;
    mainRoad.receiveShadow = true;
    this.scene.add(mainRoad);

    const crossRoad = new THREE.Mesh(
      new THREE.PlaneGeometry(ROAD_CONFIG.length, ROAD_CONFIG.crossRoadWidth),
      asphaltMat
    );
    crossRoad.rotation.x = -Math.PI / 2;
    crossRoad.position.y = 0.021;
    crossRoad.receiveShadow = true;
    this.scene.add(crossRoad);
  }

  buildRoadMarkings() {
    const whiteMat = new THREE.MeshBasicMaterial({ color: 0xf8fafc });
    const yellowMat = new THREE.MeshBasicMaterial({ color: 0xfacc15 });

    [-0.14, 0.14].forEach((offsetX) => {
      const northLen = ROAD_CONFIG.length / 2 - ROAD_CONFIG.crossRoadWidth / 2;
      const lineN = new THREE.Mesh(new THREE.PlaneGeometry(0.14, northLen), whiteMat);
      lineN.rotation.x = -Math.PI / 2;
      lineN.position.set(offsetX, 0.04, -(ROAD_CONFIG.crossRoadWidth / 2 + northLen / 2));
      this.scene.add(lineN);

      const lineS = new THREE.Mesh(new THREE.PlaneGeometry(0.14, northLen), whiteMat);
      lineS.rotation.x = -Math.PI / 2;
      lineS.position.set(offsetX, 0.04, ROAD_CONFIG.crossRoadWidth / 2 + northLen / 2);
      this.scene.add(lineS);
    });

    [-3.5, 3.5].forEach((laneDividerX) => {
      for (let z = -115; z <= 115; z += 6) {
        if (Math.abs(z) < ROAD_CONFIG.crossRoadWidth / 2 + 3) continue;
        const dash = new THREE.Mesh(new THREE.PlaneGeometry(0.14, 2.8), whiteMat);
        dash.rotation.x = -Math.PI / 2;
        dash.position.set(laneDividerX, 0.04, z);
        this.scene.add(dash);
      }
    });

    const stopN = new THREE.Mesh(new THREE.PlaneGeometry(ROAD_CONFIG.totalWidth / 2 - 0.3, 0.45), whiteMat);
    stopN.rotation.x = -Math.PI / 2;
    stopN.position.set(-ROAD_CONFIG.totalWidth / 4, 0.04, ROAD_CONFIG.stopLineNorth);
    this.scene.add(stopN);

    const stopS = new THREE.Mesh(new THREE.PlaneGeometry(ROAD_CONFIG.totalWidth / 2 - 0.3, 0.45), whiteMat);
    stopS.rotation.x = -Math.PI / 2;
    stopS.position.set(ROAD_CONFIG.totalWidth / 4, 0.04, ROAD_CONFIG.stopLineSouth);
    this.scene.add(stopS);

    [-7.2, 7.2].forEach((zPos) => {
      for (let x = -6; x <= 6; x += 1.2) {
        const zebra = new THREE.Mesh(new THREE.PlaneGeometry(0.65, 2.2), whiteMat);
        zebra.rotation.x = -Math.PI / 2;
        zebra.position.set(x, 0.04, zPos);
        this.scene.add(zebra);
      }
    });

    [-6.85, 6.85].forEach((edgeX) => {
      const edge = new THREE.Mesh(new THREE.PlaneGeometry(0.15, ROAD_CONFIG.length), yellowMat);
      edge.rotation.x = -Math.PI / 2;
      edge.position.set(edgeX, 0.035, 0);
      this.scene.add(edge);
    });
  }

  buildTrafficLights() {
    const configs = [
      { x: -7.6, z: -8.5, rotY: Math.PI, group: 'main' },
      { x: 7.6, z: 8.5, rotY: 0, group: 'main' },
      { x: 8.5, z: -6.6, rotY: -Math.PI / 2, group: 'cross' },
      { x: -8.5, z: 6.6, rotY: Math.PI / 2, group: 'cross' }
    ];

    configs.forEach((cfg) => {
      const poleGroup = new THREE.Group();
      poleGroup.position.set(cfg.x, 0, cfg.z);
      poleGroup.rotation.y = cfg.rotY;

      const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.6, roughness: 0.4 });
      const vPole = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.15, 5.5), poleMat);
      vPole.position.y = 2.75;
      poleGroup.add(vPole);

      const arm = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 3.6), poleMat);
      arm.rotation.z = Math.PI / 2;
      arm.position.set(1.6, 5.3, 0);
      poleGroup.add(arm);

      const box = new THREE.Mesh(
        new THREE.BoxGeometry(0.45, 1.35, 0.4),
        new THREE.MeshStandardMaterial({ color: 0x0f172a })
      );
      box.position.set(3.2, 4.9, 0);
      poleGroup.add(box);

      const bulbs = {};
      [
        { key: 'RED', y: 5.3, hex: 0xff2222 },
        { key: 'YELLOW', y: 4.9, hex: 0xffaa00 },
        { key: 'GREEN', y: 4.5, hex: 0x22ff55 }
      ].forEach((c) => {
        const mat = new THREE.MeshBasicMaterial({ color: 0x222222 });
        const sphere = new THREE.Mesh(new THREE.SphereGeometry(0.14, 12, 12), mat);
        sphere.position.set(3.2, c.y, 0.2);
        poleGroup.add(sphere);
        bulbs[c.key] = { mesh: sphere, activeHex: c.hex };
      });

      this.lightBulbs[cfg.group].push(bulbs);
      this.scene.add(poleGroup);
    });

    this.syncLightVisuals();
  }

  buildSignsAndLamps() {
    const poleMat = new THREE.MeshStandardMaterial({ color: 0x475569 });
    const lampBulbMat = new THREE.MeshBasicMaterial({ color: 0xfef08a });

    for (let z = -95; z <= 95; z += 28) {
      if (Math.abs(z) < 14) continue;
      [-8.2, 8.2].forEach((x) => {
        const lamp = new THREE.Group();
        const post = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.12, 6.5), poleMat);
        post.position.y = 3.25;
        lamp.add(post);

        const head = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.15, 0.35), poleMat);
        head.position.set(x < 0 ? 0.35 : -0.35, 6.5, 0);
        lamp.add(head);

        const bulb = new THREE.Mesh(new THREE.PlaneGeometry(0.7, 0.25), lampBulbMat);
        bulb.rotation.x = Math.PI / 2;
        bulb.position.set(x < 0 ? 0.35 : -0.35, 6.41, 0);
        lamp.add(bulb);

        lamp.position.set(x, 0.25, z);
        this.scene.add(lamp);
      });
    }

    this.createSpeedSign(-8.0, -32, Math.PI);
    this.createSpeedSign(8.0, 32, 0);
  }

  createSpeedSign(x, z, rotY) {
    const group = new THREE.Group();
    const post = new THREE.Mesh(
      new THREE.CylinderGeometry(0.06, 0.06, 2.8),
      new THREE.MeshStandardMaterial({ color: 0x64748b })
    );
    post.position.y = 1.4;
    group.add(post);

    const outer = new THREE.Mesh(
      new THREE.CylinderGeometry(0.45, 0.45, 0.06, 24),
      new THREE.MeshBasicMaterial({ color: 0xdc2626 })
    );
    outer.rotation.x = Math.PI / 2;
    outer.position.y = 2.6;
    group.add(outer);

    const inner = new THREE.Mesh(
      new THREE.CylinderGeometry(0.35, 0.35, 0.07, 24),
      new THREE.MeshBasicMaterial({ color: 0xffffff })
    );
    inner.rotation.x = Math.PI / 2;
    inner.position.y = 2.6;
    group.add(inner);

    group.position.set(x, 0.25, z);
    group.rotation.y = rotY;
    this.scene.add(group);
  }

  buildBuildings() {
    const palette = [0x475569, 0x64748b, 0x334155, 0x52525b, 0x3f3f46];

    for (let z = -95; z <= 95; z += 22) {
      if (Math.abs(z) < 18) continue;

      [-18, 18].forEach((x, idx) => {
        const w = 11 + ((Math.abs(z) * 3 + idx) % 5);
        const d = 14 + ((Math.abs(z) + idx * 7) % 5);
        const h = 12 + ((Math.abs(z) * 5 + idx * 11) % 22);

        const mat = new THREE.MeshStandardMaterial({
          color: palette[(Math.abs(z) + idx) % palette.length],
          roughness: 0.75
        });

        const building = new THREE.Mesh(new THREE.BoxGeometry(w, h, d), mat);
        building.position.set(x + (x < 0 ? -w / 2 + 4 : w / 2 - 4), h / 2 + 0.25, z);
        building.castShadow = true;
        building.receiveShadow = true;
        this.scene.add(building);
      });
    }
  }

  /**
   * Cycle rapide pour démonstration (14.5s au total) :
   * 6.5s VERT -> 1.5s ORANGE -> 5.5s ROUGE -> 1.0s ORANGE
   */
  update(dt) {
    this.timer += dt;
    const cycle = this.timer % 14.5;

    let nextMain = 'GREEN';
    let nextCross = 'RED';

    if (cycle < 6.5) {
      nextMain = 'GREEN';
      nextCross = 'RED';
    } else if (cycle < 8.0) {
      nextMain = 'YELLOW';
      nextCross = 'RED';
    } else if (cycle < 13.5) {
      nextMain = 'RED';
      nextCross = 'GREEN';
    } else {
      nextMain = 'RED';
      nextCross = 'YELLOW';
    }

    if (nextMain !== this.trafficLights.mainRoad || nextCross !== this.trafficLights.crossRoad) {
      this.trafficLights.mainRoad = nextMain;
      this.trafficLights.crossRoad = nextCross;
      this.syncLightVisuals();
    }
  }

  syncLightVisuals() {
    ['main', 'cross'].forEach((group) => {
      const state = group === 'main' ? this.trafficLights.mainRoad : this.trafficLights.crossRoad;
      this.lightBulbs[group].forEach((b) => {
        ['RED', 'YELLOW', 'GREEN'].forEach((colorKey) => {
          b[colorKey].mesh.material.color.setHex(
            colorKey === state ? b[colorKey].activeHex : 0x1e293b
          );
        });
      });
    });
  }

  reset() {
    this.timer = 0;
    this.trafficLights.mainRoad = 'GREEN';
    this.trafficLights.crossRoad = 'RED';
    this.syncLightVisuals();
  }
}