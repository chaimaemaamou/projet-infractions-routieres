"""Calibration automatique des corridors routiers - V4."""

import cv2
import numpy as np


class TrajectoryCollector:

    def __init__(self):
        self.tracks = {}

    def update(self, vehicles):
        for vehicle in vehicles:
            point = tuple(vehicle["position"])
            points = self.tracks.setdefault(
                vehicle["track_id"], []
            )

            if not points or points[-1] != point:
                points.append(point)


def intersection_area(poly1, poly2):
    area, _ = cv2.intersectConvexConvex(
        np.asarray(poly1, dtype=np.float32),
        np.asarray(poly2, dtype=np.float32)
    )

    return max(0.0, float(area))


def polygon_bounds(polygon, y):
    """Limites horizontales du polygone a une hauteur y."""

    polygon = np.asarray(polygon, dtype=float)
    intersections = []

    for i in range(len(polygon)):
        a = polygon[i]
        b = polygon[(i + 1) % len(polygon)]

        if abs(a[1] - b[1]) < 1e-9:
            if abs(y - a[1]) < 1e-9:
                intersections.extend([a[0], b[0]])
            continue

        if min(a[1], b[1]) <= y <= max(a[1], b[1]):
            t = (y - a[1]) / (b[1] - a[1])
            x = a[0] + t * (b[0] - a[0])
            intersections.append(x)

    if len(intersections) < 2:
        return None

    return min(intersections), max(intersections)


def clip_polygon(polygon, slope, intercept, keep_left):
    """Decoupe un polygone suivant x = slope*y + intercept."""

    polygon = np.asarray(polygon, dtype=float)
    output = []

    def distance(point):
        value = point[0] - slope * point[1] - intercept
        return -value if keep_left else value

    for i in range(len(polygon)):
        a = polygon[i]
        b = polygon[(i + 1) % len(polygon)]

        da = distance(a)
        db = distance(b)

        inside_a = da >= 0
        inside_b = db >= 0

        if inside_a:
            output.append(a)

        if inside_a != inside_b:
            t = da / (da - db)
            intersection = a + t * (b - a)
            output.append(intersection)

    return np.asarray(output, dtype=float)


def make_polygon(points, width, height):
    """Construit un polygone entier valide."""

    points = np.asarray(points, dtype=float)

    if len(points) < 3:
        raise ValueError("Polygone insuffisant")

    points = np.rint(
        np.clip(
            points,
            [0, 0],
            [width - 1, height - 1]
        )
    ).astype(np.int32)

    hull = cv2.convexHull(points).reshape(-1, 2)

    if len(hull) < 3 or cv2.contourArea(hull) < 1:
        raise ValueError("Polygone invalide")

    return hull


def separate_corridors(lanes, width, height):
    """Separe automatiquement les corridors superposes."""

    lanes = [
        {
            **lane,
            "polygon": [
                list(point) for point in lane["polygon"]
            ]
        }
        for lane in lanes
    ]

    gap = max(2.0, width * 0.008)

    for i in range(len(lanes)):
        for j in range(i + 1, len(lanes)):

            first = lanes[i]
            second = lanes[j]

            p1 = np.asarray(
                first["polygon"], dtype=float
            )

            p2 = np.asarray(
                second["polygon"], dtype=float
            )

            area = intersection_area(p1, p2)

            if area <= 0:
                continue

            print(
                f"Correction automatique : "
                f"{first['id']} / {second['id']} "
                f"({area:.2f} pixels carres)"
            )

            top = max(
                p1[:, 1].min(),
                p2[:, 1].min()
            )

            bottom = min(
                p1[:, 1].max(),
                p2[:, 1].max()
            )

            if bottom - top < 2:
                raise ValueError(
                    "Profondeur commune insuffisante"
                )

            ys = np.linspace(top, bottom, 15)

            boundaries = []
            ordering = []

            for y in ys:

                b1 = polygon_bounds(p1, y)
                b2 = polygon_bounds(p2, y)

                if b1 is None or b2 is None:
                    continue

                c1 = (b1[0] + b1[1]) / 2
                c2 = (b2[0] + b2[1]) / 2

                ordering.append(c1 < c2)

                if c1 < c2:
                    left_bounds = b1
                    right_bounds = b2
                else:
                    left_bounds = b2
                    right_bounds = b1

                # Frontiere estimee entre les limites internes.
                boundary = (
                    left_bounds[1] + right_bounds[0]
                ) / 2

                boundaries.append([y, boundary])

            if len(boundaries) < 3:
                raise ValueError(
                    "Frontiere automatique insuffisante"
                )

            # Les corridors ne doivent pas se croiser.
            if not (
                all(ordering) or not any(ordering)
            ):
                raise ValueError(
                    "Corridors croises : scene ambigue"
                )

            boundaries = np.asarray(boundaries)

            slope, intercept = np.polyfit(
                boundaries[:, 0],
                boundaries[:, 1],
                1
            )

            if all(ordering):
                left_lane = first
                right_lane = second
                left_polygon = p1
                right_polygon = p2
            else:
                left_lane = second
                right_lane = first
                left_polygon = p2
                right_polygon = p1

            new_left = clip_polygon(
                left_polygon,
                slope,
                intercept - gap,
                keep_left=True
            )

            new_right = clip_polygon(
                right_polygon,
                slope,
                intercept + gap,
                keep_left=False
            )

            new_left = make_polygon(
                new_left, width, height
            )

            new_right = make_polygon(
                new_right, width, height
            )

            # Eviter de supprimer une partie excessive
            # d'un corridor.
            old_left_area = cv2.contourArea(
                left_polygon.astype(np.float32)
            )

            old_right_area = cv2.contourArea(
                right_polygon.astype(np.float32)
            )

            if (
                cv2.contourArea(new_left)
                < 0.60 * old_left_area
                or
                cv2.contourArea(new_right)
                < 0.60 * old_right_area
            ):
                raise ValueError(
                    "Correction excessive des corridors"
                )

            left_lane["polygon"] = new_left.tolist()
            right_lane["polygon"] = new_right.tolist()

    # Verification finale obligatoire.
    for i, first in enumerate(lanes):
        for second in lanes[i + 1:]:

            area = intersection_area(
                first["polygon"],
                second["polygon"]
            )

            if area > 0:
                raise ValueError(
                    "Chevauchement residuel : "
                    "calibration incertaine"
                )

    return lanes


