import * as THREE from 'three';

const CAR_COLORS = [0xef4444, 0x3b82f6, 0xe2e8f0, 0x10b981, 0xf59e0b, 0x8b5cf6, 0x0f172a];

/**
 * Construit un modèle 3D procédural selon la catégorie de véhicule :
 * 'car' | 'moto' | 'truck' | 'bus'
 */
export function createVehicleMesh(type) {
  const group = new THREE.Group();
  let length = 4.4;
  let width = 1.9;
  let height = 1.5;

  const wheelMat = new THREE.MeshStandardMaterial({ color: 0x111827, roughness: 0.9 });
  const glassMat = new THREE.MeshStandardMaterial({ color: 0x0f172a, metalness: 0.8, roughness: 0.1 });

  if (type === 'car') {
    length = 4.3;
    width = 1.85;
    height = 1.45;
    const bodyColor = CAR_COLORS[Math.floor(Math.random() * CAR_COLORS.length)];
    const bodyMat = new THREE.MeshStandardMaterial({ color: bodyColor, roughness: 0.35, metalness: 0.2 });

    // Châssis bas
    const chassis = new THREE.Mesh(new THREE.BoxGeometry(width, 0.65, length), bodyMat);
    chassis.position.y = 0.55;
    chassis.castShadow = true;
    group.add(chassis);

    // Habitacle
    const cabin = new THREE.Mesh(new THREE.BoxGeometry(width * 0.86, 0.58, length * 0.52), glassMat);
    cabin.position.set(0, 1.12, -0.15);
    cabin.castShadow = true;
    group.add(cabin);

    addWheels(group, wheelMat, width * 0.48, [1.35, -1.35], 0.35);
  } else if (type === 'moto') {
    length = 2.1;
    width = 0.75;
    height = 1.35;
    const motoColor = CAR_COLORS[Math.floor(Math.random() * CAR_COLORS.length)];
    const motoMat = new THREE.MeshStandardMaterial({ color: motoColor, roughness: 0.3 });

    const frame = new THREE.Mesh(new THREE.BoxGeometry(0.42, 0.55, 1.5), motoMat);
    frame.position.y = 0.62;
    frame.castShadow = true;
    group.add(frame);

    // Pilote stylisé
    const rider = new THREE.Mesh(
      new THREE.BoxGeometry(0.45, 0.75, 0.45),
      new THREE.MeshStandardMaterial({ color: 0x1e293b })
    );
    rider.position.set(0, 1.15, -0.1);
    group.add(rider);

    const helmet = new THREE.Mesh(
      new THREE.SphereGeometry(0.22, 12, 12),
      new THREE.MeshStandardMaterial({ color: 0xf8fafc })
    );
    helmet.position.set(0, 1.65, -0.05);
    group.add(helmet);

    addWheels(group, wheelMat, 0, [0.75, -0.75], 0.32);
  } else if (type === 'truck') {
    length = 8.4;
    width = 2.45;
    height = 3.1;
    const cabMat = new THREE.MeshStandardMaterial({ color: 0xdc2626, roughness: 0.4 });
    const cargoMat = new THREE.MeshStandardMaterial({ color: 0xf1f5f9, roughness: 0.6 });

    // Cabine avant (+Z)
    const cab = new THREE.Mesh(new THREE.BoxGeometry(width * 0.95, 2.1, 2.1), cabMat);
    cab.position.set(0, 1.45, 2.9);
    cab.castShadow = true;
    group.add(cab);

    // Remorque
    const cargo = new THREE.Mesh(new THREE.BoxGeometry(width, 2.55, 5.8), cargoMat);
    cargo.position.set(0, 1.75, -1.1);
    cargo.castShadow = true;
    group.add(cargo);

    addWheels(group, wheelMat, width * 0.48, [3.0, -0.5, -2.8], 0.48);
  } else if (type === 'bus') {
    length = 10.2;
    width = 2.5;
    height = 2.95;
    const busMat = new THREE.MeshStandardMaterial({ color: 0x0284c7, roughness: 0.35 });

    const body = new THREE.Mesh(new THREE.BoxGeometry(width, 2.45, length), busMat);
    body.position.y = 1.65;
    body.castShadow = true;
    group.add(body);

    // Bande vitrée latérale
    const windows = new THREE.Mesh(new THREE.BoxGeometry(width + 0.04, 0.85, length * 0.88), glassMat);
    windows.position.y = 2.05;
    group.add(windows);

    addWheels(group, wheelMat, width * 0.48, [3.3, -3.3], 0.48);
  }

  // Phares avant (+Z local)
  const headMat = new THREE.MeshBasicMaterial({ color: 0xfef9c3 });
  [-width * 0.32, width * 0.32].forEach((hx) => {
    const hl = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.14, 0.08), headMat);
    hl.position.set(hx, 0.58, length / 2 + 0.01);
    group.add(hl);
  });

  // Feux stop arrière (-Z local)
  const brakeLights = [];
  [-width * 0.32, width * 0.32].forEach((bx) => {
    const bMat = new THREE.MeshBasicMaterial({ color: 0x7f1d1d });
    const bl = new THREE.Mesh(new THREE.BoxGeometry(0.28, 0.14, 0.08), bMat);
    bl.position.set(bx, 0.62, -length / 2 - 0.01);
    group.add(bl);
    brakeLights.push(bMat);
  });

  // Boîte englobante de vérité terrain (Ground Truth pour validation IA)
  const gtGeo = new THREE.BoxGeometry(width + 0.3, height + 0.3, length + 0.3);
  const gtEdges = new THREE.EdgesGeometry(gtGeo);
  const gtBox = new THREE.LineSegments(
    gtEdges,
    new THREE.LineBasicMaterial({ color: 0x22c55e })
  );
  gtBox.position.y = height / 2 + 0.15;
  gtBox.visible = false;
  group.add(gtBox);

  return { mesh: group, length, width, height, brakeLights, gtBox };
}

function addWheels(group, mat, offsetX, zPositions, radius) {
  const geo = new THREE.CylinderGeometry(radius, radius, 0.24, 14);
  geo.rotateZ(Math.PI / 2);

  zPositions.forEach((z) => {
    if (offsetX === 0) {
      const w = new THREE.Mesh(geo, mat);
      w.position.set(0, radius, z);
      group.add(w);
    } else {
      [-offsetX, offsetX].forEach((x) => {
        const w = new THREE.Mesh(geo, mat);
        w.position.set(x, radius, z);
        group.add(w);
      });
    }
  });
}