def estimate_lanes(
    tracks,
    width,
    height,
    min_tracks=4
):

    if min_tracks < 3:
        raise ValueError(
            "Au moins trois pistes par corridor"
        )

    if width <= 0 or height <= 0:
        raise ValueError("Resolution invalide")

    diag = np.hypot(width, height)
    samples = []

    # ==========================================
    # 1. Selection des trajectoires fiables
    # ==========================================

    for points in tracks.values():

        p = np.asarray(points, dtype=float)

        if (
            p.ndim != 2
            or p.shape[1] != 2
            or len(p) < 5
            or not np.isfinite(p).all()
        ):
            continue

        d = p[-1] - p[0]

        length = np.linalg.norm(d)

        travel = np.linalg.norm(
            np.diff(p, axis=0),
            axis=1
        ).sum()

        if length < 0.05 * diag:
            continue

        if length < 0.8 * travel:
            continue

        samples.append((p, d / length))

    if len(samples) < min_tracks:
        raise ValueError(
            "Calibration insuffisante : "
            "trop peu de trajectoires fiables"
        )

    # ==========================================
    # 2. Estimation de l'axe principal
    # ==========================================

    dirs = np.array([d for _, d in samples])

    _, vectors = np.linalg.eigh(dirs.T @ dirs)

    axis = vectors[:, -1]

    if np.mean(np.abs(dirs @ axis) > 0.8) < 0.8:
        raise ValueError(
            "Scene complexe : directions non paralleles"
        )

    normal = np.array([
        -axis[1],
        axis[0]
    ])

    samples = [
        (
            p,
            d,
            float(np.median(p @ normal))
        )
        for p, d in samples
        if abs(d @ axis) > 0.8
    ]

    samples.sort(key=lambda sample: sample[2])

    # ==========================================
    # 3. Regroupement spatial des trajectoires
    # ==========================================

    groups = []

    for sample in samples:

        if (
            not groups
            or sample[2] - groups[-1][-1][2]
            > 0.045 * diag
        ):
            groups.append([])

        groups[-1].append(sample)

    lanes = []

    # ==========================================
    # 4. Estimation du sens dominant
    # ==========================================

    for group in groups:

        if len(group) < min_tracks:
            continue

        signs = np.array([
            d @ axis > 0
            for _, d, _ in group
        ])

        majority = signs.mean() >= 0.5

        support = max(
            signs.mean(),
            1 - signs.mean()
        )

        if support < 0.8:
            continue

        good = [
            sample
            for sample, sign in zip(group, signs)
            if sign == majority
        ]

        if len(good) < min_tracks:
            continue

        pts = np.concatenate([
            p for p, _, _ in good
        ])

        # ======================================
        # 5. Estimation de la perspective
        # ======================================

        top, bottom = np.percentile(
            pts[:, 1], [2, 98]
        )

        if bottom - top < 0.05 * diag:
            continue

        edges = np.linspace(top, bottom, 6)

        bands = []

        for lo, hi in zip(edges[:-1], edges[1:]):

            band = pts[
                (pts[:, 1] >= lo)
                & (pts[:, 1] <= hi)
            ]

            if len(band) >= 5:

                bands.append([
                    np.median(band[:, 1]),
                    *np.percentile(
                        band[:, 0], [5, 95]
                    )
                ])

        if len(bands) < 3:
            continue

        bands = np.asarray(bands)

        left = np.polyfit(
            bands[:, 0],
            bands[:, 1],
            1
        )

        right = np.polyfit(
            bands[:, 0],
            bands[:, 2],
            1
        )

        ys = np.array([top, bottom])

        pad = 0.012 * diag * (
            0.5 + ys / max(height - 1, 1)
        )

        lx = np.polyval(left, ys) - pad
        rx = np.polyval(right, ys) + pad

        if np.any(rx - lx < 2):
            continue

        corners = np.array([
            [lx[0], top],
            [rx[0], top],
            [rx[1], bottom],
            [lx[1], bottom]
        ])

        try:
            hull = make_polygon(
                corners, width, height
            )
        except ValueError:
            continue

        direction = np.mean(
            [sample[1] for sample in good],
            axis=0
        )

        norm = np.linalg.norm(direction)

        if norm < 1e-9:
            continue

        direction /= norm

        lanes.append({
            "id": f"auto_{len(lanes) + 1}",
            "polygon": hull.tolist(),
            "direction": direction.tolist()
        })

    if not lanes:
        raise ValueError(
            "Calibration insuffisante : "
            "aucun corridor avec sens dominant fiable"
        )

    # ==========================================
    # 6. NOUVEAUTE V4
    # Separation automatique des corridors
    # ==========================================

    lanes = separate_corridors(
        lanes,
        width,
        height
    )

    print(
        f"Calibration terminee : "
        f"{len(lanes)} corridor(s)"
    )

    return lanes